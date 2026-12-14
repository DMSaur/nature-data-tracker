"""OpenAlex（尽力而为）：开放获取状态、PDF 链接、关键词与学科字段；并核验候选 DOI 是否为数据集。

免费额度按 IP 共享，所以每轮有请求预算，超出的留到下一轮。
"""

from __future__ import annotations

import re
import time
from datetime import date

import config
from . import http, store

BASE = "https://api.openalex.org"
SELECT = ("id,doi,publication_date,type,open_access,best_oa_location,keywords,topics,authorships,"
          "is_retracted,primary_location")


class Budget:
    def __init__(self, n: int):
        self.left = n
        self.used = 0

    def take(self) -> bool:
        if self.left <= 0:
            return False
        self.left -= 1
        self.used += 1
        return True


def _params(p: dict) -> dict:
    p = dict(p)
    p["mailto"] = config.MAILTO
    key = http.openalex_key()
    if key:
        p["api_key"] = key
    return p


def get(path: str, params: dict):
    return http.get(f"{BASE}{path}", _params(params))


def to_update(w: dict) -> dict | None:
    doi = (w.get("doi") or "").replace("https://doi.org/", "").lower().strip()
    if not doi or not config.journal_for_doi(doi):
        return None
    oa = w.get("open_access") or {}
    best = w.get("best_oa_location") or {}
    upd = {
        "doi": doi,
        "journal": config.journal_for_doi(doi),
        "pub_date": w.get("publication_date"),
        "is_oa": 1 if oa.get("is_oa") else 0,
        "oa_status": oa.get("oa_status"),
        "oa_pdf": best.get("pdf_url") or best.get("landing_page_url") or None,
        "keywords": [k.get("display_name") for k in (w.get("keywords") or []) if k.get("display_name")][:8],
        "topics": [
            {"name": t.get("display_name"),
             "field": (t.get("field") or {}).get("display_name"),
             "subfield": (t.get("subfield") or {}).get("display_name")}
            for t in (w.get("topics") or []) if t.get("display_name")
        ][:3],
        "oa_done": 1,
    }
    if w.get("is_retracted"):
        upd["is_retracted"] = 1
    return upd


def months_between(start: date, end: date) -> list[tuple[int, int]]:
    out = []
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def run(conn, run_id: int, start: date, end: date, budget: Budget, log=print) -> dict:
    stats = {"works": 0, "updated": 0, "requests": 0}
    today = date.today()
    for y, m in months_between(start, end):
        wk = f"openalex:{y:04d}-{m:02d}"
        age = 20 if (y, m) == (today.year, today.month) else None
        if store.window_done(conn, wk, age):
            continue
        n = 0
        month_end = date.fromordinal(date(y + (m == 12), (m % 12) + 1, 1).toordinal() - 1)
        until = min(month_end, end)
        page = 1
        while True:
            if not budget.take():
                stats["requests"] = budget.used
                log(f"  OpenAlex 预算用完，已处理到 {y}-{m:02d}")
                conn.commit()
                return stats
            try:
                # 游标分页第二页起需要 API key，普通页码分页不需要
                data = get("/works", {
                    "filter": ("primary_location.source.issn:2052-4463|0028-0836,"
                               f"from_publication_date:{date(y, m, 1).isoformat()},"
                               f"to_publication_date:{until.isoformat()}"),
                    "select": SELECT, "per-page": 200, "page": page,
                })
            except http.Exhausted as e:
                log(f"  OpenAlex {wk} 失败：{str(e)[:120]}")
                stats["requests"] = budget.used
                conn.commit()
                return stats
            results = data.get("results", [])
            for w in results:
                n += 1
                upd = to_update(w)
                # 只补充已有文章；OpenAlex 的清单里混着更正启事等非研究内容，不能据它新建记录
                if upd is not None and conn.execute("SELECT 1 FROM items WHERE doi = ?", (upd["doi"],)).fetchone():
                    store.upsert(conn, run_id, upd, overwrite=("is_oa", "oa_status", "oa_pdf", "keywords", "topics"))
            if not results or len(results) < 200 or page >= 50:
                break
            page += 1
            time.sleep(config.OPENALEX_DELAY)
        store.mark_window(conn, wk)
        conn.commit()
        stats["works"] += n
        log(f"  OpenAlex {y}-{m:02d}: {n} 篇")
    stats["requests"] = budget.used
    conn.commit()
    return stats


def verify_candidates(conn, budget: Budget, log=print) -> dict:
    """候选 DOI 每 50 个一批，查询 OpenAlex 中类型为 dataset 的那些。"""
    stats = {"checked": 0, "found": 0, "skipped": 0}
    # 含分隔符或非 ASCII 字符的 DOI 无法安全地写进过滤条件，直接跳过（checked = 2）
    bad = [r["doi"] for r in conn.execute("SELECT doi FROM candidates WHERE checked = 0").fetchall()
           if re.search(r"[|,:<>\"'\s]", r["doi"]) or not r["doi"].isascii()]
    if bad:
        conn.executemany("UPDATE candidates SET checked = 2 WHERE doi = ?", [(d,) for d in bad])
        conn.commit()
        stats["skipped"] = len(bad)
    while budget.left > 0:
        rows = conn.execute("SELECT doi FROM candidates WHERE checked = 0 LIMIT 50").fetchall()
        if not rows:
            break
        batch = [r["doi"] for r in rows]
        budget.take()
        try:
            data = get("/works", {
                "filter": "doi:" + "|".join(batch) + ",type:dataset",
                "select": "doi,display_name,publication_year,primary_location",
                "per-page": 50,
            })
        except http.Exhausted as e:
            log(f"  OpenAlex 核验失败：{str(e)[:120]}")
            break
        found = {}
        for w in data.get("results", []):
            d = (w.get("doi") or "").replace("https://doi.org/", "").lower()
            if d:
                found[d] = w
        for d in batch:
            if d in found:
                w = found[d]
                src = ((w.get("primary_location") or {}).get("source") or {}).get("display_name")
                repo = config.repo_for_doi(d) or _repo_name(src) or "其他数据仓库"
                conn.execute("UPDATE candidates SET checked = 1, is_dataset = 1, title = ?, repo = ? WHERE doi = ?",
                             ((w.get("display_name") or "")[:300], repo, d))
                for link in conn.execute("SELECT article_doi FROM cand_link WHERE cand_doi = ?", (d,)).fetchall():
                    store.add_dataset(conn, link["article_doi"], {
                        "ident": d, "kind": "doi", "repo": repo, "label": (w.get("display_name") or "")[:300],
                        "url": f"https://doi.org/{d}", "source": "openalex", "section": "references",
                        "conf": "high"})
                stats["found"] += 1
            else:
                conn.execute("UPDATE candidates SET checked = 1, is_dataset = 0 WHERE doi = ?", (d,))
            stats["checked"] += 1
        conn.commit()
        time.sleep(config.OPENALEX_DELAY)
    log(f"  OpenAlex 核验：检查 {stats['checked']} 个 DOI，确认数据集 {stats['found']}")
    return stats


def _repo_name(src: str | None) -> str | None:
    if not src:
        return None
    s = src.lower()
    for frag, name in config.REPO_HOST:
        if frag.split(".")[0] in s:
            return name
    return None
