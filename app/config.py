from __future__ import annotations

import json
import os
import sys
import threading
from pathlib import Path
from typing import Any

from .models import Settings


ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
DEFAULT_OUTPUT = ROOT / "downloads"


class ConfigStore:
    def __init__(self, config_dir: Path | None = None):
        self.config_dir = Path(config_dir or CONFIG_DIR)
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.settings_path = self.config_dir / "settings.json"
        self.history_path = self.config_dir / "history.json"
        self._lock = threading.RLock()

    def load_settings(self) -> Settings:
        with self._lock:
            if self.settings_path.exists():
                data = json.loads(self.settings_path.read_text(encoding="utf-8"))
            else:
                data = {}
            data.setdefault("output_dir", str(DEFAULT_OUTPUT))
            return Settings(**data)

    def save_settings(self, settings: Settings) -> Settings:
        with self._lock:
            self.settings_path.write_text(
                json.dumps(settings.model_dump(), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            return settings

    def update_settings(self, patch: dict[str, Any]) -> Settings:
        current = self.load_settings().model_dump()
        current.update({k: v for k, v in patch.items() if v is not None})
        settings = Settings(**current)
        return self.save_settings(settings)

    def load_history(self) -> list[dict[str, Any]]:
        with self._lock:
            if not self.history_path.exists():
                return []
            try:
                return json.loads(self.history_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                return []

    def save_history(self, history: list[dict[str, Any]]) -> None:
        with self._lock:
            tmp = self.history_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, self.history_path)
