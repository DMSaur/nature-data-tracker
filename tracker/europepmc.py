"""Europe PMC：补充摘要、医学主题词、PMC 编号和文章类型。"""

from __future__ import annotations

import html
import re
import time
from datetime import date

import config
from . import http, store

BASE = "https://www.ebi.ac.uk/europepmc/webservices/rest"
PAGE = 1000
TAG = re.compile(r"<[^>]+>")


def _clean(s: str) -> str:
    return " ".join(TAG.sub(" ", html.unescape(s or "")).split())


def to_update(rec: dict) -> dict | None:
    doi = (rec.get("doi") or "").lower().strip()
    journal = config.journal_for_doi(doi)
    if not journal:
        return None
    title = _clean(rec.get("title"))
    if config.CORRECTION_TITLE.match(title):
        return None
    types = ((rec.get("pubTypeList") or {}).get("pubType")) or []
    mesh = [m.get("descriptorName") for m in ((rec.get("meshHeadingList") or {}).get("meshHeading") or [])
            if m.get("descriptorName")]
    upd = {
        "doi": doi,
        "journal": journal,
        "pmcid": rec.get("pmcid") or None,
        "abstract": _clean(rec.get("abstractText"))[:4000] or None,
        "pub_types": types,
        "mesh": mesh[:40],
        "is_retracted": 1 if any(t in ("Retracted Publication", "Retraction of Publication") for t in types) else None,
    }
    if not rec.get("title"):
        return None
    upd["title"] = title
    upd["pub_date"] = rec.get("firstPublicationDate") or None
    if "Review" in types:
        upd["art_type"] = "Review"
    elif "Letter" in types:
        upd["art_type"] = "Letter"
    return upd


def fetch_year(journal_title: str, frm: str, until: str, log=print):
    q = f'JOURNAL:"{journal_title}" AND FIRST_PDATE:[{frm} TO {until}]'
    page = 1
    while True:
        data = http.get(f"{BASE}/search", {
            "query": q, "format": "json", "resultType": "core", "pageSize": PAGE, "page": page,
        })
        results = (data.get("resultList") or {}).get("result") or []
        yield from results
        total = data.get("hitCount", 0)
        if not results or page * PAGE >= total:
            break
        page += 1
        time.sleep(config.EPMC_DELAY)


def run(conn, run_id: int, years: list[int], log=print, max_age_days=None) -> dict:
    """按年份扫描；当年窗口总是重扫（max_age_days 控制多久重扫一次）。"""
    stats = {"fetched": 0, "updated": 0, "new": 0, "failed": 0}
    today = date.today()
    for key, j in config.JOURNALS.items():
        for y in years:
            wk = f"epmc:{key}:{y}"
            age = max_age_days if y == today.year else None
            if y != today.year and store.window_done(conn, wk):
                continue
            if y == today.year and store.window_done(conn, wk, age):
                continue
            frm = f"{y}-01-01"
            until = f"{y}-12-31" if y < today.year else today.isoformat()
            n = u = new = 0
            try:
                for rec in fetch_year(j["epmc_journal"], frm, until, log):
                    n += 1
                    upd = to_update(rec)
                    if upd is None:
                        continue
                    u += 1
                    if store.upsert(conn, run_id, upd):
                        new += 1
            except http.Exhausted as e:
                log(f"  Europe PMC {wk} 失败：{e}")
                stats["failed"] += 1
                continue
            store.mark_window(conn, wk)
            store.commit(conn)
            stats["fetched"] += n
            stats["updated"] += u
            stats["new"] += new
            log(f"  Europe PMC {j['short']} {y}: 取 {n} 条，更新 {u}，新增 {new}")
    store.commit(conn)
    return stats
