#!/usr/bin/env python3
"""公开数据追踪（Nature 与 Scientific Data）——命令行入口。

  python3 fetch.py weekly             每周流程：更新近三周 → 补 2018 年以来的历史 → 读全文 → 核验 → 重建
  python3 fetch.py recent --days 7    只更新近期清单、摘要、开放获取状态与参考文献
  python3 fetch.py history            只补 2018 年以来的清单（可反复运行，已完成的月份自动跳过）
  python3 fetch.py fulltext --limit N 读取开放全文并抽取数据声明与数据集链接
  python3 fetch.py refs               从参考文献里识别数据集
  python3 fetch.py verify             用 OpenAlex 核验候选 DOI
  python3 fetch.py build              只重建页面数据与导出表
  python3 fetch.py status             查看当前库的状态
  python3 fetch.py intros --limit 100 试运行资源中文介绍（只取资料并估算用量）
  python3 fetch.py intros --run        实际生成；--preview 只重建预览页 data/intros_preview.html
"""

from __future__ import annotations

import argparse
import json
import sys
import traceback
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config
from tracker import build as build_mod
from tracker import reverse, crossref, europepmc, fulltext, naturepage, openalex, refs, store

ROOT = Path(__file__).resolve().parent
LOG_DIR = ROOT / "logs"
RECENT_DAYS = 21


def log(msg: str):
    import datetime
    line = f"[{datetime.datetime.now():%m-%d %H:%M:%S}] {msg}"
    print(line, flush=True)
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_DIR / f"{date.today():%Y-%m-%d}.log", "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def run_with_logging(name: str, fn):
    try:
        return fn()
    except Exception as e:  # 单个来源失败不拖垮整轮
        log(f"  {name} 出错：{e}")
        log(traceback.format_exc()[-800:])
        return {}


def do_recent(conn, run_id, days: int, budget: openalex.Budget | None, log=log, verify=True) -> dict:
    today = date.today()
    start = today - timedelta(days=days)
    stats = {}
    log(f"近期清单：{start} 至 {today}")
    stats["crossref"] = run_with_logging("Crossref", lambda: crossref.run(conn, run_id, start, today, log, max_age_days=6))
    years = sorted({start.year, today.year})
    stats["epmc"] = run_with_logging("Europe PMC", lambda: europepmc.run(conn, run_id, years, log, max_age_days=6))
    if budget is not None:
        stats["openalex"] = run_with_logging("OpenAlex", lambda: openalex.run(conn, run_id, start, today, budget, log))
    store.commit(conn)
    stats["refs"] = run_with_logging("参考文献", lambda: refs.run(conn, 20000, log))
    if budget is not None and verify:
        stats["verify"] = run_with_logging("OpenAlex 核验", lambda: openalex.verify_candidates(conn, budget, log))
    return stats


def do_history(conn, run_id, budget: openalex.Budget | None, log=log) -> dict:
    today = date.today()
    end = today - timedelta(days=RECENT_DAYS)
    stats = {}
    log(f"历史清单：{config.START_YEAR}-01-01 至 {end}")
    stats["crossref"] = run_with_logging("Crossref 历史", lambda: crossref.run(conn, run_id, date(config.START_YEAR, 1, 1), end, log))
    years = list(range(config.START_YEAR, end.year))
    if years:
        stats["epmc"] = run_with_logging("Europe PMC 历史", lambda: europepmc.run(conn, run_id, years, log))
    if budget is not None:
        stats["openalex"] = run_with_logging("OpenAlex 历史", lambda: openalex.run(conn, run_id, date(config.START_YEAR, 1, 1), end, budget, log))
    store.commit(conn)
    stats["refs"] = run_with_logging("参考文献", lambda: refs.run(conn, 50000, log))
    if budget is not None:
        stats["verify"] = run_with_logging("OpenAlex 核验", lambda: openalex.verify_candidates(conn, budget, log))
    return stats


