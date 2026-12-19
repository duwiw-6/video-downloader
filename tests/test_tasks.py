from pathlib import Path

import pytest

from app.config import ConfigStore
from app.downloader import DownloadManager
from app.models import TaskStatus


def test_enqueue_persists_task(tmp_path: Path):
    config = ConfigStore(tmp_path / "config")
    config.update_settings({"output_dir": str(tmp_path / "downloads")})
    manager = DownloadManager(config)
    task = manager.enqueue(
        {
            "url": "https://example.com/video",
            "title": "Example",
            "metadata": True,
        }
    )
    assert task.status == TaskStatus.queued
    assert manager.get_task(task.id).title == "Example"
    assert config.load_history()[0]["id"] == task.id


def test_pause_cancel_retry_state(tmp_path: Path):
    config = ConfigStore(tmp_path / "config")
    config.update_settings({"output_dir": str(tmp_path / "downloads")})
    manager = DownloadManager(config)
    task = manager.enqueue({"url": "https://example.com/video"})
    assert manager.pause(task.id).status == TaskStatus.paused
    assert manager.cancel(task.id).status == TaskStatus.canceled
