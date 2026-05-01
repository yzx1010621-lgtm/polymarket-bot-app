# 启动入口（核心）
# -*- coding: utf-8 -*-
"""
main.py
- 程序的入口点：负责启动事件循环、初始化 Engine 并管理程序生命周期。
- 包含日志配置、信号/异常处理，以及在 Windows 和类 Unix 平台上尽量一致的优雅关闭。

使用说明：直接运行 `python main.py` 即可启动。Engine 的具体行为由 app/engine.py 实现。
"""

import asyncio
import logging
import signal
import sys
from app.engine import Engine


async def _run() -> int:
    """
    异步主函数：创建并启动 Engine，然后等待其完成。
    返回退出码（0 表示正常退出）。
    """
    # 创建引擎实例
    engine = Engine()

    # 启动引擎（非阻塞）
    await engine.start()

    # 在后台运行，直到引擎停止
    try:
        await engine.wait_stopped()
        return 0
    except Exception as e:
        logging.exception("Engine 运行过程中发生未处理异常：%s", e)
        # 尝试优雅停止
        try:
            await engine.stop()
        except Exception:
            logging.exception("停止引擎时发生异常")
        return 1


def _install_signals(loop: asyncio.AbstractEventLoop, engine: Engine):
    """
    为主事件循环安装信号处理器：在接收到中断或终止信号时触发引擎停止流程。
    在 Windows 上，只有 SIGINT 被普遍支持（Ctrl+C）。
    在类 Unix 平台，尝试注册 SIGTERM。

    使用 loop.call_soon_threadsafe 在事件循环线程安全地调度协程创建。
    """

    def _on_signal(signame: str) -> None:
        logging.info("接收到信号 %s，开始停止引擎...", signame)
        # 在事件循环线程安全地调度停止协程
        loop.call_soon_threadsafe(lambda: asyncio.create_task(engine.stop()))

    try:
        # add_signal_handler 接受无参回调
        loop.add_signal_handler(signal.SIGINT, lambda: _on_signal('SIGINT'))
    except NotImplementedError:
        # Windows 在某些 Python 版本下不支持 add_signal_handler，提供同步信号处理器
        def _sync_sigint_handler(signum, frame):
            # 符合 signal.signal 要求的签名 (signum, frame)
            loop.call_soon_threadsafe(lambda: asyncio.create_task(engine.stop()))

        signal.signal(signal.SIGINT, _sync_sigint_handler)

    # SIGTERM 可能在 Windows 上不可用或不产生预期效果，故尝试性注册
    if hasattr(signal, 'SIGTERM'):
        try:
            loop.add_signal_handler(signal.SIGTERM, lambda: _on_signal('SIGTERM'))
        except NotImplementedError:
            def _sync_sigterm_handler(signum, frame):
                loop.call_soon_threadsafe(lambda: asyncio.create_task(engine.stop()))

            try:
                signal.signal(signal.SIGTERM, _sync_sigterm_handler)
            except Exception:
                # 忽略无法注册的信号
                pass


def main():
    """
    同步入口：配置日志，启动 asyncio 事件循环并运行异步主逻辑。
    """
    # 基本日志配置，方便调试和排错
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    # 事先创建 Engine 实例，以便注册信号时引用
    engine = Engine()

    _install_signals(loop, engine)

    try:
        # 在事件循环中运行 _run()，但因为 _run 会再次创建 Engine，使用直接方式运行 Engine
        # 为避免重复创建并保持信号处理一致，我们直接在这里启动引擎并等待
        loop.run_until_complete(engine.start())
        loop.run_until_complete(engine.wait_stopped())
    except KeyboardInterrupt:
        logging.info("KeyboardInterrupt: 请求停止...")
        loop.run_until_complete(engine.stop())
    except Exception:
        logging.exception("主循环发生异常，准备退出")
    finally:
        # 确保所有任务取消并关闭事件循环
        try:
            pending = asyncio.all_tasks(loop=loop)
            for task in pending:
                task.cancel()
            loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
        except Exception:
            pass
        finally:
            loop.close()
            logging.info("事件循环已关闭，程序退出")


if __name__ == '__main__':
    main()
