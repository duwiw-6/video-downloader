import sys
from app.downloader import _ytdlp_command


def test_source_ytdlp_invocation(monkeypatch):
    monkeypatch.delattr(sys, 'frozen', raising=False)
    assert _ytdlp_command(['--version']) == [sys.executable, '-m', 'yt_dlp', '--version']


def test_frozen_ytdlp_invocation(monkeypatch):
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    assert _ytdlp_command(['--version']) == [sys.executable, '--_yt-dlp', '--version']
