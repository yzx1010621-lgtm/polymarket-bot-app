# 获取屏幕分辨率，ACTIVATION_SIZE 保持不变
import ctypes
from typing import cast


def _get_screen_size() -> tuple[int, int]:
    try:
        user32 = ctypes.windll.user32
        # 使 DPI 感知，以便在高 DPI 屏幕上获得正确分辨率（有些 Python/环境下静态分析器无法识别这些符号）
        try:
            set_dpi = getattr(user32, "SetProcessDPIAware", None)
            if callable(set_dpi):
                set_dpi()
        except Exception:
            pass

        get_sys_metrics = getattr(user32, "GetSystemMetrics", None)
        if callable(get_sys_metrics):
            # 使用 typing.cast 将返回值视为 int，以满足类型检查器
            width = cast(int, get_sys_metrics(0))
            height = cast(int, get_sys_metrics(1))
            return (width, height)
        # 如果无法调用 GetSystemMetrics，则回退
        return (1280, 860)
    except Exception:
        # 回退到一个合理的默认值
        return (1280, 860)

SCREEN_SIZE = _get_screen_size()
ACTIVATION_SIZE = (600, 600)
# 将主窗口尺寸和最小尺寸设置为屏幕分辨率（全屏）
MAIN_SIZE = SCREEN_SIZE
MAIN_MIN_SIZE = SCREEN_SIZE


def _center_coordinates(window_width: int, window_height: int) -> tuple[int, int]:
    """返回使窗口在屏幕上居中的左上角坐标 (x, y)。"""
    screen_w, screen_h = SCREEN_SIZE
    x = max(0, (screen_w - window_width) // 2)
    y = max(0, (screen_h - window_height) // 2)
    return (x, y)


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

    # 计算初始居中位置
    init_x, init_y = _center_coordinates(init_width, init_height)

    try:
        window = webview.create_window(
            title="BTC 5分钟预测交易系统",
            url=url,
            width=init_width,
            height=init_height,
            x=init_x,
            y=init_y,
            min_size=init_min_size,
        )

        def on_loaded() -> None:
            current_url = window.get_current_url() or ""
            width, height = resolve_window_size_by_url(current_url)
            window.resize(width, height)
            # 在调整大小后重新居中窗口
            x, y = _center_coordinates(width, height)
            try:
                # 有些后端可能不支持 move，忽略异常
                window.move(x, y)
            except Exception:
                pass
            window.min_size = ACTIVATION_SIZE if (width, height) == ACTIVATION_SIZE else MAIN_MIN_SIZE

        window.events.loaded += on_loaded
        webview.start(gui=None, debug=False)
        return True
    except Exception as exc:
        raise RuntimeError("窗口模式启动失败") from exc
