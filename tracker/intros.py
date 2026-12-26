"""资源中文介绍：读取仓库资料 → 事实草稿 → 通俗改写 → 原文核验。

每项独立资源（按 resource_key 合并）生成三段：是什么、覆盖范围、研究用途。
三个阶段的 prompt 与 2026-12 模型对比时使用的版本相同，改动 prompt 请同步升级 PROMPT_VERSION。
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

import requests

import config
from . import resources, store
from . import http
from . import glm_translate

ROOT = Path(__file__).resolve().parent.parent
PROMPT_DIR = Path(__file__).resolve().parent / "prompts"
DATA_DIR = ROOT / "data"
CACHE_DIR = ROOT / "cache"

INTROS = DATA_DIR / "intros.json"          # key → 页面显示字段
META = DATA_DIR / "intro_meta.json"        # key → 指纹、模型、核验结果；另有累计用量
MATERIAL = CACHE_DIR / "intro_material.json"  # key → 取到的仓库资料
FACTS = CACHE_DIR / "intro_facts.json"     # key → 事实草稿与原文证据（内部审核用）
PREVIEW = DATA_DIR / "intros_preview.html"

PROMPT_VERSION = "intro-1"
EFFORT = {"default": None, "low": "low"}
# 每批 10 条的实测值（work/model-compare）：总 tokens / 三阶段输入合计
TOTAL_PER_INPUT = {"default": 57835 / 26303, "low": 30037 / 26307}

MAX = dict(description=8000, readme=10000, files=15, abstract=4000, statement=1500, related=2)
JARGON = re.compile(r"矢量|多边形|矩阵|掩膜|列昂惕夫|DeepLab|XML|NIfTI|栅格|SSP|共享社会经济路径|许可|解析步骤")
FIELDS = ("intro", "coverage", "research")

_ncbi_lock = threading.Lock()
_ncbi_last = [0.0]


# ---------- 资源清单 ----------

def load_resources(conn):
    """与 build 相同的合并规则：同一标识或规范化网址的资源只算一项。"""
    rows = conn.execute(
        "SELECT d.article_doi, d.ident, d.kind, d.repo, d.label, d.url, d.conf, d.source"
        " FROM datasets d JOIN items i ON i.doi = d.article_doi"
        " WHERE d.conf IN ('high','med') AND i.title IS NOT NULL"
        " AND (i.is_retracted = 0 OR i.is_retracted IS NULL)").fetchall()
    arts = {}
    for a in conn.execute("SELECT doi, journal, pub_date, title, abstract, data_statement FROM items"):
        arts[a["doi"]] = a
    counts = Counter()
    grouped = resources.prepare([dict(r) for r in rows], counts)
    # prepare 合并同一标识后只留一条记录，论文与资源的全部关联在这里另外按标识归组
    links = defaultdict(set)
    for r in rows:
        k = resources.identity(dict(r))
        if k:
            links[k].add(r["article_doi"])
    out = []
    for d in grouped:
        key = recs = d["key"]
        linked = sorted((arts.get(a) for a in links[key] if arts.get(a)), key=_article_rank, reverse=True)
        out.append({
            "key": key,
            "repo": d["repo"] or "",
            "label": (d["label"] or "").strip(),
            "url": d["url"] or d["ident"] or "",
            "ident": d["ident"] or "",
            "kind": d["kind"] or "",
            "n_articles": len(links[key]),
            "articles": [dict(a) for a in linked[:3]],
        })
    return out


def _article_rank(a):
    return (1 if a["journal"] == "scidata" else 0, 1 if a["abstract"] else 0,
            1 if a["data_statement"] else 0, a["pub_date"] or "")


# ---------- 取资料 ----------

def _plain(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", " ", x or ""))).strip()


_direct = requests.Session()
_direct.trust_env = False
_proxied = requests.Session()
_proxied.proxies = {"http": http.PROXY, "https": http.PROXY}
_route = {}
_route_lock = threading.Lock()


class Missing(Exception):
    pass


def wget(url, params=None, raw=False):
    """先走上次成功的线路，不通再换另一条；两条都不行抛 Missing，404 抛 Missing("404")。
    直连 Zenodo、Figshare、DataCite、GitHub 时通时不通，走本地代理稳定，所以不固定线路。"""
    host = re.sub(r"^https?://([^/]+).*", r"\1", url)
    order = ["direct", "proxy"]
    with _route_lock:
        first = _route.get(host)
    if first in order:
        order.remove(first)
        order.insert(0, first)
    status = None
    for route in order:
        sess = _direct if route == "direct" else _proxied
        try:
            r = sess.get(url, params=params, headers=http.UA, timeout=(8, 40))
        except requests.RequestException:
            continue
        status = r.status_code
        if r.status_code == 200:
            with _route_lock:
                _route[host] = route
            return r.content if raw else r.json()
        if r.status_code == 404:
            raise Missing("404")
    raise Missing(f"HTTP {status}" if status else "连接失败")


def _try(fn, *args, **kw):
    try:
        return fn(*args, **kw), None
    except (Missing, RuntimeError, http.NotFound, http.Exhausted, requests.RequestException, KeyError, TypeError,
            ValueError, IndexError, AttributeError) as e:
        return None, type(e).__name__


def _zenodo(doi, url):
    m = re.search(r"zenodo[./](?:records/|deposit/)?(\d+)", doi + " " + url)
    return m and m[1]


def _figshare(doi):
    return re.search(r"10\.6084/m9\.figshare\.(\d+)(?:\.v(\d+))?(?!\d)", doi or "")


def doi_candidates(doi):
    """少量 DOI 在抽取时粘上了后面的文字；原样查不到时，从右端逐步截短再试。"""
    out = [doi]
    glued = doi.find("10.", 3)
    if glued > 0:
        out.append(doi[:glued])
    for n in range(1, 9):
        out.append(doi[:-n])
    return list(dict.fromkeys(d for d in out if re.match(r"10\.\d{4,9}/\S{3,}$", d)))


def _ncbi(ident, url, repo):
    text = ident + " " + url
    for pattern, db in ((r"\bGSE\d+\b", "gds"), (r"\bPRJ[EDN][A-Z]\d+\b", "bioproject"),
                        (r"\bGC[AF]_\d+\.\d+\b", "assembly"), (r"\b(?:SRP|SRX|SRS|SAMN|SRR)\d+\b", "sra"),
                        (r"\bEMD-\d+\b", None)):
        m = re.search(pattern, text)
        if m:
            return m[0], db
    return None, None


EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"


def _eutils(endpoint, **params):
    """E-utilities 不带密钥时每秒 3 次；这里串行限速。"""
    with _ncbi_lock:
        wait = 0.4 - (time.monotonic() - _ncbi_last[0])
        if wait > 0:
            time.sleep(wait)
        _ncbi_last[0] = time.monotonic()
        return wget(EUTILS + endpoint, dict(params, retmode="json"))


def fetch_ncbi(acc, db):
    """先按编号查内部 uid，再取摘要。"""
    if not db:
        return None
    hits = _eutils("esearch.fcgi", db=db, term=f"{acc}[ACCN]" if db == "gds" else acc).get("esearchresult", {})
    uids = hits.get("idlist") or []
    if not uids:
        raise RuntimeError("编号未查到")
    data = _eutils("esummary.fcgi", db=db, id=uids[0])
    doc = (data.get("result") or {}).get(uids[0])
    if not isinstance(doc, dict):
        raise RuntimeError("空结果")
    keep = {}
    for k in ("title", "summary", "description", "organism", "scientific_name", "taxon", "platform",
              "assay_type", "library_strategy", "library_source", "sample_title", "gdstype", "n_samples",
              "spots", "bases", "assembly_name", "assembly_status", "submittercountry"):
        v = doc.get(k)
        if isinstance(v, (str, int)) and str(v).strip() and str(v).strip() not in ("-", "0"):
            keep[k] = str(v)[:3000]
    return keep or None


def github_readme(url):
    m = re.match(r"(?:https?://)?(?:www\.)?github\.com/([^/]+)/([^/]+)/?", url or "")
    if not m:
        return None
    owner, repo = m[1], m[2].removesuffix(".git")
    for branch in ("HEAD", "main", "master"):
        for name in ("README.md", "README.rst", "README.txt", "readme.md"):
            raw, err = _try(wget, f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{name}", raw=True)
            if raw:
                return raw.decode("utf-8", "ignore")
    return None


def gather(res):
    """取仓库说明、README、文件清单或数据库编号摘要。失败不影响流程，只少一份资料。"""
    doi = ""
    for text in (res["ident"], res["url"]):
        if not text:
            continue
        m = re.match(r"https?://(?:dx\.)?doi\.org/(10\.\d+/.+)", text or "", re.I) if text else None
        if res["kind"] == "doi" and text is res["ident"] and re.match(r"10\.\d+/\S+$", text, re.I):
            doi = text
        elif m:
            doi = m[1]
    doi = doi.strip().lower()
    url = res["url"]
    warehouse, accession, error = None, None, None

    if "bitbucket.org/" in url:
        def bb():
            mm = re.match(r"(?:https?://)?bitbucket\.org/([^/]+)/([^/]+)/?", url)
            return wget(f"https://bitbucket.org/{mm[1]}/{mm[2]}/raw/HEAD/README.md", raw=True).decode("utf-8", "ignore")
        readme, error = _try(bb)
        if readme:
            warehouse = {"title": res["label"], "readme": readme[:MAX["readme"]]}
    if warehouse is None and (res["repo"] == "GitHub" or "github.com/" in url):
        readme, error = _try(github_readme, url)
        if readme:
            warehouse = {"title": res["label"], "readme": readme[:MAX["readme"]]}
    zen = _zenodo(doi, url)
    if warehouse is None and zen:
        def load():
            d = wget(f"https://zenodo.org/api/records/{zen}")
            md = d["metadata"]
            w = {"title": md.get("title", ""), "description": _plain(md.get("description", ""))[:MAX["description"]],
                 "files": [{"key": f.get("key"), "size": f.get("size")} for f in d.get("files", [])[:MAX["files"]]]}
            readme = next((f for f in d.get("files", [])
                           if re.match("readme", f.get("key", ""), re.I) and (f.get("size") or 0) < 50000), None)
            if readme:
                try:
                    w["readme"] = wget(readme["links"]["self"], raw=True).decode("utf-8", "ignore")[:MAX["readme"]]
                except Missing:
                    pass
            return w
        warehouse, error = _try(load)
    fig = _figshare(doi)
    if warehouse is None and not error and fig:
        def load():
            d = wget("https://api.figshare.com/v2/articles/" + fig[1] + (f"/versions/{fig[2]}" if fig[2] else ""))
            return {"title": d.get("title", ""), "description": _plain(d.get("description", ""))[:MAX["description"]],
                    "files": [{"name": f.get("name"), "size": f.get("size")} for f in d.get("files", [])[:MAX["files"]]]}
        warehouse, error = _try(load)
    if warehouse is None and doi and not error and doi.startswith("10.5061/dryad"):
        def load():
            d = wget("https://datadryad.org/api/v2/datasets/doi:" + doi)
            return {"title": d.get("title", ""), "description": _plain(d.get("abstract") or d.get("usageNotes", ""))[:MAX["description"]]}
        warehouse, error = _try(load)
    if warehouse is None and doi and not error:
        def load():
            attrs = None
            for cand in doi_candidates(doi):
                try:
                    attrs = wget("https://api.datacite.org/dois/" + cand)["data"]["attributes"]
                    break
                except Missing as e:
                    if str(e) != "404":
                        raise
                    try:
                        m = wget("https://api.crossref.org/works/" + cand)["message"]
                    except Missing as e2:
                        if str(e2) != "404":
                            raise
                        continue
                    attrs = {"titles": [{"title": m.get("title", [""])[0]}],
                                      "descriptions": [{"description": m.get("abstract", "")}]}
                    break
            if attrs is None:
                raise Missing("404")
            return {"title": attrs["titles"][0]["title"] if attrs.get("titles") else "",
                    "description": " ".join(_plain(x.get("description", "")) for x in attrs.get("descriptions", []))[:MAX["description"]]}
        warehouse, error = _try(load)
    acc, db = _ncbi(res["ident"], url, res["repo"])
    if acc:
        val, err = _try(fetch_ncbi, acc, db)
        if val:
            accession = {"database": db, "accession": acc, "summary": val}
        elif error:
            error = error or f"{acc}:{err}"

    primary = res["articles"][0] if res["articles"] else {}
    related = [a["title"] for a in res["articles"][1:] if a["title"] != primary.get("title")][:MAX["related"]]
    return {
        "resource": {"dataset_id": res["ident"] or res["url"], "dataset_label": res["label"],
                     "repo": res["repo"], "dataset_url": res["url"]},
        "title": primary.get("title"),
        "abstract": (primary.get("abstract") or "")[:MAX["abstract"]] or None,
        "data_statement": (primary.get("data_statement") or "")[:MAX["statement"]] or None,
        "related_titles": related,
        "warehouse": warehouse,
        "accession": accession,
        "fetch_error": error,
    }


def material_cache():
    return json.loads(MATERIAL.read_text()) if MATERIAL.exists() else {}


def fingerprint(material, model, effort):
    blob = json.dumps([PROMPT_VERSION, model, effort, material], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()


# ---------- 调用模型 ----------

def _parse(text, ids):
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    value = json.loads(text)
    if isinstance(value, list):
        value = {v.pop("id"): v for v in value}
    if not isinstance(value, dict):
        raise ValueError("返回的不是对象")
    missing = set(ids) - set(value)
    if missing:
        raise ValueError(f"缺少 {len(missing)} 条：{sorted(missing)[:3]}")
    return {i: value[i] for i in ids}


def _str_list(x, cap=None):
    if x is None:
        return []
    if isinstance(x, (str, int, float)):
        x = [x]
    out = [str(i).strip() for i in (x if isinstance(x, (list, tuple)) else [x]) if i is not None and str(i).strip()]
    return out[:cap] if cap else out


def _opt_str(x, cap=None):
    if x is None or isinstance(x, (list, tuple, dict)):
        return None
    x = str(x).strip()
    if not x or x.lower() in ("null", "none", "n/a"):
        return None
    return x[:cap] if cap else x


def _check(stage, value):
    """把模型偶发的小偏差就地纠正（字符串当数组、null 当空串等）；只有缺条目或整条不是对象才报错。"""
    for i, v in value.items():
        if not isinstance(v, dict):
            raise ValueError(f"{i} 不是对象")
        if stage == "facts":
            if v.get("kind") not in ("dataset", "code", "unresolved"):
                v["kind"] = "unresolved" if str(v.get("kind", "")).lower().startswith(("un", "unknown")) else "dataset"
            v["what"] = str(v.get("what") or "").strip()
            v["region"] = _opt_str(v.get("region"), 60)
            v["period"] = _opt_str(v.get("period"), 80)
            v["research_uses"] = _str_list(v.get("research_uses"), 2)
            v["important_detail"] = _opt_str(v.get("important_detail"), 80)
            if not isinstance(v.get("evidence"), dict):
                v["evidence"] = {}
            v["review_flags"] = _str_list(v.get("review_flags"))
        elif stage == "writing":
            for name in ("intro", "coverage"):
                v[name] = "" if isinstance(v.get(name), (list, tuple, dict)) or v.get(name) is None else str(v[name]).strip()
            v["research"] = _str_list(v.get("research"), 2)
        else:
            v["pass"] = str(v.get("pass", True)).strip().lower() not in ("false", "no", "0", "fail")
            v["issues"] = _str_list(v.get("issues"))
            rep = v.get("replacements") if isinstance(v.get("replacements"), dict) else {}
            v["replacements"] = {k: (_str_list(rep[k], 2) if k == "research" else str(rep[k]).strip())
                                 for k in rep if k in FIELDS and not isinstance(rep[k], dict)}


def call(stage, prompt, payload, ids, cfg, key, effort):
    body = dict(model=cfg["model"], system=prompt, messages=[dict(role="user", content=json.dumps(payload, ensure_ascii=False))],
                max_tokens=cfg.get("intro_max_tokens", 24000), temperature=0.2)
    if EFFORT[effort]:
        body["output_config"] = {"effort": EFFORT[effort]}
    resp = requests.post(cfg["base_url"].rstrip("/") + "/v1/messages",
                         headers={"Authorization": "Bearer " + key, "anthropic-version": "2023-06-01"},
                         json=body, timeout=900)
    if not resp.ok:
        try:
            code = str(resp.json().get("error", {}).get("code", ""))
        except ValueError:
            code = ""
        if code == "1113":
            raise RuntimeError("GLM 接口余额不足或无可用资源包（1113）")
        raise RuntimeError(f"GLM 接口 HTTP {resp.status_code}")
    obj = resp.json()
    usage = obj.get("usage", {})
    if obj.get("stop_reason") != "end_turn":
        raise ValueError("GLM 输出未完整结束")
    text = "".join(b.get("text", "") for b in obj.get("content", []) if b.get("type") == "text")
    value = _parse(text, ids)
    _check(stage, value)
    return value, usage


def run_batch(batch, cfg, key, effort):
    """batch: [(key, material)]。三个阶段顺序执行，返回每项的显示字段、事实与核验结果。"""
    prompts = {s: (PROMPT_DIR / f"{s}.txt").read_text() for s in ("facts", "writing", "review")}
    sid = {f"r{i}": k for i, (k, _) in enumerate(batch)}
    # prompt 要求按输入 id 逐条返回，每条记录里必须带 id（对比测试时也是这样）
    mat = {f"r{i}": dict(m, id=f"r{i}") for i, (_, m) in enumerate(batch)}
    usage_total = Counter()
    seconds = 0.0
    facts, written = {}, {}

    def go(stage, payload):
        nonlocal seconds
        last = None
        for attempt in range(3):
            started = time.perf_counter()
            try:
                value, usage = call(stage, prompts[stage], payload, sid, cfg, key, effort)
                if isinstance(value, list):  # 偶尔返回带 id 的数组
                    value = {v.pop("id"): v for v in value}
                seconds += time.perf_counter() - started
                usage_total.update({k: usage.get(k, 0) for k in
                                    ("input_tokens", "output_tokens", "cache_read_input_tokens")})
                return value
            except RuntimeError as exc:
                seconds += time.perf_counter() - started
                if "1113" in str(exc) or "HTTP 401" in str(exc) or "HTTP 403" in str(exc):
                    raise
                last = exc
            except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
                seconds += time.perf_counter() - started
                last = exc
            time.sleep(5 * (attempt + 1))
        raise RuntimeError(f"{stage} 阶段失败：{last}")

    f = go("facts", [mat[i] for i in sid])
    facts = f
    inputs = []
    for i, v in f.items():
        ev = v.get("evidence") or {}
        inputs.append(dict(id=i, kind=v.get("kind"), facts=ev.get("what") or [], region=v.get("region"),
                           period=v.get("period"), research_uses=v.get("research_uses") or [],
                           important_evidence=ev.get("important_detail") or [], review_flags=v.get("review_flags") or []))
    w = go("writing", inputs)
    written = w
    audit = go("review", [dict(id=i, source=mat[i], display=w[i]) for i in sid])

    out = {}
    for i, k in sid.items():
        final = dict(w[i])
        a = audit[i] or {}
        for name, val in (a.get("replacements") or {}).items():
            final[name] = val
        unresolved = f[i].get("kind") == "unresolved" or not str(final["intro"]).strip()
        length = len(final["intro"]) + len(final["coverage"]) + sum(len(x) for x in final["research"])
        flags = []
        if not unresolved and length > 220:
            flags.append("long")
        if not unresolved and JARGON.search(json.dumps(final, ensure_ascii=False)):
            flags.append("jargon")
        # 核验未通过时修改稿已经替换进文案，所以不打标记；核验意见存进 meta 备查
        out[k] = {
            "label": _label(mat[i]),
            "repo": mat[i]["resource"]["repo"],
            "url": mat[i]["resource"]["dataset_url"],
            "intro": "" if unresolved else final["intro"].strip(),
            "coverage": "" if unresolved else final["coverage"].strip(),
            "research": [] if unresolved else [str(x).strip() for x in final["research"]][:2],
            "state": "unresolved" if unresolved else "done",
            "flags": flags,
            "issues": [str(x) for x in a.get("issues") or []][:5],
            "_facts": f[i],
            "_source_flags": [str(x) for x in f[i].get("review_flags") or []][:5],
        }
    return out, dict(usage_total), round(seconds, 1)


# ---------- 主流程 ----------

def _atomic(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=1))
    tmp.replace(path)


def _label(m):
    """库里多数资源没有单独存标题，依次用资源标题、仓库说明里的标题、数据库编号代替。"""
    w = m.get("warehouse") or {}
    a = m.get("accession") or {}
    return ((m.get("resource") or {}).get("dataset_label") or w.get("title") or "").strip() or \
        (f"{m['resource']['repo']} {a.get('accession', '')}".strip() if a.get("accession") else "") or \
        (m.get("title") or "").strip()


def _chars(material):
    kept = {k: v for k, v in material.items() if k not in ("resource", "kind", "related_titles")}
    return len(json.dumps(kept, ensure_ascii=False))


def run(log=print, limit=0, repo="", workers=None, batch_size=10, model=None, effort="default",
        dry_run=False, force=False, order="most-used"):
    res = load_resources(store.connect())
    meta = json.loads(META.read_text()) if META.exists() else {"usage": {}, "resources": {}}
    intros = json.loads(INTROS.read_text()) if INTROS.exists() else {}
    cache = material_cache()
    relabeled = 0
    for k, v in intros.items():  # 早期版本没写标题和链接的条目补上
        if k in cache and (not v.get("label") or not v.get("url")):
            v["label"] = v.get("label") or _label(cache[k])
            v.setdefault("repo", cache[k]["resource"]["repo"])
            v.setdefault("url", cache[k]["resource"]["dataset_url"])
            relabeled += 1
    if relabeled:
        _atomic(INTROS, intros)
    if repo:
        res = [r for r in res if r["repo"] == repo]
    if order == "random":  # 固定种子的随机序，便于分层验收时每次抽到同一批
        res.sort(key=lambda r: hashlib.md5(r["key"].encode()).hexdigest())
    elif order == "newest":
        res.sort(key=lambda r: (r["articles"][0]["pub_date"] if r["articles"] else "", r["key"]), reverse=True)
    else:
        res.sort(key=lambda r: (-r["n_articles"], r["key"]))

    cfg = glm_translate.config()
    # 2026-12 的 10 条对比里，5.3-Flash 默认思考的事实错误最少，所以默认用它而不是标题翻译的模型
    model = model or cfg.get("intro_model") or "glm-5.3-flash"
    effort = "low" if effort == "low" else "default"
    todo_res = res if limit else res
    if limit:
        todo_res = [r for r in res if not meta["resources"].get(r["key"]) or r["key"] not in cache or force][:limit]
    fresh = [r for r in todo_res if r["key"] not in cache]
    if fresh:
        started = time.perf_counter()
        got = 0
        errs = Counter()
        with ThreadPoolExecutor(max_workers=cfg.get("intro_fetch_workers", 10)) as pool:
            for key, m in pool.map(lambda r: (r["key"], gather(r)), fresh):
                cache[key] = m
                got += 1
                if m["fetch_error"]:
                    errs[str(m["fetch_error"])[:40]] += 1
                if got % 200 == 0:
                    _atomic(MATERIAL, cache)
                    log(f"  已取资料 {got}/{len(fresh)} 项，{(time.perf_counter() - started) / 60:.1f} 分钟")
        _atomic(MATERIAL, cache)
        log(f"  取资料：{len(fresh)} 项，{(time.perf_counter() - started) / 60:.1f} 分钟；"
            f"有仓库说明 {sum(1 for r in fresh if (cache[r['key']]['warehouse'] or {}).get('description'))} 项，"
            f"有 README {sum(1 for r in fresh if (cache[r['key']]['warehouse'] or {}).get('readme'))} 项，"
            f"有数据库摘要 {sum(1 for r in fresh if cache[r['key']]['accession'])} 项，取不到 {sum(errs.values())} 项"
            + (f"（{dict(errs.most_common(3))}）" if errs else ""))
    missing = []
    for r in res:
        if r["key"] in cache:
            fp = fingerprint(cache[r["key"]], model, effort)
            done = meta["resources"].get(r["key"], {})
            blank = intros.get(r["key"], {}).get("state") == "done" and not intros[r["key"]]["intro"].strip()
            if force or blank or done.get("fingerprint") != fp:  # 标为已写但正文为空的也算待写
                missing.append((r["key"], cache[r["key"]]))

    todo = missing if not limit else [x for x in missing if x[0] in {r["key"] for r in todo_res}]
    batches = [todo[i:i + batch_size] for i in range(0, len(todo), batch_size)]
    chars = sum(_chars(m) for _, m in todo)
    in_tok = chars / 3.2
    log(f"  资源介绍：{len(res)} 项资源，{len(missing)} 项待写，本次处理 {len(todo)} 项（{len(batches)} 批）；"
        f"模型 {model}（{'低思考' if effort == 'low' else '默认思考'}）")
    log(f"  预计输入约 {in_tok / 10000:.1f} 万 tokens，合计约 {in_tok * TOTAL_PER_INPUT[effort] / 10000:.1f} 万 tokens")
    if dry_run or not todo:
        if cfg.get("protocol") != "anthropic":
            raise RuntimeError("translation.json 的 protocol 需为 anthropic")
        return {"pending": len(missing), "processed": 0}

    key = glm_translate.key_for(cfg)
    workers = workers or cfg.get("intro_workers") or 4
    facts_all = json.loads(FACTS.read_text()) if FACTS.exists() else {}
    n, failed, unresolved, flagged = 0, [], 0, 0
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = {pool.submit(run_batch, b, cfg, key, effort): b for b in batches}
        for job in as_completed(jobs):
            batch = jobs[job]
            try:
                out, usage, seconds = job.result()
            except Exception as exc:
                failed.append([k for k, _ in batch])
                log(f"  一批 {len(batch)} 项未完成，保留进度下次重试：{str(exc)[:160]}")
                continue
            now = datetime.now().isoformat(timespec="seconds")
            for k, v in out.items():
                fp = fingerprint(cache[k], model, effort)
                intros[k] = {name: v[name] for name in ("label", "repo", "url", "intro", "coverage", "research", "state", "flags")}
                meta["resources"][k] = {"fingerprint": fp, "model": model, "effort": effort, "updated_at": now,
                                        "source_flags": v["_source_flags"], "review_issues": v["issues"]}
                facts_all[k] = v["_facts"]
                unresolved += v["state"] == "unresolved"
                flagged += bool(v["flags"])
            for name, val in usage.items():
                meta["usage"][name] = meta["usage"].get(name, 0) + val
            meta["usage"]["calls"] = meta["usage"].get("calls", 0) + 3
            meta["usage"]["seconds"] = round(meta["usage"].get("seconds", 0) + seconds, 1)
            n += len(out)
            _atomic(INTROS, intros)
            _atomic(META, meta)
            _atomic(FACTS, facts_all)
            total = usage.get("input_tokens", 0) + usage.get("output_tokens", 0)
            log(f"  已写 {n}/{len(todo)} 项（资料不足 {unresolved}，带标记 {flagged}），本批 {total} tokens，{seconds} 秒")
    _atomic(CACHE_DIR / "intro_failures.json", failed)
    log(f"  资源介绍结束：成功 {n} 项，失败 {sum(len(x) for x in failed)} 项，用时 {(time.perf_counter() - started) / 60:.1f} 分钟；"
        f"累计 {meta['usage'].get('calls', 0)} 次调用，{meta['usage'].get('input_tokens', 0) + meta['usage'].get('output_tokens', 0)} tokens")
    return {"pending": len(missing), "processed": n, "failed": sum(len(x) for x in failed)}


# ---------- 预览页 ----------

def preview(log=print):
    intros = json.loads(INTROS.read_text()) if INTROS.exists() else {}
    meta = json.loads(META.read_text()) if META.exists() else {"resources": {}}
    issues_of = {k: v.get("review_issues") or [] for k, v in meta.get("resources", {}).items()}
    esc = lambda s: html.escape(str(s), quote=True)
    items = sorted(intros.items(), key=lambda kv: (kv[1]["state"] == "done", not kv[1]["flags"]))
    rows = []
    for k, v in reversed(items):
        tags = " ".join(f'<span class="flag">{esc(t)}</span>' for t in v["flags"])
        research = "".join(f"<li>{esc(x)}</li>" for x in v["research"])
        body = ("<p class='muted'>资料不足，未生成介绍</p>" if v["state"] != "done" else
                f"<p>{esc(v['intro'])}</p><p><b>覆盖范围</b> {esc(v['coverage']) or '—'}</p>"
                + (f"<ul>{research}</ul>" if research else ""))
        issues = "".join(f"<li>{esc(x)}</li>" for x in issues_of.get(k, []))
        rows.append(f"<article><header><span class='muted'>{esc(k[:80])}</span> {tags}</header>"
                    f"<h2>{esc(v['label'] or '（无标题）')}</h2>{body}"
                    + (f"<details><summary>核验意见（修改稿已替换进文案）</summary><ul>{issues}</ul></details>" if issues else "") + "</article>")
    PREVIEW.write_text(
        "<!doctype html><meta charset=utf-8><title>资源中文介绍预览</title>"
        "<style>body{max-width:820px;margin:32px auto;padding:0 16px;font:15px/1.7 system-ui;color:#25313D;background:#F2F1EE}"
        "article{background:#fff;padding:16px 20px;margin:14px 0;border-bottom:1px solid #ddd}"
        "h2{font:600 16px/1.4 Georgia,serif;margin:4px 0 8px}.muted{color:#6b6f73;font-size:13px}"
        "ul{margin:4px 0;padding-left:20px}.flag{background:#fdecef;color:#B7004F;font-size:12px;padding:1px 6px;margin-right:4px}"
        "details{font-size:13px;color:#6b6f73}</style>"
        f"<h1>资源中文介绍预览</h1><p class=muted>共 {len(intros)} 项，带标记或未生成的排在前面。标记：long 超过 220 字；"
        "jargon 含术语。核验意见是审核员挑出的问题，对应修改稿已替换进文案，页面上不另作标记。</p>" + "".join(rows), encoding="utf-8")
    log(f"  预览页：{PREVIEW}（{len(intros)} 项）")
    return len(intros)
