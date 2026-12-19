from app.adapters import AdapterRegistry


def test_registry_matches_known_platforms():
    registry = AdapterRegistry()
    assert registry.get("https://www.youtube.com/watch?v=abc").name == "youtube"
    assert registry.get("https://www.bilibili.com/video/BV1").name == "bilibili"
    assert registry.get("https://vimeo.com/123").name == "vimeo"
    assert registry.get("https://example.com/video").name == "generic"
