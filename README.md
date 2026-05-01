# 本地运行前置说明

## Python 版本要求

- 推荐版本：`Python 3.13.x`
- 项目约束：`>=3.13,<3.14`
- 不建议使用 `Python 3.14`（`pywebview/pythonnet` 在 Windows 下可能出现 ABI 兼容问题）

## WebView2 运行时要求（必须）

在 Windows 上使用桌面窗口模式前，请先安装 **最新版 Microsoft Edge WebView2 Runtime (x64)**。

- 安装包名称：`MicrosoftEdgeWebView2RuntimeInstallerX64.exe`
- 官方下载地址（Evergreen Runtime）：
  - <https://developer.microsoft.com/microsoft-edge/webview2/>

如果未安装或版本过旧，可能出现 `ICoreWebView2Environment10` 等初始化错误，导致无法正常打开桌面窗口。

## 建议启动步骤

```bash
uv sync
uv run python main.py
```

测试验证码：A1B2C3D4E5F6G7H8I9J0K1L2M3N4O5P6