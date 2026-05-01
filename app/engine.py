# 主循环调度器
# -*- coding: utf-8 -*-
"""
app/engine.py
- 提供一个简单可用的 Engine 类，负责管理程序的主任务生命周期。
- Engine 提供 start(), stop(), wait_stopped() 三个异步接口，主入口 main.py 会调用它们。

实现要点：
- 使用 asyncio.Event 来表示停止信号（stop event）。
- 使用 asyncio.Task 运行后台主循环（_run_main），以便可以优雅取消。
- 方法带有详细中文注释，便于后续扩展。
"""

import logging
import socket
import threading
import time
from typing import Optional

import uvicorn


class Engine:
    """
    简单的异步引擎实现。

    特性：
    - start(): 启动引擎并在后台运行主任务
    - stop(): 请求引擎停止并等待主任务结束
    - wait_stopped(): 等待引擎完全停止

    说明：当前实现为模版/demo，主循环中用 sleep 占位；在实际项目中应在 _run_main 中替换为真实逻辑。
    """

    def __init__(self) -> None:
        self._host = "127.0.0.1"
        self._port = 8000
        self._server: Optional[uvicorn.Server] = None
        self._server_thread: Optional[threading.Thread] = None
        self._stopped_event = threading.Event()
        self._running = False

    @property
    def base_url(self) -> str:
        return f"http://{self._host}:{self._port}/activation_page"

    def _wait_port_ready(self, timeout_seconds: float = 8.0) -> bool:
        deadline = time.time() + timeout_seconds
        while time.time() < deadline:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.settimeout(0.4)
                if sock.connect_ex((self._host, self._port)) == 0:
                    return True
            time.sleep(0.1)
        return False

    def _run_server(self) -> None:
        try:
            if self._server is not None:
                self._server.run()
        finally:
            self._stopped_event.set()
            self._running = False

    async def start(self) -> None:
        """
        启动引擎：创建并调度后台主任务。
        可被多次调用，但只有第一次调用会真正启动。
        """
        if self._running:
            logging.debug("Engine 已经在运行，start() 调用被忽略")
            return

        logging.info("Engine 开始启动 FastAPI...")
        self._stopped_event.clear()
        self._running = True
        config = uvicorn.Config(
            "app.api:app",
            host=self._host,
            port=self._port,
            log_level="info",
            reload=False,
        )
        self._server = uvicorn.Server(config)
        self._server_thread = threading.Thread(
            target=self._run_server,
            name="uvicorn-server-thread",
            daemon=True,
        )
        self._server_thread.start()

        if not self._wait_port_ready():
            self._running = False
            raise RuntimeError(f"FastAPI 启动失败，端口 {self._port} 未就绪")
        logging.info("FastAPI 已启动：%s", self.base_url)

    async def stop(self) -> None:
        """
        请求停止引擎：设置停止事件并取消后台任务，等待其结束。
        可以被重复调用。
        """
        if not self._running:
            return

        logging.info("Engine 正在停止 FastAPI...")
        if self._server is not None:
            self._server.should_exit = True

        if self._server_thread is not None and self._server_thread.is_alive():
            self._server_thread.join(timeout=5)

        self._running = False
        self._stopped_event.set()
        logging.info("Engine 已停止")

    async def wait_stopped(self, timeout: Optional[float] = None) -> bool:
        return self._stopped_event.wait(timeout=timeout)

    def is_running(self) -> bool:
        """
        返回引擎当前的运行状态。
        """
        return self._running
