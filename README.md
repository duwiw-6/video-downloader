# Video Downloader

一个本地运行的、可扩展的多平台视频下载器。核心解析和下载由 `yt-dlp` 完成，项目只负责安全的任务编排、队列状态和 UI。

## 功能

- 粘贴 URL 自动识别平台并解析标题、作者、时长、清晰度、格式和字幕
- 单任务/批量队列、暂停、继续、取消、重试
- 下载进度、速度、ETA 和文件名显示
- 保存目录、代理、Cookie 文件、默认格式、重试次数设置
- 音频提取、字幕、元数据、缩略图嵌入
- 平台适配器接口，新增平台不需要改核心下载流程
- URL 协议、SSRF、本地网络和路径安全校验

## 安装

```powershell
cd C:\video-downloader
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

需要 `ffmpeg` 在 PATH 中，或者通过 yt-dlp 的 `--ffmpeg-location` 配置。Windows 可以安装 ffmpeg，或使用 Scoop/Chocolatey。

## 运行

```powershell
python run.py
```

打开 <http://127.0.0.1:8765>。

## 目录结构

```text
video-downloader/
├─ app/
│  ├─ main.py          # FastAPI 路由和静态页面
│  ├─ downloader.py    # yt-dlp 解析、队列和任务状态
│  ├─ adapters.py      # 平台适配器接口
│  ├─ config.py        # 配置和历史持久化
│  ├─ models.py        # Pydantic 数据模型
│  └─ security.py      # URL/路径/敏感信息校验
├─ static/              # 本地 Web UI
├─ tests/               # 单元测试
├─ config/              # 配置示例和运行时配置
└─ run.py
```

## 新增平台

在 `app/adapters.py` 中继承 `PlatformAdapter`：

```python
class ExampleAdapter(PlatformAdapter):
    name = "example"
    display_name = "Example"
    domains = ("example.com",)

    def prepare_options(self, options, url):
        return options
```

然后把实例加入 `AdapterRegistry` 的默认列表。实际提取仍由 yt-dlp 完成，适配器负责域名识别和平台特定的选项。

## 测试

```powershell
pytest -q
```

## 安全与合规

- 只下载用户有权访问、保存和使用的公开或自有内容。
- 不绕过 DRM、付费墙、验证码、访问控制或平台安全限制。
- 不内置盗版资源站或未授权批量抓取功能。
- 配置和日志不写入 Cookie、Token、代理密码；UI 中不回显 Cookie 文件内容。
- URL 只允许 `http` / `https`，并阻止本地地址、私网地址和元数据地址。

## Windows 打包

```powershell
python -m pip install -r requirements.txt
.\build_windows.ps1
```

生成文件在 `dist\VideoDownloader\`。运行时需要可用的 `ffmpeg`；可以把它放在应用目录并通过配置指定，或确保系统 PATH 中可用。

打包脚本会自动验证 EXE 的 yt-dlp 子进程、健康检查接口、网页静态资源和任务列表。程序由 `VideoDownloader.exe` 启动，默认地址仍是 <http://127.0.0.1:8765>。请保留整个 `dist\VideoDownloader\` 目录并存放在可写位置，配置与默认下载目录位于可执行文件旁边。
