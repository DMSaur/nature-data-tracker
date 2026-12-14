"""Crossref：两刊文章的主清单（标题、日期、作者、参考文献、关联数据集标识）。"""

from __future__ import annotations

import html
import re
import time
from datetime import date

import config
from . import http, store

BASE = "https://api.crossref.org"
ROWS = 200
SELECT = ("DOI,title,subtitle,published,published-online,published-print,author,reference,"
          "relation,funder,license,type,update-to")
TAG = re.compile(r"<[^>]+>")


def month_windows(start: date, end: date) -> list[tuple[str, str, str]]:
    """把 [start, end] 切成按月的窗口，返回 (键, 起, 止)。"""
    out = []
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        last = date(y + (m == 12), (m % 12) + 1, 1).toordinal() - 1
        # 首尾都按整月取：窗口键才能与历史阶段一致，避免半月窗口被标成"整月已完成"而漏掉月初的文章
        frm = date(y, m, 1)
        until = date.fromordinal(min(last, end.toordinal()))
        out.append((f"{y:04d}-{m:02d}", frm.isoformat(), until.isoformat()))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _parts_to_date(obj) -> str:
    if not obj or not obj.get("date-parts"):
        return ""
    p = obj["date-parts"][0]
    if not p or not p[0]:
        return ""
    y = p[0]
    m = p[1] if len(p) > 1 and p[1] else 1
    d = p[2] if len(p) > 2 and p[2] else 1
    return f"{y:04d}-{m:02d}-{d:02d}"


def _clean(s: str) -> str:
    return " ".join(TAG.sub(" ", html.unescape(s or "")).split())


def to_record(item: dict) -> dict | None:
    doi = (item.get("DOI") or "").lower().strip()
    journal = config.journal_for_doi(doi)
    if not journal:
        return None
    title = _clean((item.get("title") or [""])[0])
    subtitle = _clean((item.get("subtitle") or [""])[0]) if item.get("subtitle") else ""
    if subtitle and subtitle.lower() not in title.lower():
        title = f"{title}: {subtitle}" if title else subtitle
    if config.CORRECTION_TITLE.match(title) or item.get("update-to"):
        return None
    if not title:
        return None

    authors = []
    for a in item.get("author") or []:
        fam = _clean(a.get("family") or "")
        giv = _clean(a.get("given") or "")
        initials = "".join(f"{p[0]}." for p in re.split(r"[\s\-]+", giv) if p)
        authors.append(f"{fam} {initials}".strip() or a.get("name", ""))
    refs = []
    for r in item.get("reference") or []:
        refs.append({
            "doi": (r.get("DOI") or "").lower() or None,
            "un": (r.get("unstructured") or "")[:300] or None,
            "jt": bool(r.get("journal-title") or r.get("volume") or r.get("first-page")),
        })
    rel = []
    for _k, vals in (item.get("relation") or {}).items():
        for v in vals or []:
            if isinstance(v, dict) and v.get("id"):
                rel.append(str(v["id"]))
    funders = sorted({_clean(f.get("name")) for f in item.get("funder") or [] if f.get("name")})
    lic = ""
    for l in item.get("license") or []:
        if l.get("URL"):
            lic = l["URL"]
            break
    return {
        "doi": doi,
        "journal": journal,
        "title": title,
        "pub_date": _parts_to_date(item.get("published")) or _parts_to_date(item.get("published-online"))
                   or _parts_to_date(item.get("published-print")),
        "authors": authors[:8],
        "n_authors": len(item.get("author") or []),
        "refs": refs,
        "relation": rel,
        "funder": funders[:12],
        "license": lic,
    }


def fetch_window(issn: str, frm: str, until: str, log=print) -> list[dict]:
    out = []
    offset = 0
    while True:
        data = http.get(f"{BASE}/journals/{issn}/works", {
            "filter": f"from-pub-date:{frm},until-pub-date:{until}",
            "rows": ROWS, "offset": offset, "sort": "published", "order": "desc",
            "select": SELECT, "mailto": config.MAILTO,
        })
        msg = data["message"]
        items = msg.get("items", [])
        out.extend(items)
        total = msg.get("total-results", 0)
        offset += ROWS
        if not items or offset >= total:
            break
        time.sleep(config.CROSSREF_DELAY)
    return out


def run(conn, run_id: int, start: date, end: date, log=print, max_age_days=None) -> dict:
    stats = {"fetched": 0, "kept": 0, "new": 0, "windows": 0, "failed": 0}
    windows = month_windows(start, end)
    for key, j in config.JOURNALS.items():
        for wkey, frm, until in windows:
            wk = f"crossref:{key}:{wkey}"
            if store.window_done(conn, wk, max_age_days):
                continue
            try:
                items = fetch_window(j["issn"], frm, until, log)
            except http.Exhausted as e:
                log(f"  Crossref {wk} 失败：{e}")
                stats["failed"] += 1
                continue
            kept = new = 0
            for it in items:
                stats["fetched"] += 1
                rec = to_record(it)
                if rec is None:
                    continue
                kept += 1
                if store.upsert(conn, run_id, rec, overwrite=("pub_date", "title")):
                    new += 1
            store.mark_window(conn, wk)
            store.commit(conn)
            stats["windows"] += 1
            stats["kept"] += kept
            stats["new"] += new
            log(f"  Crossref {j['short']} {wkey}: 取 {len(items)} 条，收录 {kept}，新增 {new}")
    store.commit(conn)
    return stats
