def open_main_window(url: str = "http://127.0.0.1:8000/") -> bool:
    """
    打开桌面窗口并加载指定 URL。
    成功返回 True；失败时抛出异常。
    """
    try:
        import webview  # type: ignore
    except Exception as exc:
        raise RuntimeError("pywebview 不可用，无法打开桌面窗口") from exc

    try:
        webview.create_window(
            title="BTC 5分钟预测交易系统",
            url=url,
            width=1280,
            height=860,
            min_size=(960, 640),
        )
        webview.start(gui=None, debug=False)
        return True
    except Exception as exc:
        raise RuntimeError("窗口模式启动失败") from exc
