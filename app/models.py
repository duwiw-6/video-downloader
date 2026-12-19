from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    queued = "queued"
    probing = "probing"
    downloading = "downloading"
    paused = "paused"
    completed = "completed"
    failed = "failed"
    canceled = "canceled"


class FormatOption(BaseModel):
    format_id: str
    label: str
    ext: str | None = None
    resolution: str | None = None
    filesize: int | None = None
    fps: float | None = None
    vcodec: str | None = None
    acodec: str | None = None


class VideoInfo(BaseModel):
    title: str
    uploader: str | None = None
    duration: float | None = None
    thumbnail: str | None = None
    webpage_url: str
    platform: str
    formats: list[FormatOption] = Field(default_factory=list)
    subtitles: list[str] = Field(default_factory=list)
    description: str | None = None


class ProbeRequest(BaseModel):
    url: str


class DownloadRequest(BaseModel):
    url: str
    format_id: str | None = None
    audio_only: bool = False
    subtitles: bool = False
    metadata: bool = True
    output_dir: str | None = None
    proxy: str | None = None


class TaskView(BaseModel):
    id: str
    url: str
    title: str = ""
    platform: str = ""
    status: TaskStatus = TaskStatus.queued
    progress: float = 0.0
    speed: str | None = None
    eta: str | None = None
    downloaded_bytes: int | None = None
    total_bytes: int | None = None
    filename: str | None = None
    error: str | None = None
    created_at: str
    updated_at: str
    output_dir: str | None = None
    format_id: str | None = None
    audio_only: bool = False
    subtitles: bool = False
    metadata: bool = True
    proxy: str | None = None


class Settings(BaseModel):
    output_dir: str
    max_concurrent: int = 2
    proxy: str | None = None
    cookies_file: str | None = None
    default_format: str = "bestvideo+bestaudio/best"
    retries: int = 3
    rate_limit: str | None = None
    embed_thumbnail: bool = True
    write_metadata: bool = True
    write_subtitles: bool = False
    audio_only: bool = False


class SettingsUpdate(BaseModel):
    output_dir: str | None = None
    max_concurrent: int | None = None
    proxy: str | None = None
    cookies_file: str | None = None
    default_format: str | None = None
    retries: int | None = None
    rate_limit: str | None = None
    embed_thumbnail: bool | None = None
    write_metadata: bool | None = None
    write_subtitles: bool | None = None
    audio_only: bool | None = None


class ErrorResponse(BaseModel):
    detail: str
    code: str | None = None
    context: dict[str, Any] | None = None
