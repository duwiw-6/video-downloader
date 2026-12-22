from __future__ import annotations

import asyncio
import json
import re
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .adapters import AdapterRegistry
from .config import ConfigStore
from .models import FormatOption, TaskStatus, TaskView, VideoInfo
from .security import UrlValidationError, redact, resolve_output_dir, safe_filename, validate_url


PROGRESS_RE = re.compile(r"\[download\]\s+(\d+(?:\.\d+)?)%")
SPEED_RE = re.compile(r"at\s+([^\s]+/s)")
ETA_RE = re.compile(r"ETA\s+([0-9:]+)")
DEST_RE = re.compile(r"\[download\]\s+Destination:\s+(.+)")


class DownloadError(RuntimeError):
    pass


def _ytdlp_command(args: list[str]) -> list[str]:
    # In a frozen build sys.executable is VideoDownloader, not Python.
    if getattr(sys, "frozen", False):
        return [sys.executable, "--_yt-dlp", *args]
    return [sys.executable, "-m", "yt_dlp", *args]


def _format_selector(format_id: str | None, audio_only: bool, default: str) -> str:
    if audio_only:
        return "bestaudio/best"
    if format_id:
        # The UI sends a concrete ID, not a yt-dlp selector expression.
        # A generic direct file may have an ID equal to its extension (e.g. webm).
        # Selecting by exact ID avoids interpreting it as a video/audio extension.
        return f"all[format_id={json.dumps(format_id, ensure_ascii=False)}]"
    return default


