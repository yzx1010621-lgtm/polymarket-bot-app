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

import asyncio
import logging
from typing import Optional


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
        # 用于通知停止的事件
        self._stop_event = asyncio.Event()
        # 后台主任务句柄
        self._main_task: Optional[asyncio.Task] = None
        # 标志当前是否处于运行中
        self._running = False

    async def start(self) -> None:
        """
        启动引擎：创建并调度后台主任务。
        可被多次调用，但只有第一次调用会真正启动。
        """
        if self._running:
            logging.debug("Engine 已经在运行，start() 调用被忽略")
            return

        logging.info("Engine 开始启动...")
        # 清除停止事件，表示运行状态
        self._stop_event.clear()
        self._running = True

        # 在事件循环中创建后台任务执行主逻辑
        self._main_task = asyncio.create_task(self._run_main())

    async def _run_main(self) -> None:
        """
        引擎的主循环函数。当前实现为演示用途：每秒一次空循环，直到收到停止信号。
        在真实项目中，在此处调用策略调度、网络连接、数据处理等逻辑。

        注意：要妥善处理 asyncio.CancelledError，以便在取消任务时能够优雅退出。
        """
        logging.info("Engine 主任务已启动")
        try:
            # 主循环：一直运行直到收到停止事件
            while not self._stop_event.is_set():
                # TODO: 在此放置实际的主周期性工作，例如读取消息、调度策略、心跳等
                await asyncio.sleep(1)  # 占位：让出控制权，避免阻塞事件循环

        except asyncio.CancelledError:
            logging.info("Engine 主任务收到取消请求，准备退出")
            raise
        except Exception:
            logging.exception("Engine 主任务发生未处理异常")
        finally:
            # 标记为已停止，确保等待器能被唤醒
            self._running = False
            self._stop_event.set()
            logging.info("Engine 主任务已退出")

    async def stop(self) -> None:
        """
        请求停止引擎：设置停止事件并取消后台任务，等待其结束。
        可以被重复调用。
        """
        if not self._running and self._stop_event.is_set():
            logging.debug("Engine 已经停止，stop() 调用被忽略")
            return

        logging.info("Engine 正在停止...")
        # 通知主循环退出
        self._stop_event.set()

        # 如果主任务存在，取消并等待其结束
        if self._main_task is not None:
            self._main_task.cancel()
            try:
                await self._main_task
            except asyncio.CancelledError:
                # 取消是预期行为
                pass
            except Exception:
                logging.exception("等待主任务结束时发生异常")

        self._running = False
        logging.info("Engine 已停止")

    async def wait_stopped(self) -> None:
        """
        等待引擎完全停止（直到 stop() 完成并且主任务退出）。
        在外部调用时会阻塞当前协程直到引擎停止。
        """
        await self._stop_event.wait()

    def is_running(self) -> bool:
        """
        返回引擎当前的运行状态。
        """
        return self._running