def cmd_weekly(args):
    conn = store.connect()
    run_id = store.begin_run(conn, "weekly")
    budget = None if args.no_openalex else openalex.Budget(config.OPENALEX_BUDGET)
    stats = {}
    log("==== 每周更新开始 ====")
    stats["recent"] = do_recent(conn, run_id, RECENT_DAYS, budget, log)
    stats["build1"] = build_mod.build(log, translate_titles=False)
    if not args.no_history:
        stats["history"] = do_history(conn, run_id, budget, log)
    stats["fulltext"] = run_with_logging("全文", lambda: fulltext.run(conn, run_id, args.limit_fulltext, log))
    if naturepage.enabled():
        from tracker import naturepage as _np
        stats["naturepages"] = run_with_logging("nature.com 文章页", lambda: _np.run(conn, run_id, args.limit_naturepages, log))
    if budget is not None:
        stats["verify2"] = run_with_logging("OpenAlex 核验", lambda: openalex.verify_candidates(conn, budget, log))
    stats["reverse"] = run_with_logging("按标题和 DOI 反查仓库", lambda: reverse.run(log))
    stats["build"] = build_mod.build(log)
    store.end_run(conn, run_id, stats)
    log("==== 每周更新结束 ====")


def cmd_recent(args):
    conn = store.connect()
    run_id = store.begin_run(conn, f"recent {args.days}")
    budget = None if args.no_openalex else openalex.Budget(config.OPENALEX_BUDGET)
    log("==== 近期更新开始 ====")
    do_recent(conn, run_id, args.days, budget, log)
    if args.fulltext:
        run_with_logging("全文", lambda: fulltext.run(conn, run_id, args.limit_fulltext, log))
        if budget is not None:
            run_with_logging("OpenAlex 核验", lambda: openalex.verify_candidates(conn, budget, log))
    if not args.no_build:
        build_mod.build(log)
    store.end_run(conn, run_id)
    log("==== 近期更新结束 ====")


def cmd_history(args):
    conn = store.connect()
    run_id = store.begin_run(conn, "history")
    budget = None if args.no_openalex else openalex.Budget(config.OPENALEX_BUDGET)
    log("==== 历史清单开始 ====")
    do_history(conn, run_id, budget, log)
    if not args.no_build:
        build_mod.build(log)
    store.end_run(conn, run_id)
    log("==== 历史清单结束 ====")


def cmd_fulltext(args):
    conn = store.connect()
    run_id = store.begin_run(conn, "fulltext")
    log("==== 读取全文开始 ====")
    fulltext.run(conn, run_id, args.limit, log)
    if not args.no_build:
        build_mod.build(log)
    store.end_run(conn, run_id)
    log("==== 读取全文结束 ====")


def cmd_refs(args):
    conn = store.connect()
    run_id = store.begin_run(conn, "refs")
    refs.run(conn, args.limit, log)
    store.end_run(conn, run_id)


def cmd_verify(args):
    conn = store.connect()
    run_id = store.begin_run(conn, "verify")
    openalex.verify_candidates(conn, openalex.Budget(args.budget), log)
    store.end_run(conn, run_id)


def cmd_naturepages(args):
    from tracker import naturepage
    conn = store.connect()
    run_id = store.begin_run(conn, "naturepages")
    naturepage.run(conn, run_id, args.limit, log)
    store.end_run(conn, run_id)


def cmd_reextract(args):
    conn = store.connect()
    run_id = store.begin_run(conn, "reextract")
    fulltext.reextract(conn, log)
    if not args.no_build:
        build_mod.build(log)
    store.end_run(conn, run_id)


def cmd_reverse(args):
    reverse.run(log, args.all)
    build_mod.build(log)


def cmd_translate(args):
    from tracker import glm_translate
    rows = list(store.connect().execute("SELECT doi,title FROM items WHERE coalesce(is_retracted,0)=0 AND title IS NOT NULL ORDER BY pub_date DESC"))
    cache_path = ROOT / 'data' / 'titles_zh.json'
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    glm_translate.fill(rows, cache, log, limit=args.limit, force=args.force)
    import os
    os.environ['NDT_SKIP_TRANSLATE']='1'
    build_mod.build(log)


