ACTIVATION_SIZE = (600, 600)
MAIN_SIZE = (1280, 860)
MAIN_MIN_SIZE = (960, 640)


def resolve_window_size_by_url(url: str) -> tuple[int, int]:
    if url.endswith("/activation_page"):
        return ACTIVATION_SIZE
    return MAIN_SIZE


def open_main_window(url: str = "http://127.0.0.1:8000/activation_page") -> bool:
    """
    打开桌面窗口并加载指定 URL。
    成功返回 True；失败时抛出异常。
    """
    try:
        import webview  # type: ignore
    except Exception as exc:
        raise RuntimeError("pywebview 不可用，无法打开桌面窗口") from exc

    init_width, init_height = resolve_window_size_by_url(url)
    init_min_size = ACTIVATION_SIZE if (init_width, init_height) == ACTIVATION_SIZE else MAIN_MIN_SIZE

    try:
        window = webview.create_window(
            title="BTC 5分钟预测交易系统",
            url=url,
            width=init_width,
            height=init_height,
            min_size=init_min_size,
        )

        def on_loaded() -> None:
            current_url = window.get_current_url() or ""
            width, height = resolve_window_size_by_url(current_url)
            window.resize(width, height)
            window.min_size = ACTIVATION_SIZE if (width, height) == ACTIVATION_SIZE else MAIN_MIN_SIZE

        window.events.loaded += on_loaded
        webview.start(gui=None, debug=False)
        return True
    except Exception as exc:
        raise RuntimeError("窗口模式启动失败") from exc
