from urllib.robotparser import RobotFileParser
from kh.fetcher import PoliteFetcher


def test_cache_path_is_deterministic(tmp_path):
    f = PoliteFetcher("ua", cache_dir=tmp_path)
    a = f.cache_path("site", "https://example.com/a")
    assert a == f.cache_path("site", "https://example.com/a")
    assert a != f.cache_path("site", "https://example.com/b")
    assert a.parent.name == "site"


def test_robots_disallow(tmp_path):
    f = PoliteFetcher("ua", cache_dir=tmp_path)
    rp = RobotFileParser()
    rp.parse(["User-agent: *", "Disallow: /private/"])
    f._robots["https://example.com"] = rp
    assert f.allowed("https://example.com/listings/1")
    assert not f.allowed("https://example.com/private/x")


def test_cache_hit_skips_network(tmp_path):
    f = PoliteFetcher("ua", cache_dir=tmp_path)
    p = f.cache_path("site", "https://example.com/a")
    p.parent.mkdir(parents=True)
    p.write_text("cached page", encoding="utf-8")
    assert f.get("site", "https://example.com/a") == "cached page"
