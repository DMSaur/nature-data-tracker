"""参考文献里的数据集：Crossref 的 reference 与 relation 字段 → 已知仓库即入库，未知 DOI 交 OpenAlex 核验。"""

from __future__ import annotations

import json
import re

import config
from .extract import DOI_RX, URL_RX, normalize


def process_item(conn, row) -> tuple[int, int]:
    doi = row["doi"]
    n_ds = n_cand = 0
    idents = []
    for r in json.loads(row["refs"] or "[]"):
        if r.get("doi"):
            idents.append(("doi", r["doi"], bool(r.get("jt"))))
        if r.get("un"):
            for m in DOI_RX.findall(r["un"]):
                idents.append(("doi", m, False))
            for m in URL_RX.findall(r["un"]):
                idents.append(("url", m, False))
    for rel in json.loads(row["relation"] or "[]"):
        if rel:
            idents.append(("url" if rel.lower().startswith("http") else "doi", rel, False))
    seen = set()
    for kind, raw, jt in idents:
        ident, kind, url, repo = normalize(kind, raw)
        if not ident or ident in seen:
            continue
        seen.add(ident)
        if kind == "doi":
            if ident == doi or config.doi_is_publisher(ident):
                continue
            if repo:
                if store_add(conn, doi, ident, kind, repo, url, "crossref"):
                    n_ds += 1
            elif not jt:
                store_cand(conn, ident, doi)
                n_cand += 1
        else:
            from urllib.parse import urlparse
            host = (urlparse(ident).hostname or "").lower()
            if config.host_is_blocked(host):
                continue
            if repo and store_add(conn, doi, ident, kind, repo, url, "crossref"):
                n_ds += 1
    conn.execute("UPDATE items SET refs_done = 1 WHERE doi = ?", (doi,))
    return n_ds, n_cand


def store_add(conn, article_doi, ident, kind, repo, url, source) -> bool:
    from . import store
    return store.add_dataset(conn, article_doi, {
        "ident": ident, "kind": kind, "repo": repo, "label": None, "url": url,
        "source": source, "section": "references", "conf": "high"})


def store_cand(conn, cand_doi, article_doi):
    from . import store
    store.add_candidate(conn, cand_doi, article_doi, "references")


def run(conn, limit: int, log=print) -> dict:
    rows = conn.execute(
        "SELECT doi, refs, relation FROM items WHERE refs_done = 0 AND refs IS NOT NULL"
        " ORDER BY pub_date DESC LIMIT ?", (limit,)).fetchall()
    n_ds = n_cand = 0
    for row in rows:
        a, b = process_item(conn, row)
        n_ds += a
        n_cand += b
    conn.commit()
    log(f"  参考文献：处理 {len(rows)} 篇，直接识别数据集 {n_ds}，待核验 DOI {n_cand}")
    return {"items": len(rows), "datasets": n_ds, "candidates": n_cand}
