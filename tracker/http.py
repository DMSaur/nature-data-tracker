"""带退避重试的 HTTP 封装：先直连，失败或被限流时切换本地代理；失败的结果不缓存。"""

from __future__ import annotations

import gzip
import json
import os
import random
import re
import time
from pathlib import Path

import requests

import config

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "cache" / "xml"
PROXY = os.environ.get("NDT_PROXY", "http://127.0.0.1:7897")

UA = {"User-Agent": config.USER_AGENT}


class NotFound(Exception):
    pass


class Exhausted(Exception):
    pass


def _load_env():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env()

_direct = requests.Session()
_direct.trust_env = False
_proxied = requests.Session()

RETRY_AFTER = re.compile(r"(?i)(?:retry[- ]after|wait)[:\s]+(\d+)")


def openalex_key() -> str:
    return os.environ.get("OPENALEX_API_KEY", "").strip()


def get(url, params=None, *, tries=8, timeout=120, backoff=4.0, raw=False, headers=None):
    """GET 并返回 JSON（或 raw=True 时的字节）。404 抛 NotFound；重试耗尽抛 Exhausted。"""
    hdrs = dict(UA)
    hdrs.update(headers or {})
    route = "direct"
    last = "unknown"
    for attempt in range(tries):
        sess = _direct if route == "direct" else _proxied
        proxies = None if route == "direct" else {"http": PROXY, "https": PROXY}
        try:
            r = sess.get(url, params=params, headers=hdrs, timeout=timeout, proxies=proxies)
            if r.status_code == 200:
                if raw:
                    return r.content
                return r.json()
            if r.status_code == 404:
                raise NotFound(url)
            last = f"HTTP {r.status_code}"
            if r.status_code in (400, 401, 422):
                raise Exhausted(f"{last} for {url} :: {r.text[:200]}")
            m = RETRY_AFTER.search(r.headers.get("retry-after", "") or "")
            if m:
                time.sleep(min(int(m.group(1)), 90))
        except (requests.RequestException, json.JSONDecodeError, ValueError) as e:
            if isinstance(e, (NotFound, Exhausted)):
                raise
            last = repr(e)[:200]
        wait = min(backoff * (attempt + 1), 60) + random.uniform(0, 1)
        time.sleep(wait)
        route = "proxy" if route == "direct" else "direct"
    raise Exhausted(f"{last} for {url}")


# ---- 全文缓存（gzip） ----

def cache_path(pmcid: str) -> Path:
    return CACHE_DIR / f"{pmcid}.xml.gz"


def cache_get(pmcid: str) -> bytes | None:
    p = cache_path(pmcid)
    if p.exists():
        try:
            return gzip.decompress(p.read_bytes())
        except OSError:
            return None
    return None


def cache_put(pmcid: str, data: bytes):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path(pmcid).write_bytes(gzip.compress(data, compresslevel=6))
