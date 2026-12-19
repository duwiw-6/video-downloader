import pytest

from app.security import UrlValidationError, redact, safe_filename, validate_url


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com/video.mp4",
        "javascript:alert(1)",
        "file:///etc/passwd",
        "http://127.0.0.1/secret",
        "http://localhost/admin",
        "http://169.254.169.254/latest/meta-data",
    ],
)
def test_rejects_unsafe_urls(url):
    with pytest.raises(UrlValidationError):
        validate_url(url)


def test_accepts_https_url(monkeypatch):
    monkeypatch.setattr("app.security.socket.getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("93.184.216.34", 443))])
    assert validate_url("https://example.com/watch?v=1") == "https://example.com/watch?v=1"


def test_safe_filename_removes_windows_reserved_characters():
    assert safe_filename('a<b>:c"/d\\e|f?g*h') == "a_b__c__d_e_f_g_h"


def test_redact_hides_secrets():
    assert redact("https://x.test/?token=abc&key=def") == "https://x.test/?token=***&key=***"
