import asyncio
import json
import math
import random
import time
import hashlib
import os
import platform
import uuid
from typing import Any, Dict, Optional

import httpx
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import db

app = FastAPI()

try:
    db.init_db()
except Exception:
    pass

VALID_ACTIVATION_CODE = "A1B2C3D4E5F6G7H8I9J0K1L2M3N4O5P6"
AUTH_URL = "http://127.0.0.1:8000/auth"


class ActivateRequest(BaseModel):
    device_id: str
    activation_code: str


class UserAuthInfo(BaseModel):
    user_id: int
    device_id: str
    activation_code: str
    activated_at: int
    expires_at: int


class R(BaseModel):
    code: int
    msg: str
    data: Optional[Dict[str, Any]] = None

    @classmethod
    def ok(cls, data: Optional[Dict[str, Any]] = None) -> "R":
        return cls(code=0, msg="success", data=data)

    @classmethod
    def fail(cls, msg: str) -> "R":
        return cls(code=500, msg=msg, data=None)


# WebSocket endpoint
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """Send simulated BTC price updates every 500ms."""
    await websocket.accept()
    try:
        price = 78000.00
        while True:
            price += random.uniform(-15, 15)
            wobble = math.sin(time.time() / 10.0) * 4.0
            price = round(price + wobble, 2)
            payload = {"price": price, "time": int(time.time() * 1000)}
            await websocket.send_text(json.dumps(payload))
            await asyncio.sleep(0.5)
    except WebSocketDisconnect:
        return
    except Exception:
        try:
            await websocket.close()
        except Exception:
            pass
        return


@app.post("/auth", response_model=R)
async def mock_auth(req: ActivateRequest):
    if req.activation_code != VALID_ACTIVATION_CODE:
        return R.fail("激活码错误")

    now = int(time.time())
    auth = UserAuthInfo(
        user_id=1001,
        device_id=req.device_id,
        activation_code=req.activation_code,
        activated_at=now,
        expires_at=now + 30 * 24 * 3600,
    )
    return R.ok(auth.model_dump())


async def _verify_online(device_id: str, activation_code: str) -> R:
    body = {"device_id": device_id, "activation_code": activation_code}
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            resp = await client.post(AUTH_URL, json=body)
            resp.raise_for_status()
            payload = resp.json()
    except httpx.HTTPStatusError as e:
        try:
            payload = e.response.json()
        except Exception:
            return R.fail(f"后端 HTTP 错误 {e.response.status_code}")
        if not isinstance(payload, dict) or not all(k in payload for k in ("code", "msg", "data")):
            return R.fail("响应格式错误")
        return R(
            code=int(payload["code"]),
            msg=str(payload["msg"]),
            data=payload.get("data"),
        )
    except httpx.RequestError:
        return R.fail("后端不可用")

    if not isinstance(payload, dict):
        return R.fail("无效的后端响应")
    if not all(k in payload for k in ("code", "msg", "data")):
        return R.fail("后端响应格式错误")

    return R(
        code=int(payload["code"]),
        msg=str(payload["msg"]),
        data=payload.get("data"),
    )


def _sync_auth_data(
    device_id: str,
    activation_code: str,
    remote_data: Optional[Dict[str, Any]],
) -> UserAuthInfo:
    now = int(time.time())
    auth = UserAuthInfo(
        user_id=int(remote_data.get("user_id", 1001)) if remote_data else 1001,
        device_id=str(remote_data.get("device_id", device_id)) if remote_data else device_id,
        activation_code=activation_code,
        activated_at=int(remote_data.get("activated_at", now)),
        expires_at=int(remote_data.get("expires_at", now + 30 * 24 * 3600)),
    )
    db.upsert_user(
        auth.user_id,
        auth.device_id,
        activation_code,
        auth.activated_at,
        auth.expires_at,
    )
    return auth


def get_hardware_id() -> str:
    try:
        node = uuid.getnode()
        if (node >> 40) & 0x01:
            base = platform.node() or "unknown"
        else:
            base = str(node)
        raw = f"{base}-{platform.system()}-{platform.release()}"
        return hashlib.sha256(raw.encode()).hexdigest()[:32]
    except Exception:
        return hashlib.sha256(str(uuid.uuid4()).encode()).hexdigest()[:32]


@app.get("/activation_page")
async def activation_page():
    path = os.path.join(os.path.dirname(__file__), "..", "ui", "activation.html")
    if os.path.exists(path):
        return FileResponse(path)
    raise HTTPException(status_code=404, detail="激活页面未找到")


@app.get("/home_page")
async def home_page():
    path = os.path.join(os.path.dirname(__file__), "..", "ui", "index.html")
    if os.path.exists(path):
        return FileResponse(path)
    raise HTTPException(status_code=404, detail="主页未找到")


@app.post("/activate", response_model=R)
async def activate(req: ActivateRequest):
    device_id = req.device_id.strip()
    activation_code = req.activation_code.strip()

    if not device_id:
        return R.fail("需要设备ID")

    if db.get_user_by_activation_code_for_other_device(activation_code, device_id):
        return R.fail("激活码已被使用")

    result = await _verify_online(device_id, activation_code)
    if result.code != 0:
        return result

    try:
        auth = _sync_auth_data(device_id, activation_code, result.data)
    except Exception:
        return R.fail("数据错误")

    return R.ok(auth.model_dump())


@app.get("/device", response_model=R)
async def get_device():
    try:
        device_id = get_hardware_id()
        return R.ok({"device_id": device_id})
    except Exception:
        return R.fail("获取设备ID失败")


@app.get("/auth/status", response_model=R)
async def auth_status():
    try:
        device_id = get_hardware_id()
    except Exception:
        return R.fail("设备ID不可用")

    user = None
    try:
        user = db.get_user_by_device(device_id)
    except Exception:
        pass

    if not user or not user.get("activation_code"):
        return R.fail("未激活")

    activation_code = str(user["activation_code"])
    remote = await _verify_online(device_id, activation_code)
    if remote.code != 0:
        return remote

    try:
        auth = _sync_auth_data(device_id, activation_code, remote.data)
    except Exception:
        return R.fail("数据库错误")

    return R.ok(auth.model_dump())


# --- Static file fallback (registered last) ---
ui_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "ui"))

if os.path.isdir(ui_dir):
    @app.get("/{full_path:path}")
    async def serve_ui(full_path: str):
        # Normalize and protect against path traversal.
        if not full_path or full_path in ("/", "\\"):
            requested = os.path.join(ui_dir, "index.html")
        else:
            requested = os.path.normpath(os.path.join(ui_dir, full_path.lstrip("/")))

        requested_abs = os.path.abspath(requested)
        if not os.path.commonpath([ui_dir, requested_abs]) == ui_dir:
            raise HTTPException(status_code=404, detail="Not found")

        if os.path.isdir(requested_abs):
            index = os.path.join(requested_abs, "index.html")
            if os.path.exists(index):
                return FileResponse(index)
            raise HTTPException(status_code=404, detail="Not found")

        if os.path.exists(requested_abs) and os.path.isfile(requested_abs):
            return FileResponse(requested_abs)

        raise HTTPException(status_code=404, detail="Not found")
