import hashlib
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


def get_hardware_id() -> str:
    """Return a reasonably stable hardware id for this machine.
    Uses the MAC (uuid.getnode()) combined with platform.node(), hashed.
    """
    node = uuid.getnode()
    host = platform.node() or ""
    raw = f"{node}-{host}"
    return hashlib.sha256(raw.encode()).hexdigest()


@app.get('/')
async def activate_page():
    path = os.path.join(os.path.dirname(__file__), '..', 'ui', 'activation.html')
    if os.path.exists(path):
        return FileResponse(path)
    raise HTTPException(status_code=404, detail='activation page not found')


@app.post('/activate')
async def activate(req: ActivateRequest):
    if not _validate_activation_code(req.activation_code):
        return make_response(400, 'invalid activation code', None)

    now = int(time.time())
    # For demo purposes user_id is fixed; in real setup this should come from a license server
    user_id = 1001
    # expiry: 30 days from now
    expires_at = now + 30 * 24 * 3600

    try:
        user = db.upsert_user(user_id, req.device_id, req.activation_code, now, expires_at)
    except Exception as e:
        return make_response(500, 'db error', None)

    data = {
        'user_id': user.get('user_id') if user else user_id,
        'device_id': req.device_id,
        'expires_at': expires_at,
    }
    return make_response(0, '成功', data)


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
    """检查本机是否已激活并且未过期。返回 code=0 时表示允许访问。"""
    try:
        device_id = get_hardware_id()
    except Exception:
        device_id = None

    if not device_id:
        return make_response(401, 'device id unavailable', None)

    try:
        user = db.get_user_by_device(device_id)
    except Exception:
        user = None

    now = int(time.time())
    if user and user.get('expires_at', 0) > now:
        data = {
            'user_id': user.get('user_id'),
            'device_id': device_id,
            'expires_at': user.get('expires_at'),
        }
        return make_response(0, 'activated', data)

    return make_response(401, '未激活', None)
