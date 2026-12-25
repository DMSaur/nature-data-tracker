"""生成页面数据：按年分文件的数据、清单，以及两张导出表。"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

import config
from . import classify, store, resources, reverse

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
EXPORT_DIR = ROOT / "export"

# 文章记录的列顺序（页面端按序号读取）
COLS = ["doi", "date", "j", "type", "title", "authors", "n", "abstract", "kw", "disc", "dtype",
        "oa", "st", "new", "ft", "ds", "zh", "candidates", "checked"]
DISC_NAME = {c["id"]: c["name"] for c in config.DISCIPLINES}
DISC_NAME["other"] = "其他"
DTYPE_NAME = {c["id"]: c["name"] for c in config.DATA_TYPES}
DTYPE_NAME.update(resources.TYPES)
DTYPE_NAME["other"] = "未细分"


def cls_version() -> str:
    blob = json.dumps([config.DISCIPLINES, config.DATA_TYPES, config.OPENALEX_SUBFIELD_MAP,
                       config.OPENALEX_FIELD_MAP], sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.md5(blob.encode()).hexdigest()[:10]


def _ensure_cols(conn):
    for col in ("disc", "dtype", "cls_v"):
        try:
            conn.execute(f"ALTER TABLE items ADD COLUMN {col} TEXT")
        except Exception:
            pass


def relabel_datasets(conn, log=print) -> int:
    """识别表更新后，把已入库链接的仓库名重新对一遍。"""
    from .extract import normalize
    n = 0
    for row in conn.execute("SELECT id, ident, kind, repo FROM datasets").fetchall():
        ident, _kind, _url, repo = normalize(row["kind"] or "url", row["ident"])
        if repo and repo != row["repo"]:
            conn.execute("UPDATE datasets SET repo = ? WHERE id = ?", (repo, row["id"]))
            n += 1
    conn.commit()
    if n:
        log(f"  更新了 {n} 个数据集的仓库名")
    return n


def build(log=print, translate_titles=True) -> dict:
    conn = store.connect()
    _ensure_cols(conn)
    relabel_datasets(conn, log)
    ver = cls_version()
    latest_run = conn.execute("SELECT MAX(id) FROM runs").fetchone()[0] or 0
    latest_adding = conn.execute("SELECT MAX(first_run) FROM items").fetchone()[0] or 0
    new_cutoff = (date.today() - timedelta(days=45)).isoformat()
    latest_done = conn.execute("SELECT finished FROM runs WHERE id = ?", (latest_run,)).fetchone()

    rows = conn.execute(
        "SELECT * FROM items WHERE (is_retracted = 0 OR is_retracted IS NULL) AND title IS NOT NULL"
        " ORDER BY pub_date").fetchall()
    ds_rows = conn.execute(
        "SELECT article_doi, ident, kind, repo, label, url, conf, source FROM datasets"
        " WHERE conf IN ('high', 'med')").fetchall()
    by_article = defaultdict(list)
    for d in ds_rows:
        by_article[d["article_doi"]].append(d)

    years: dict[str, list] = defaultdict(list)
    counts = Counter()
    by_journal = {"n": Counter(), "s": Counter()}
    repo_counts = Counter()
    disc_counts = Counter()
    dtype_counts = Counter()
    pending_cls = []
    articles_csv, datasets_csv = [], []

    reverse_map = json.loads(reverse.RESULT.read_text()) if reverse.RESULT.exists() else {}
    manifest = DATA_DIR / 'files.json'
    files = json.loads(manifest.read_text()) if manifest.exists() else {}
    keys = set()
    cache = DATA_DIR / "titles_zh.json"
    translations = json.loads(cache.read_text()) if cache.exists() else {}
    from .translate import fill
    before = dict(translations)
    if translate_titles:
        fill(rows, translations, log)
    if translations != before:
        tmp = cache.with_suffix(".tmp")
        tmp.write_text(json.dumps(translations, ensure_ascii=False, indent=1))
        tmp.replace(cache)
    for r in rows:
        jcode = "n" if r["journal"] == "nature" else "s"
        ds = resources.prepare(by_article.get(r["doi"], []), counts)
        lookup = reverse_map.get(r['doi'], {})
        candidates = reverse.combine(ds,lookup,counts)
        keys.update(d["key"] for d in ds)
        zh = translations.get(r["doi"], "")
        counts["translated"] += bool(zh)
        repos = sorted({d["repo"] for d in ds if d["repo"]})
        if r["cls_v"] == ver and r["disc"] is not None:
            disc = json.loads(r["disc"])
            dtype = json.loads(r["dtype"])
        else:
            disc, dtype = classify.classify(
                r["title"] or "", json.loads(r["keywords"] or "[]"), r["abstract"] or "",
                r["data_statement"] or "", json.loads(r["topics"] or "[]"), repos)
            pending_cls.append((json.dumps(disc, ensure_ascii=False), json.dumps(dtype, ensure_ascii=False), ver, r["doi"]))
        dtype = resources.tags(r["title"], dtype)
        # "新增"指最近一次有新文章入库的那一轮首次收录、且发表日期在近 45 天内的文章；回填的旧文章不算新增
        is_new = 1 if (latest_adding and r["first_run"] == latest_adding and (r["pub_date"] or "") >= new_cutoff) else 0
        oa = -1 if r["is_oa"] is None else int(r["is_oa"])
        rec = [
            r["doi"], r["pub_date"], jcode, r["art_type"] or config.JOURNALS[r["journal"]]["default_type"],
            r["title"], "; ".join(json.loads(r["authors"] or "[]")), r["n_authors"] or 0,
            r["abstract"] or "", " ; ".join(json.loads(r["keywords"] or "[]")), disc, dtype, oa,
            (r["data_statement"] or "")[:700], is_new,
            (2 if r["enrich_state"] == "noaccess" and not r["has_fulltext"] else int(r["has_fulltext"] or 0)),
            [[d["repo"], d["label"] or "", d["url"] or "", d["kind"], d["ident"], d["key"], d["source"], d["conf"], d.get("match",""), files.get(d["ident"],[])] for d in ds], zh,
            candidates, lookup.get('stamp',0),
        ]
        y = (r["pub_date"] or "")[:4]
        y = y if y.isdigit() and len(y) == 4 else "0000"
        years[y].append(rec)

        with_ds = 1 if ds else 0
        counts["articles"] += 1
        counts["with_ds"] += with_ds
        counts["datasets"] += len(ds)
        counts["ft_read"] += int(r["has_fulltext"] or 0)
        counts["new_articles"] += is_new
        counts["new_with_ds"] += is_new * with_ds
        counts["oa_unknown"] += 1 if oa < 0 else 0
        bj = by_journal[jcode]
        bj["articles"] += 1
        bj["with_ds"] += with_ds
        bj["ft_read"] += int(r["has_fulltext"] or 0)
        for d in ds:
            if d["repo"]:
                repo_counts[d["repo"]] += 1
        for c in disc:
            disc_counts[c] += 1
        for c in dtype:
            dtype_counts[c] += 1

        jname = config.JOURNALS[r["journal"]]["name"]
        disc_zh = "、".join(DISC_NAME.get(c, c) for c in disc)
        dtype_zh = "、".join(DTYPE_NAME.get(c, c) for c in dtype)
        articles_csv.append([
            r["doi"], jname, r["pub_date"], rec[3], r["title"], rec[5], oa, with_ds, len(ds),
            "、".join(repos), disc_zh, dtype_zh, (r["data_statement"] or "")[:500], f"https://doi.org/{r['doi']}", zh])
        for d in ds:
            datasets_csv.append([
                d["ident"] or "", d["repo"] or "", d["label"] or "", d["url"] or "", d["kind"] or "",
                r["doi"], jname, r["pub_date"], r["title"], disc_zh, dtype_zh, d["conf"] or "", d["source"] or "", d["key"], zh, d.get("match","")])

    if pending_cls:
        conn.executemany("UPDATE items SET disc = ?, dtype = ?, cls_v = ? WHERE doi = ?", pending_cls)
        conn.commit()
        log(f"  重新分类 {len(pending_cls)} 篇")

    year_list = sorted(y for y in years if y != "0000")
    if "0000" in years:
        # 没有日期的文章并入最早年份，避免丢数据
        if year_list:
            years[year_list[0]].extend(years["0000"])
        else:
            year_list = ["0000"]
        del years["0000"]

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for y, recs in years.items():
        (DATA_DIR / f"{y}.js").write_text(
            "window.NDT_DATA=window.NDT_DATA||{};window.NDT_DATA[%d]=%s;\n" % (int(y), json.dumps(recs, ensure_ascii=False)),
            encoding="utf-8")
    for old in DATA_DIR.glob("[0-9][0-9][0-9][0-9].js"):
        if old.stem not in years:
            old.unlink()

    counts["unique"] = len(keys)
    meta = {
        "built_at": store.now(),
        "run_at": (latest_done["finished"] if latest_done and latest_done["finished"] else None) or store.now(),
        "years": [int(y) for y in year_list],
        "cols": COLS,
        "min_date": min((r["pub_date"] for r in rows if r["pub_date"]), default=None),
        "max_date": max((r["pub_date"] for r in rows if r["pub_date"]), default=None),
        "counts": dict(counts),
        "by_journal": {k: dict(v) for k, v in by_journal.items()},
        "journals": {k: {"name": v["name"], "short": v["short"]} for k, v in config.JOURNALS.items()},
        "disc": [{"id": c["id"], "name": c["name"], "n": disc_counts.get(c["id"], 0)} for c in config.DISCIPLINES]
                + [{"id": "other", "name": "其他", "n": disc_counts.get("other", 0)}],
        "dtype": [{"id": c["id"], "name": c["name"], "n": dtype_counts.get(c["id"], 0)} for c in config.DATA_TYPES]
                 + [{"id": k, "name": v, "n": dtype_counts[k]} for k,v in resources.TYPES.items()]
                 + [{"id": "other", "name": "未细分", "n": dtype_counts.get("other", 0)}],
        "repos": [{"name": k, "n": v} for k, v in repo_counts.most_common()],
        "n_repos": len(repo_counts),
    }
    (DATA_DIR / "manifest.js").write_text(
        "window.NDT_META=" + json.dumps(meta, ensure_ascii=False) + ";\n", encoding="utf-8")

    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    _write_csv(EXPORT_DIR / "articles.csv",
               ["doi", "journal", "date", "type", "title", "authors", "is_oa", "has_dataset", "n_datasets",
                "repos", "disciplines", "data_types", "data_statement", "url", "title_zh"], articles_csv)
    _write_csv(EXPORT_DIR / "datasets.csv",
               ["dataset_id", "repo", "dataset_label", "dataset_url", "kind", "article_doi", "journal",
                "date", "article_title", "disciplines", "data_types", "confidence", "source", "resource_key", "title_zh", "datacite_match"], datasets_csv)
    log(f"  页面数据：{len(years)} 个年份文件，{counts['articles']} 篇文章，{counts['with_ds']} 篇有关联资源，"
        f"{counts['datasets']} 条关联；导出表 {len(articles_csv)} / {len(datasets_csv)} 行")
    return {"articles": counts["articles"], "with_ds": counts["with_ds"], "datasets": counts["datasets"]}


def _write_csv(path: Path, header: list, rows: list):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
