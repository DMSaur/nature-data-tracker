"""可选模块（默认关闭）：读取 nature.com 文章页，补齐数据可用性声明里的数据集链接。

为什么默认关闭：nature.com 的 robots.txt 不欢迎自动访问，搜索页也已出现人机验证。公开接口
（Crossref、Europe PMC、OpenAlex）已能覆盖大部分需求，这个模块只在下列约束下使用，并且需要你
自行决定是否开启：

- 如实表明身份（不伪装成浏览器）；
- 每篇文章只读一次，结果存库后不再访问；
- 低频访问；
- 一旦返回的不是正常页面（人机验证、403 等）立即停止，不做任何绕过。

开启方式：在项目目录的 .env 里写一行 ENABLE_NATURE_PAGES=1，或手动运行
`python3 fetch.py naturepages --limit 50`。
"""

from __future__ import annotations

import html
import re
import time
from urllib.parse import urlparse

import config
from . import http, store
from .extract import DATA_CUE, normalize

PAGE_URL = "https://www.nature.com/articles/{nid}"
DELAY = 4.0  # 秒
STATEMENT_TITLE = re.compile(r"^\s*data availability", re.I)
TAG = re.compile(r"<[^>]+>")
stopped = False


def enabled() -> bool:
    import os
    return os.environ.get("ENABLE_NATURE_PAGES", "").strip() == "1"


def nature_id(doi: str) -> str | None:
    d = (doi or "").lower()
    if d.startswith("10.1038/"):
        return d[len("10.1038/"):]
    return None


def fetch_page(nid: str) -> str | None:
    """返回文章页 HTML；不是正常页面时返回 None 并把模块置为停止。"""
    global stopped
    if stopped:
        return None
    try:
        data = http.get(PAGE_URL.format(nid=nid), raw=True, timeout=60, tries=2,
                        headers={"Accept": "text/html"})
    except (http.Exhausted, http.NotFound) as e:
        log_stop(f"nature.com 拒绝或超时（{str(e)[:80]}），本模块停止")
        return None
    text = data.decode("utf-8", "replace")
    if len(text) < 5000 or "Client Challenge" in text or "captcha" in text.lower():
        log_stop("nature.com 返回的不是正常文章页（疑似人机验证），本模块停止")
        return None
    return text


def log_stop(msg: str):
    global stopped
    stopped = True
    print(f"  [naturepages] {msg}")


def parse(text: str, article_doi: str) -> dict:
    """抽出数据可用性声明正文与其中链接。"""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(text, "lxml")
    sec = soup.find("section", attrs={"data-section-type": "Data"})
    content = sec.find(id="data-availability-content") if sec else None
    if content is None:
        return {"statement": "", "datasets": []}
    paragraph_text = " ".join(TAG.sub(" ", html.unescape(str(content))).split())
    datasets = {}
    for a in content.find_all("a", href=True):
        href = a["href"].strip()
        ident, kind, url, repo = normalize("url", href)
        if not ident:
            continue
        if kind == "doi":
            if ident == article_doi or config.doi_is_publisher(ident) or repo is None:
                continue
            datasets[ident] = {"ident": ident, "kind": kind, "repo": repo, "label": None, "url": url,
                               "source": "naturepage", "section": "statement", "conf": "high"}
        else:
            if repo is None:
                host = (urlparse(ident).hostname or "").lower()
                label = " ".join(a.get_text().split())
                if not (DATA_CUE.search(label) or DATA_CUE.search(paragraph_text)):
                    continue
                repo = host[4:] if host.startswith("www.") else host
            datasets[ident] = {"ident": ident, "kind": kind, "repo": repo, "label": None, "url": url,
                               "source": "naturepage", "section": "statement",
                               "conf": "high" if config.repo_for_url(url) else "med"}
    return {"statement": paragraph_text[:1500], "datasets": list(datasets.values())}


def run(conn, run_id: int, limit: int, log=print) -> dict:
    global stopped
    stopped = False
    rows = conn.execute(
        "SELECT doi, enrich_state FROM items WHERE journal = 'nature' AND page_done = 0"
        " AND (enrich_state = 'noaccess' OR (has_fulltext = 0 AND pmcid IS NULL))"
        " ORDER BY pub_date DESC LIMIT ?", (limit,)).fetchall()
    stats = {"tried": 0, "got": 0, "datasets": 0}
    log(f"  nature.com 文章页：待读 {len(rows)} 篇")
    for r in rows:
        if stopped:
            break
        nid = nature_id(r["doi"])
        if not nid:
            conn.execute("UPDATE items SET page_done = 1 WHERE doi = ?", (r["doi"],))
            continue
        text = fetch_page(nid)
        stats["tried"] += 1
        time.sleep(DELAY)
        if text is None:
            break
        res = parse(text, r["doi"])
        fields = {"page_done": 1, "enriched_at": store.now()}
        if res["statement"]:
            fields["data_statement"] = res["statement"]
        if r["enrich_state"] == "noaccess":
            fields["has_fulltext"] = 1
            fields["enrich_state"] = "done"
        store.set_state(conn, r["doi"], **fields)
        for ds in res["datasets"]:
            store.add_dataset(conn, r["doi"], ds)
            stats["datasets"] += 1
        stats["got"] += 1
        conn.commit()
    conn.commit()
    log(f"  nature.com 文章页：读取 {stats['got']} 篇，补到数据集 {stats['datasets']} 个" + ("（已停止）" if stopped else ""))
    return stats
