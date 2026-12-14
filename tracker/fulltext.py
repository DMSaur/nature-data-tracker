"""全文获取：用 NCBI 批量接口一次取多篇开放全文；接口未返回的记为暂无开放全文，日后再试。"""

from __future__ import annotations

import time

from lxml import etree

import config
from . import extract, http, store

EFETCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
PARSER = etree.XMLParser(recover=True, resolve_entities=False, load_dtd=False, no_network=True,
                         huge_tree=True)


def pending(conn, limit: int):
    return conn.execute(
        "SELECT doi, pmcid, enrich_state, enrich_tries FROM items"
        " WHERE pmcid IS NOT NULL AND has_fulltext = 0 AND ("
        "   enrich_state = 'new' OR enrich_state IS NULL"
        "   OR (enrich_state IN ('noaccess', 'failed') AND enrich_tries < 3"
        "       AND enriched_at < datetime('now', '-30 days')))"
        " ORDER BY pub_date DESC LIMIT ?", (limit,),
    ).fetchall()


def split_articles(data: bytes) -> dict[str, bytes]:
    root = etree.fromstring(data, PARSER)
    out = {}
    for art in root.iter("article"):
        pmc = None
        for aid in art.iter("article-id"):
            if (aid.get("pub-id-type") or "") in ("pmcid", "pmc") and aid.text:
                pmc = "PMC" + aid.text.strip().upper().replace("PMC", "")
        if pmc:
            out[pmc] = etree.tostring(art, encoding="utf-8")
    return out


def fetch_batch(pmcids: list[str]) -> dict[str, bytes]:
    data = http.get(EFETCH, {"db": "pmc", "id": ",".join(pmcids), "retmode": "xml",
                             "tool": "nature_data_tracker", "email": config.MAILTO},
                    raw=True, timeout=240)
    return split_articles(data)


def process(conn, doi: str, xml: bytes) -> dict:
    res = extract.extract(xml, doi)
    store.set_state(conn, doi, data_statement=res["statement"] or None, has_fulltext=1,
                    enrich_state="done", enriched_at=store.now(),
                    enrich_tries=conn.execute("SELECT enrich_tries FROM items WHERE doi = ?", (doi,)).fetchone()[0] + 1)
    for ds in res["datasets"]:
        store.add_dataset(conn, doi, ds)
    for c in res["candidates"]:
        store.add_candidate(conn, c, doi, "fulltext")
    return {"datasets": len(res["datasets"]), "candidates": len(res["candidates"])}


def mark_noaccess(conn, row):
    store.set_state(conn, row["doi"], enrich_state="noaccess", enriched_at=store.now(),
                    enrich_tries=row["enrich_tries"] + 1)


def reextract(conn, log=print) -> dict:
    """调整抽取规则后，用本地缓存的全文重新抽取一遍（不重新下载）。"""
    rows = conn.execute("SELECT doi, pmcid FROM items WHERE has_fulltext = 1").fetchall()
    n = ds = 0
    for r in rows:
        xml = http.cache_get(r["pmcid"]) if r["pmcid"] else None
        if not xml:
            continue
        conn.execute("DELETE FROM datasets WHERE article_doi = ? AND source = 'fulltext'", (r["doi"],))
        s = process(conn, r["doi"], xml)
        n += 1
        ds += s["datasets"]
        if n % 500 == 0:
            conn.commit()
    conn.commit()
    log(f"  重新抽取 {n} 篇，数据集 {ds}")
    return {"articles": n, "datasets": ds}


def run(conn, run_id: int, limit: int, log=print) -> dict:
    stats = {"processed": 0, "noaccess": 0, "datasets": 0, "candidates": 0, "cached": 0}
    rows = pending(conn, limit)
    if not rows:
        log("  全文：没有待处理的文章")
        return stats
    todo = []
    for r in rows:
        cached = http.cache_get(r["pmcid"])
        if cached:
            stats["cached"] += 1
            s = process(conn, r["doi"], cached)
            stats["processed"] += 1
            stats["datasets"] += s["datasets"]
            stats["candidates"] += s["candidates"]
        else:
            todo.append(r)
    conn.commit()
    log(f"  全文：待处理 {len(rows)} 篇，其中缓存命中 {stats['cached']}，需下载 {len(todo)}")
    # NCBI 批量接口只返回有开放全文的文章；没有返回的记为"暂无开放全文"，30 天后再试，最多三次。
    for i in range(0, len(todo), config.NCBI_BATCH):
        batch = todo[i:i + config.NCBI_BATCH]
        try:
            arts = fetch_batch([r["pmcid"] for r in batch])
        except (http.Exhausted, etree.XMLSyntaxError) as e:
            arts = {}
            log(f"  NCBI 批量失败（{len(batch)} 篇），本轮跳过：{str(e)[:120]}")
        time.sleep(config.NCBI_DELAY)
        for r in batch:
            xml = arts.get(r["pmcid"])
            if xml is None or len(xml) < 2000:
                mark_noaccess(conn, r)
                stats["noaccess"] += 1
                continue
            http.cache_put(r["pmcid"], xml)
            s = process(conn, r["doi"], xml)
            stats["processed"] += 1
            stats["datasets"] += s["datasets"]
            stats["candidates"] += s["candidates"]
        conn.commit()
        done = min(i + config.NCBI_BATCH, len(todo))
        log(f"  全文进度 {done}/{len(todo)}：已读 {stats['processed']}，暂无开放全文 {stats['noaccess']}，"
            f"数据集 {stats['datasets']}，待核验 DOI {stats['candidates']}")
    conn.commit()
    return stats