def _run_ytdlp(args: list[str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        _ytdlp_command(args),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


class DownloadManager:
    def __init__(self, config: ConfigStore | None = None, registry: AdapterRegistry | None = None):
        self.config = config or ConfigStore()
        self.registry = registry or AdapterRegistry()
        self._tasks: dict[str, TaskView] = {}
        self._order: list[str] = []
        self._cancel_events: dict[str, threading.Event] = {}
        self._pause_events: dict[str, threading.Event] = {}
        self._lock = threading.RLock()
        self._active: dict[str, threading.Thread] = {}
        self._load_history()

    def _load_history(self) -> None:
        for raw in self.config.load_history():
            try:
                task = TaskView(**raw)
            except Exception:
                continue
            if task.status in {TaskStatus.downloading, TaskStatus.probing, TaskStatus.queued}:
                task.status = TaskStatus.paused
            self._tasks[task.id] = task
            self._order.append(task.id)

    def _persist(self) -> None:
        with self._lock:
            self.config.save_history([self._tasks[tid].model_dump(mode="json") for tid in self._order if tid in self._tasks])

    def list_tasks(self) -> list[TaskView]:
        with self._lock:
            return [self._tasks[tid] for tid in self._order if tid in self._tasks]

    def get_task(self, task_id: str) -> TaskView:
        with self._lock:
            if task_id not in self._tasks:
                raise KeyError(task_id)
            return self._tasks[task_id]

    def probe(self, url: str, proxy: str | None = None) -> VideoInfo:
        url = validate_url(url)
        settings = self.config.load_settings()
        adapter = self.registry.get(url)
        options: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "noplaylist": True,
            "cookiesfrombrowser": None,
        }
        options = adapter.prepare_options(options, url)
        if settings.cookies_file:
            options["cookiefile"] = settings.cookies_file
        if proxy or settings.proxy:
            options["proxy"] = proxy or settings.proxy
        try:
            result = _run_ytdlp(["--dump-single-json", "--no-warnings", "--skip-download", url], timeout=90)
        except subprocess.TimeoutExpired as exc:
            raise DownloadError("Probe timed out while contacting the platform") from exc
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "").strip().splitlines()
            raise DownloadError("Unable to read video metadata: " + (detail[-1] if detail else "yt-dlp failed"))
        try:
            info = json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            raise DownloadError("Platform returned invalid metadata") from exc
        formats: list[FormatOption] = []
        for item in info.get("formats") or []:
            if item.get("format_id") is None:
                continue
            resolution = item.get("resolution") or item.get("height")
            if resolution and isinstance(resolution, int):
                resolution = f"{resolution}p"
            label_bits = [str(item.get("format_id")), str(resolution or "audio/video")]
            if item.get("fps"):
                label_bits.append(f"{item['fps']:.0f}fps")
            if item.get("ext"):
                label_bits.append(str(item["ext"]))
            formats.append(
                FormatOption(
                    format_id=str(item["format_id"]),
                    label=" · ".join(label_bits),
                    ext=item.get("ext"),
                    resolution=str(resolution) if resolution else None,
                    filesize=item.get("filesize") or item.get("filesize_approx"),
                    fps=item.get("fps"),
                    vcodec=item.get("vcodec"),
                    acodec=item.get("acodec"),
                )
            )
        subtitles = sorted((info.get("subtitles") or {}).keys())
        return VideoInfo(
            title=info.get("title") or "Untitled",
            uploader=info.get("uploader") or info.get("channel"),
            duration=info.get("duration"),
            thumbnail=info.get("thumbnail"),
            webpage_url=info.get("webpage_url") or url,
            platform=adapter.display_name,
            formats=formats,
            subtitles=subtitles,
            description=info.get("description"),
        )

    def enqueue(self, request: dict[str, Any]) -> TaskView:
        url = validate_url(request["url"])
        settings = self.config.load_settings()
        output_dir = resolve_output_dir(request.get("output_dir"), settings.output_dir)
        now = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        task_id = f"task-{int(time.time() * 1000)}-{len(self._tasks) + 1}"
        task = TaskView(
            id=task_id,
            url=url,
            title=request.get("title") or urlparse_host(url),
            platform=self.registry.get(url).display_name,
            status=TaskStatus.queued,
            created_at=now,
            updated_at=now,
            output_dir=output_dir,
            format_id=request.get("format_id"),
            audio_only=bool(request.get("audio_only", False)),
            subtitles=bool(request.get("subtitles", False)),
            metadata=bool(request.get("metadata", True)),
            proxy=request.get("proxy") or settings.proxy,
        )
        with self._lock:
            self._tasks[task_id] = task
            self._order.append(task_id)
            self._cancel_events[task_id] = threading.Event()
            self._pause_events[task_id] = threading.Event()
        self._persist()
        return task

    def start(self, task_id: str) -> TaskView:
        task = self.get_task(task_id)
        if task.status == TaskStatus.completed:
            return task
        with self._lock:
            if task_id in self._active and self._active[task_id].is_alive():
                return task
            self._cancel_events.setdefault(task_id, threading.Event())
            self._pause_events.setdefault(task_id, threading.Event())
            task.status = TaskStatus.queued
            task.error = None
            task.updated_at = time.strftime("%Y-%m-%dT%H:%M:%S%z")
            worker = threading.Thread(target=self._run_task, args=(task_id,), daemon=True)
            self._active[task_id] = worker
        self._persist()
        worker.start()
        return task

    def pause(self, task_id: str) -> TaskView:
        task = self.get_task(task_id)
        with self._lock:
            event = self._pause_events.setdefault(task_id, threading.Event())
            event.set()
            if task.status in {TaskStatus.queued, TaskStatus.probing, TaskStatus.downloading}:
                task.status = TaskStatus.paused
            task.updated_at = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        self._persist()
        return task

    def cancel(self, task_id: str) -> TaskView:
        task = self.get_task(task_id)
        with self._lock:
            self._cancel_events.setdefault(task_id, threading.Event()).set()
            self._pause_events.setdefault(task_id, threading.Event()).set()
            if task.status not in {TaskStatus.completed}:
                task.status = TaskStatus.canceled
            task.updated_at = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        self._persist()
        return task

    def retry(self, task_id: str) -> TaskView:
        task = self.get_task(task_id)
        task.status = TaskStatus.queued
        task.error = None
        return self.start(task_id)

    def _run_task(self, task_id: str) -> None:
        task = self.get_task(task_id)
        settings = self.config.load_settings()
        cancel_event = self._cancel_events[task_id]
        pause_event = self._pause_events[task_id]
        task.status = TaskStatus.probing
        task.updated_at = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        self._persist()
        try:
            info = self.probe(task.url, task.proxy)
            with self._lock:
                task.title = info.title
                task.platform = info.platform
            task.status = TaskStatus.downloading
            task.updated_at = time.strftime("%Y-%m-%dT%H:%M:%S%z")
            self._persist()
            output_dir = resolve_output_dir(task.output_dir, settings.output_dir)
            format_selector = _format_selector(task.format_id, task.audio_only, settings.default_format)
            outtmpl = str(Path(output_dir) / "%(title).180B [%(id)s].%(ext)s")
            args = [
                "--newline",
                "--no-playlist",
                "--retries", str(settings.retries),
                "--fragment-retries", str(settings.retries),
                "-f", format_selector,
                "-o", outtmpl,
            ]
            if task.subtitles or settings.write_subtitles:
                args += ["--write-subs", "--write-auto-subs", "--sub-langs", "en.*,zh.*"]
            if task.metadata or settings.write_metadata:
                args += ["--write-info-json"]
            if settings.embed_thumbnail:
                args += ["--embed-thumbnail"]
            if task.audio_only:
                args += ["--extract-audio", "--audio-format", "mp3"]
            if settings.rate_limit:
                args += ["--limit-rate", settings.rate_limit]
            if settings.cookies_file:
                args += ["--cookies", settings.cookies_file]
            if task.proxy:
                args += ["--proxy", task.proxy]
            args.append(task.url)
            proc = subprocess.Popen(
                _ytdlp_command(args),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            while True:
                if cancel_event.is_set():
                    proc.terminate()
                    task.status = TaskStatus.canceled
                    break
                if pause_event.is_set():
                    proc.terminate()
                    task.status = TaskStatus.paused
                    break
                line = proc.stdout.readline() if proc.stdout else ""
                if line:
                    self._parse_progress(task, line)
                    continue
                if proc.poll() is not None:
                    break
                time.sleep(0.05)
            if task.status in {TaskStatus.canceled, TaskStatus.paused}:
                self._persist()
                return
            if proc.returncode == 0:
                task.status = TaskStatus.completed
                task.progress = 100.0
                task.error = None
            else:
                task.status = TaskStatus.failed
                task.error = "Download failed. Check the URL, format and network settings."
        except UrlValidationError as exc:
            task.status = TaskStatus.failed
            task.error = str(exc)
        except Exception as exc:  # noqa: BLE001
            task.status = TaskStatus.failed
            task.error = redact(str(exc)) or "Unexpected download error"
        finally:
            task.updated_at = time.strftime("%Y-%m-%dT%H:%M:%S%z")
            self._persist()

    def _parse_progress(self, task: TaskView, line: str) -> None:
        percent = PROGRESS_RE.search(line)
        if percent:
            task.progress = max(0.0, min(100.0, float(percent.group(1))))
        speed = SPEED_RE.search(line)
        if speed:
            task.speed = speed.group(1)
        eta = ETA_RE.search(line)
        if eta:
            task.eta = eta.group(1)
        dest = DEST_RE.search(line)
        if dest:
            task.filename = dest.group(1).strip()
        task.updated_at = time.strftime("%Y-%m-%dT%H:%M:%S%z")


def urlparse_host(url: str) -> str:
    from urllib.parse import urlparse

    return (urlparse(url).hostname or "video").replace("www.", "")
