"""SQLite 状态库：按 DOI 去重，记录首次发现时间、全文获取进度和数据集链接。"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "tracker.sqlite"

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    doi TEXT PRIMARY KEY,
    journal TEXT NOT NULL,
    title TEXT,
    pub_date TEXT,
    art_type TEXT,
    authors TEXT,
    n_authors INTEGER,
    abstract TEXT,
    keywords TEXT,
    topics TEXT,
    mesh TEXT,
    is_oa INTEGER,
    oa_status TEXT,
    oa_pdf TEXT,
    license TEXT,
    pmcid TEXT,
    pub_types TEXT,
    funder TEXT,
    refs TEXT,
    relation TEXT,
    data_statement TEXT,
    enrich_state TEXT DEFAULT 'new',
    enrich_tries INTEGER DEFAULT 0,
    enriched_at TEXT,
    refs_done INTEGER DEFAULT 0,
    has_fulltext INTEGER DEFAULT 0,
    is_retracted INTEGER DEFAULT 0,
    oa_done INTEGER DEFAULT 0,
    first_seen TEXT,
    last_seen TEXT,
    first_run INTEGER,
    last_run INTEGER,
    disc TEXT,
    dtype TEXT,
    cls_v TEXT,
    page_done INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_items_date ON items(pub_date);
CREATE INDEX IF NOT EXISTS idx_items_pmcid ON items(pmcid);
CREATE INDEX IF NOT EXISTS idx_items_state ON items(enrich_state);
CREATE INDEX IF NOT EXISTS idx_items_refs ON items(refs_done);

CREATE TABLE IF NOT EXISTS datasets (
    id INTEGER PRIMARY KEY,
    article_doi TEXT NOT NULL,
    ident TEXT NOT NULL,
    kind TEXT,
    repo TEXT,
    label TEXT,
    url TEXT,
    source TEXT,
    section TEXT,
    conf TEXT,
    UNIQUE(article_doi, ident)
);
CREATE INDEX IF NOT EXISTS idx_ds_article ON datasets(article_doi);
CREATE INDEX IF NOT EXISTS idx_ds_repo ON datasets(repo);

CREATE TABLE IF NOT EXISTS candidates (
    doi TEXT PRIMARY KEY,
    checked INTEGER DEFAULT 0,
    is_dataset INTEGER,
    title TEXT,
    repo TEXT
);
CREATE TABLE IF NOT EXISTS cand_link (
    cand_doi TEXT NOT NULL,
    article_doi TEXT NOT NULL,
    section TEXT,
    PRIMARY KEY (cand_doi, article_doi)
);

CREATE TABLE IF NOT EXISTS windows (
    k TEXT PRIMARY KEY,
    done_at TEXT
);

CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started TEXT,
    finished TEXT,
    args TEXT,
    stats TEXT
);
"""

# 这些列由各来源"有值才覆盖"，其余列一律以新值为准
KEEP_IF_SET = {"abstract", "pmcid", "keywords", "topics", "mesh", "is_oa", "oa_status", "oa_pdf",
               "authors", "n_authors", "data_statement", "license", "funder", "pub_date", "title"}


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def begin_run(conn: sqlite3.Connection, args: str) -> int:
    cur = conn.execute("INSERT INTO runs (started, args) VALUES (?, ?)", (now(), args))
    conn.commit()
    return int(cur.lastrowid)


def end_run(conn: sqlite3.Connection, run_id: int, stats: dict | None = None):
    conn.execute("UPDATE runs SET finished = ?, stats = ? WHERE id = ?",
                 (now(), json.dumps(stats or {}, ensure_ascii=False), run_id))
    conn.commit()


def upsert(conn: sqlite3.Connection, run_id: int, rec: dict, *, overwrite=()) -> bool:
    """按 DOI 合并一条记录。返回是否为新文章。overwrite 里的列无条件以新值为准。"""
    doi = rec["doi"]
    row = conn.execute("SELECT * FROM items WHERE doi = ?", (doi,)).fetchone()
    ts = now()
    if row is None:
        cols = ["doi", "journal", "first_seen", "last_seen", "first_run", "last_run"]
        vals = [doi, rec["journal"], ts, ts, run_id, run_id]
        for k, v in rec.items():
            if k in ("doi", "journal") or v is None or v == "" or v == []:
                continue
            cols.append(k)
            vals.append(_enc(k, v))
        conn.execute(f"INSERT INTO items ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", vals)
        return True
    sets, vals = [], []
    for k, v in rec.items():
        if k in ("doi", "journal") or v is None or v == "" or v == []:
            continue
        if k in KEEP_IF_SET and k not in overwrite and row[k] not in (None, ""):
            continue
        sets.append(f"{k} = ?")
        vals.append(_enc(k, v))
    sets += ["last_seen = ?", "last_run = ?"]
    vals += [ts, run_id]
    conn.execute(f"UPDATE items SET {', '.join(sets)} WHERE doi = ?", vals + [doi])
    return False


_LIST_COLS = {"authors", "keywords", "topics", "mesh", "pub_types", "funder", "refs", "relation"}


def _enc(k: str, v):
    if k in _LIST_COLS and isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False)
    return v


def set_state(conn: sqlite3.Connection, doi: str, **fields):
    sets = ", ".join(f"{k} = ?" for k in fields)
    conn.execute(f"UPDATE items SET {sets} WHERE doi = ?", list(fields.values()) + [doi])


def add_dataset(conn: sqlite3.Connection, article_doi: str, ds: dict) -> bool:
    cur = conn.execute(
        "INSERT OR IGNORE INTO datasets (article_doi, ident, kind, repo, label, url, source, section, conf)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (article_doi, ds["ident"], ds.get("kind"), ds.get("repo"), ds.get("label"), ds.get("url"),
         ds.get("source"), ds.get("section"), ds.get("conf")),
    )
    # 同一数据集先以低可信度入库、后以高可信度出现时，升级仓库与可信度
    if cur.rowcount == 0 and ds.get("conf") == "high":
        conn.execute(
            "UPDATE datasets SET repo = COALESCE(?, repo), label = COALESCE(?, label), conf = 'high',"
            " url = COALESCE(?, url) WHERE article_doi = ? AND ident = ? AND conf != 'high'",
            (ds.get("repo"), ds.get("label"), ds.get("url"), article_doi, ds["ident"]),
        )
    return cur.rowcount > 0


def add_candidate(conn: sqlite3.Connection, cand_doi: str, article_doi: str, section: str):
    conn.execute("INSERT OR IGNORE INTO candidates (doi) VALUES (?)", (cand_doi,))
    conn.execute("INSERT OR IGNORE INTO cand_link (cand_doi, article_doi, section) VALUES (?, ?, ?)",
                 (cand_doi, article_doi, section))


def window_done(conn: sqlite3.Connection, key: str, max_age_days: float | None = None) -> bool:
    row = conn.execute("SELECT done_at FROM windows WHERE k = ?", (key,)).fetchone()
    if not row:
        return False
    if max_age_days is None:
        return True
    done = datetime.fromisoformat(row["done_at"])
    return (datetime.now() - done).total_seconds() < max_age_days * 86400


def mark_window(conn: sqlite3.Connection, key: str):
    conn.execute("INSERT OR REPLACE INTO windows (k, done_at) VALUES (?, ?)", (key, now()))


def commit(conn: sqlite3.Connection):
    conn.commit()