def cmd_intros(args):
    """为独立资源写中文介绍。默认先试运行（只取资料、估算用量），加 --run 才调用模型。"""
    from tracker import intros
    if args.preview:
        intros.preview(log)
        return
    intros.run(log, limit=args.limit, repo=args.repo, workers=args.workers, batch_size=args.batch_size,
               model=args.model, effort=args.effort, dry_run=not args.run, force=args.force, order=args.order)
    if args.run:
        intros.preview(log)


def cmd_build(args):
    build_mod.build(log)


def cmd_status(args):
    conn = store.connect()
    one = lambda sql, *a: conn.execute(sql, a).fetchone()[0]
    latest = one("SELECT MAX(id) FROM runs") or 0
    out = {
        "articles": one("SELECT COUNT(*) FROM items"),
        "nature": one("SELECT COUNT(*) FROM items WHERE journal = 'nature'"),
        "scidata": one("SELECT COUNT(*) FROM items WHERE journal = 'scidata'"),
        "with_pmcid": one("SELECT COUNT(*) FROM items WHERE pmcid IS NOT NULL"),
        "ft_read": one("SELECT COUNT(*) FROM items WHERE has_fulltext = 1"),
        "ft_pending": one("SELECT COUNT(*) FROM items WHERE pmcid IS NOT NULL AND has_fulltext = 0 AND enrich_state = 'new'"),
        "ft_noaccess": one("SELECT COUNT(*) FROM items WHERE enrich_state = 'noaccess'"),
        "refs_pending": one("SELECT COUNT(*) FROM items WHERE refs_done = 0 AND refs IS NOT NULL"),
        "datasets": one("SELECT COUNT(*) FROM datasets WHERE conf IN ('high','med')"),
        "articles_with_ds": one("SELECT COUNT(DISTINCT article_doi) FROM datasets WHERE conf IN ('high','med')"),
        "cands_pending": one("SELECT COUNT(*) FROM candidates WHERE checked = 0"),
        "cands_dataset": one("SELECT COUNT(*) FROM candidates WHERE is_dataset = 1"),
        "oa_done": one("SELECT COUNT(*) FROM items WHERE oa_done = 1"),
        "windows_done": one("SELECT COUNT(*) FROM windows"),
        "latest_run": latest,
        "by_year": dict(conn.execute("SELECT substr(pub_date,1,4) y, COUNT(*) FROM items GROUP BY y ORDER BY y").fetchall()),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn, opts in [
        ("weekly", cmd_weekly, [("--limit-fulltext", int, 4000), ("--limit-naturepages", int, 100),
                                ("--no-history", None, None), ("--no-openalex", None, None)]),
        ("recent", cmd_recent, [("--days", int, 21), ("--fulltext", None, None), ("--limit-fulltext", int, 4000),
                                ("--no-openalex", None, None), ("--no-build", None, None)]),
        ("history", cmd_history, [("--no-openalex", None, None), ("--no-build", None, None)]),
        ("fulltext", cmd_fulltext, [("--limit", int, 4000), ("--no-build", None, None)]),
        ("refs", cmd_refs, [("--limit", int, 50000)]),
        ("verify", cmd_verify, [("--budget", int, 300)]),
        ("reextract", cmd_reextract, [("--no-build", None, None)]),
        ("naturepages", cmd_naturepages, [("--limit", int, 50)]),
        ("reverse", cmd_reverse, [("--all", None, None)]),
        ("translate", cmd_translate, [("--limit", int, 0), ("--force", None, None)]),
        ("intros", cmd_intros, [("--limit", int, 0), ("--repo", str, ""), ("--workers", int, 0), ("--batch-size", int, 10),
                                ("--model", str, ""), ("--effort", str, "default"), ("--order", str, "most-used"),
                                ("--run", None, None), ("--force", None, None), ("--preview", None, None)]),
        ("build", cmd_build, []),
        ("status", cmd_status, []),
    ]:
        sp = sub.add_parser(name)
        for flag, typ, default in opts:
            if typ is None:
                sp.add_argument(flag, action="store_true")
            else:
                sp.add_argument(flag, type=typ, default=default)
        sp.set_defaults(fn=fn)
    args = p.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
