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
import sys

from app.engine import Engine
from desktop_window import open_main_window


def main():
    """
    本地启动流程：
    1) 先启动 FastAPI
    2) 再打开 PyWebView 窗口并访问 /
    3) 窗口关闭后停止 FastAPI
    """
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )

    engine = Engine()
    try:
        asyncio.run(engine.start())
        logging.info("准备打开窗口：%s", engine.base_url)
        open_main_window(engine.base_url)
    except KeyboardInterrupt:
        logging.info("收到中断信号，准备退出...")
    finally:
        try:
            asyncio.run(engine.stop())
        except Exception:
            logging.info("停止引擎时出现异常，已忽略")
        logging.info("程序退出")


if __name__ == '__main__':
    main()
