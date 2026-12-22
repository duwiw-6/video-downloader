import sys
from app.downloader import _ytdlp_command, _format_selector


def test_source_ytdlp_invocation(monkeypatch):
    monkeypatch.delattr(sys, 'frozen', raising=False)
    assert _ytdlp_command(['--version']) == [sys.executable, '-m', 'yt_dlp', '--version']


def test_frozen_ytdlp_invocation(monkeypatch):
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    assert _ytdlp_command(['--version']) == [sys.executable, '--_yt-dlp', '--version']


def test_selected_id_is_exact_not_an_extension():
    assert _format_selector('webm', False, 'best') == 'all[format_id="webm"]'
    assert _format_selector('137', False, 'best') == 'all[format_id="137"]'
    assert _format_selector(None, False, 'best') == 'best'
    assert _format_selector('webm', True, 'best') == 'bestaudio/best'


def test_direct_video_format_with_unknown_codecs():
    from yt_dlp import YoutubeDL

    fmt = {'format_id': 'webm', 'ext': 'webm', 'vcodec': 'none', 'acodec': 'none'}
    context = {'formats': [fmt], 'has_merged_format': False, 'incomplete_formats': True}
    with YoutubeDL({'quiet': True}) as ydl:
        assert list(ydl.build_format_selector('webm')(context)) == []
        assert list(ydl.build_format_selector(_format_selector('webm', False, 'best'))(context)) == [fmt]
