# 技术方案

## 架构

```text
Browser UI (static/index.html)
        │ REST / JSON
FastAPI (app/main.py)
        ├─ ConfigStore (config.py)
        ├─ DownloadManager (downloader.py)
        │    ├─ AdapterRegistry (adapters.py)
        │    └─ yt-dlp subprocess
        └─ Security helpers (security.py)
```

## 任务生命周期

`queued → probing → downloading → completed`

异常路径：`failed`；用户操作路径：`paused` / `canceled`；暂停后再次启动会重新进入队列并复用 yt-dlp 的断点续传能力。

## 安全边界

- 只允许 `http` / `https`。
- DNS 解析后拒绝 loopback、private、link-local、multicast、reserved 地址。
- 平台解析和下载通过参数数组调用 yt-dlp，不拼接 shell 命令。
- 输出目录使用 `Path.resolve()` 后创建，文件名通过 `safe_filename` 清洗。
- 错误文本和日志对 token/key/password/secret 查询参数做脱敏。

## 扩展点

- `PlatformAdapter.match()`：域名识别。
- `PlatformAdapter.prepare_options()`：平台特定 yt-dlp 选项。
- `AdapterRegistry`：集中注册和回退到 generic adapter。
