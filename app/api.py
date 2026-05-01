import hashlib
import json
import urllib.error
import urllib.request
import platform
import uuid
import os
import time
from typing import Optional, Dict, Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import db

app = FastAPI()

# Ensure DB is initialized
try:
    db.init_db()
except Exception:
    # ignore initialization errors here; they will surface on DB operations
    pass


class ActivateRequest(BaseModel):
    device_id: str
    activation_code: str


def make_response(code: int, msg: str, data: Optional[Dict[str, Any]]):
    return {"code": code, "msg": msg, "data": data}


def _validate_activation_code(code: str) -> bool:
    # Placeholder validation: non-empty and length between 4 and 64.
    return isinstance(code, str) and 4 <= len(code) <= 64


def _activation_server_url() -> str:
    return (os.getenv("ACTIVATION_SERVER_URL") or "").strip()


def _parse_remote_response(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Standardize remote payload to {code,msg,data}."""
    if not isinstance(payload, dict):
        return make_response(5001, "invalid backend response", None)

    if "code" not in payload or "msg" not in payload or "data" not in payload:
        return make_response(5002, "backend response schema error", None)

    return make_response(
        int(payload.get("code", -1)),
        str(payload.get("msg", "")),
        payload.get("data"),
    )


def _mock_verify_activation(device_id: str, activation_code: str) -> Dict[str, Any]:
    """Local fallback when ACTIVATION_SERVER_URL is not configured."""
    now = int(time.time())
    code = activation_code.upper()
    if code.startswith("EXPIRED-"):
        return make_response(1003, "Activation expired", None)
    if code.startswith("DENY-"):
        return make_response(1002, "Device not allowed", None)
    if len(activation_code) < 6:
        return make_response(1001, "Invalid activation code", None)
    return make_response(
        0,
        "success",
        {
            "user_id": 1001,
            "device_id": device_id,
            "expires_at": now + 30 * 24 * 3600,
            "activated_at": now,
        },
    )


def verify_activation_online(device_id: str, activation_code: str) -> Dict[str, Any]:
    """Verify activation by backend; fallback to local mock when no URL configured."""
    url = _activation_server_url()
    if not url:
        return _mock_verify_activation(device_id, activation_code)

    body = json.dumps(
        {"device_id": device_id, "activation_code": activation_code}
    ).encode("utf-8")
    req = urllib.request.Request(
        url=url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            return _parse_remote_response(payload)
    except urllib.error.HTTPError as http_err:
        try:
            payload = json.loads(http_err.read().decode("utf-8"))
            return _parse_remote_response(payload)
        except Exception:
            return make_response(5003, f"activation backend http {http_err.code}", None)
    except Exception:
        return make_response(5004, "activation backend unavailable", None)


def _extract_auth_data(
    remote_data: Optional[Dict[str, Any]], device_id: str
) -> Dict[str, Any]:
    now = int(time.time())
    data = remote_data or {}
    return {
        "user_id": int(data.get("user_id", 1001)),
        "device_id": str(data.get("device_id", device_id)),
        "expires_at": int(data.get("expires_at", now + 30 * 24 * 3600)),
        "activated_at": int(data.get("activated_at", now)),
    }


def get_hardware_id() -> str:
    """Return a reasonably stable hardware id for this machine.
    Uses the MAC (uuid.getnode()) combined with platform.node(), hashed.
    """
    node = uuid.getnode()
    host = platform.node() or ""
    raw = f"{node}-{host}"
    return hashlib.sha256(raw.encode()).hexdigest()


@app.get('/')
async def root_page():
    """Activated users go to index, otherwise go to activation page."""
    try:
        device_id = get_hardware_id()
        user = db.get_user_by_device(device_id)
    except Exception:
        user = None
    target_file = "activation.html"
    if user and user.get("activation_code"):
        target_file = "index.html"
    path = os.path.join(os.path.dirname(__file__), '..', 'ui', target_file)
    if os.path.exists(path):
        return FileResponse(path)
    raise HTTPException(status_code=404, detail=f'{target_file} not found')


@app.get('/activation')
async def activate_page():
    path = os.path.join(os.path.dirname(__file__), '..', 'ui', 'activation.html')
    if os.path.exists(path):
        return FileResponse(path)
    raise HTTPException(status_code=404, detail='activation page not found')


@app.get('/home')
async def home_page():
    path = os.path.join(os.path.dirname(__file__), '..', 'ui', 'index.html')
    if os.path.exists(path):
        return FileResponse(path)
    raise HTTPException(status_code=404, detail='home page not found')


@app.post('/activate')
async def activate(req: ActivateRequest):
    device_id = (req.device_id or "").strip()
    activation_code = (req.activation_code or "").strip()
    if not device_id:
        return make_response(1005, "device id required", None)
    if not _validate_activation_code(activation_code):
        return make_response(1001, "Invalid activation code", None)

    already_used = db.get_user_by_activation_code_for_other_device(
        activation_code, device_id
    )
    if already_used:
        return make_response(1004, "Activation code already used", None)

    remote = verify_activation_online(device_id, activation_code)
    if remote.get("code") != 0:
        return remote

    auth_data = _extract_auth_data(remote.get("data"), device_id)
    try:
        db.upsert_user(
            auth_data["user_id"],
            auth_data["device_id"],
            activation_code,
            auth_data["activated_at"],
            auth_data["expires_at"],
        )
    except Exception:
        return make_response(5000, "db error", None)

    return make_response(0, "success", auth_data)


@app.get('/device')
async def get_device():
    """返回设备唯一 ID，供激活页面使用。"""
    try:
        device_id = get_hardware_id()
        return make_response(0, 'ok', {'device_id': device_id})
    except Exception:
        return make_response(500, '获取设备ID失败', None)


@app.get('/auth/status')
async def auth_status():
    """检查本机授权状态，并在已激活时执行后端在线校验。"""
    try:
        device_id = get_hardware_id()
    except Exception:
        device_id = None

    if not device_id:
        return make_response(1005, "device id unavailable", None)

    try:
        user = db.get_user_by_device(device_id)
    except Exception:
        user = None

    if not user or not user.get("activation_code"):
        return make_response(1006, "not activated", None)

    remote = verify_activation_online(device_id, user["activation_code"])
    if remote.get("code") != 0:
        return remote

    auth_data = _extract_auth_data(remote.get("data"), device_id)
    try:
        db.upsert_user(
            auth_data["user_id"],
            auth_data["device_id"],
            user["activation_code"],
            auth_data["activated_at"],
            auth_data["expires_at"],
        )
    except Exception:
        return make_response(5000, "db error", None)

    return make_response(0, "success", auth_data)
