"""Polite, cache-first HTTP fetcher. Checks robots.txt, rate-limits per domain,
and stores every response on disk so a page is never fetched twice."""
from __future__ import annotations

import hashlib
import logging
import random
import time
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests

log = logging.getLogger(__name__)


class PoliteFetcher:
    def __init__(self, user_agent: str, delay_seconds: float = 3.0,
                 timeout: float = 20, cache_dir: str | Path = "data/raw"):
        self.user_agent = user_agent
        self.delay = delay_seconds
        self.timeout = timeout
        self.cache_dir = Path(cache_dir)
        self._robots: dict[str, RobotFileParser] = {}
        self._last_request: dict[str, float] = {}

    # ------------------------------------------------------------ robots
    def _robots_for(self, url: str) -> RobotFileParser:
        p = urlparse(url)
        base = f"{p.scheme}://{p.netloc}"
        if base in self._robots:
            return self._robots[base]
        rp = RobotFileParser()
        try:
            r = requests.get(f"{base}/robots.txt", timeout=self.timeout,
                             headers={"User-Agent": self.user_agent})
            if r.status_code == 200:
                rp.parse(r.text.splitlines())
            elif 400 <= r.status_code < 500:
                rp.parse([])  # no robots.txt: nothing disallowed
            else:
                rp.parse(["User-agent: *", "Disallow: /"])  # server error: be conservative
        except requests.RequestException:
            rp.parse(["User-agent: *", "Disallow: /"])  # cannot verify: be conservative
        self._robots[base] = rp
        return rp

    def allowed(self, url: str) -> bool:
        return self._robots_for(url).can_fetch(self.user_agent, url)

    # ------------------------------------------------------------- cache
    def cache_path(self, source: str, url: str) -> Path:
        digest = hashlib.sha1(url.encode("utf-8")).hexdigest()
        return self.cache_dir / source / f"{digest}.html"

    # --------------------------------------------------------------- get
    def get(self, source: str, url: str) -> str | None:
        """Return page text, or None if robots.txt disallows or the request fails."""
        path = self.cache_path(source, url)
        if path.exists():
            return path.read_text(encoding="utf-8")
        if not self.allowed(url):
            log.warning("robots.txt disallows %s", url)
            return None

        domain = urlparse(url).netloc
        wait = self.delay - (time.time() - self._last_request.get(domain, 0))
        if wait > 0:
            time.sleep(wait + random.uniform(0, 1))
        try:
            r = requests.get(url, timeout=self.timeout,
                             headers={"User-Agent": self.user_agent})
        except requests.RequestException as e:
            log.warning("request failed for %s: %s", url, e)
            return None
        finally:
            self._last_request[domain] = time.time()

        if r.status_code != 200:
            log.warning("HTTP %s for %s", r.status_code, url)
            return None
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(r.text, encoding="utf-8")
        return r.text
