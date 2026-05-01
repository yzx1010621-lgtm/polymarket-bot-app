# SQLite 存储和简单 CRUD
# 提供初始化数据库、users 表，以及常用的查询/写入函数，供 FastAPI 后端调用。

import os
import sqlite3
import threading
import time
from typing import Optional, Dict, Any

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'local_auth.db')

# 确保目录存在
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

_conn_lock = threading.Lock()


def _get_conn() -> sqlite3.Connection:
    """返回一个 sqlite3 连接，设置 row_factory 为 dict 风格。"""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = lambda cursor, row: {col[0]: row[idx] for idx, col in enumerate(cursor.description)}
    return conn


def init_db() -> None:
    """创建 users 表（如果不存在）。"""
    with _conn_lock:
        conn = _get_conn()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    device_id TEXT UNIQUE,
                    activation_code TEXT,
                    activated_at INTEGER,
                    expires_at INTEGER,
                    created_at INTEGER DEFAULT (strftime('%s','now')),
                    updated_at INTEGER DEFAULT (strftime('%s','now'))
                );
                """
            )
            conn.commit()
        finally:
            conn.close()


def get_user_by_device(device_id: str) -> Optional[Dict[str, Any]]:
    with _conn_lock:
        conn = _get_conn()
        try:
            cur = conn.cursor()
            cur.execute("SELECT * FROM users WHERE device_id = ?", (device_id,))
            row = cur.fetchone()
            return row
        finally:
            conn.close()


def get_user_by_activation_code(code: str) -> Optional[Dict[str, Any]]:
    with _conn_lock:
        conn = _get_conn()
        try:
            cur = conn.cursor()
            cur.execute("SELECT * FROM users WHERE activation_code = ?", (code,))
            return cur.fetchone()
        finally:
            conn.close()


def get_user_by_activation_code_for_other_device(code: str, device_id: str) -> Optional[Dict[str, Any]]:
    with _conn_lock:
        conn = _get_conn()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT * FROM users WHERE activation_code = ? AND device_id != ?",
                (code, device_id),
            )
            return cur.fetchone()
        finally:
            conn.close()


def upsert_user(
    user_id: int,
    device_id: str,
    activation_code: str,
    activated_at: int,
    expires_at: int,
) -> Dict[str, Any]:
    """插入或更新用户授权记录，返回最新记录。"""
    now = int(time.time())
    with _conn_lock:
        conn = _get_conn()
        try:
            cur = conn.cursor()
            # 尝试更新已有记录
            cur.execute(
                "UPDATE users SET user_id = ?, activation_code = ?, activated_at = ?, expires_at = ?, updated_at = ? WHERE device_id = ?",
                (user_id, activation_code, activated_at, expires_at, now, device_id),
            )
            if cur.rowcount == 0:
                cur.execute(
                    "INSERT INTO users (user_id, device_id, activation_code, activated_at, expires_at, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (user_id, device_id, activation_code, activated_at, expires_at, now, now),
                )
            conn.commit()
            cur.execute("SELECT * FROM users WHERE device_id = ?", (device_id,))
            return cur.fetchone()
        finally:
            conn.close()


def clear_all_users() -> None:
    """测试/调试用：清空 users 表"""
    with _conn_lock:
        conn = _get_conn()
        try:
            cur = conn.cursor()
            cur.execute("DELETE FROM users")
            conn.commit()
        finally:
            conn.close()
