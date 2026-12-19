from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse


@dataclass(frozen=True)
class AdapterMatch:
    name: str
    display_name: str
    confidence: float = 1.0


class PlatformAdapter(ABC):
    """Base interface for platform-specific behavior.

    yt-dlp performs the actual extraction; adapters add platform metadata,
    validation and optional post-processing hooks.
    """

    name: str = "generic"
    display_name: str = "Generic"
    domains: tuple[str, ...] = ()

    def match(self, url: str) -> bool:
        host = (urlparse(url).hostname or "").lower().rstrip(".")
        return any(host == d or host.endswith("." + d) for d in self.domains)

    @abstractmethod
    def prepare_options(self, options: dict[str, Any], url: str) -> dict[str, Any]:
        return options


class GenericAdapter(PlatformAdapter):
    name = "generic"
    display_name = "Generic"

    def prepare_options(self, options: dict[str, Any], url: str) -> dict[str, Any]:
        return options


class YouTubeAdapter(PlatformAdapter):
    name = "youtube"
    display_name = "YouTube"
    domains = ("youtube.com", "youtu.be", "music.youtube.com")

    def prepare_options(self, options: dict[str, Any], url: str) -> dict[str, Any]:
        options.setdefault("extractor_args", {})
        return options


class BilibiliAdapter(PlatformAdapter):
    name = "bilibili"
    display_name = "Bilibili"
    domains = ("bilibili.com", "b23.tv", "bilibili.tv")

    def prepare_options(self, options: dict[str, Any], url: str) -> dict[str, Any]:
        return options


class VimeoAdapter(PlatformAdapter):
    name = "vimeo"
    display_name = "Vimeo"
    domains = ("vimeo.com", "player.vimeo.com")

    def prepare_options(self, options: dict[str, Any], url: str) -> dict[str, Any]:
        return options


class TwitterAdapter(PlatformAdapter):
    name = "twitter"
    display_name = "X / Twitter"
    domains = ("twitter.com", "x.com")

    def prepare_options(self, options: dict[str, Any], url: str) -> dict[str, Any]:
        return options


class TikTokAdapter(PlatformAdapter):
    name = "tiktok"
    display_name = "TikTok"
    domains = ("tiktok.com",)

    def prepare_options(self, options: dict[str, Any], url: str) -> dict[str, Any]:
        return options


class AdapterRegistry:
    def __init__(self, adapters: list[PlatformAdapter] | None = None):
        self._adapters = adapters or [
            YouTubeAdapter(),
            BilibiliAdapter(),
            VimeoAdapter(),
            TwitterAdapter(),
            TikTokAdapter(),
        ]
        self._fallback = GenericAdapter()

    def get(self, url: str) -> PlatformAdapter:
        for adapter in self._adapters:
            if adapter.match(url):
                return adapter
        return self._fallback

    def list(self) -> list[dict[str, str]]:
        return [
            {"name": a.name, "display_name": a.display_name}
            for a in [*self._adapters, self._fallback]
        ]
