"""两套自动分类：学科领域、数据类型。规则为主，OpenAlex 学科字段兜底。"""

from __future__ import annotations

import config

MIN_SCORE = 3.0
REL_SHARE = 0.35

# 数据集所在仓库对数据类型的提示
REPO_TYPE_HINT = {
    "GitHub": "code", "Codeberg": "code", "GitLab": "code", "Bitbucket": "code",
    "NCBI": "omics", "EBI": "omics", "国家基因组科学数据中心": "omics", "ProteomeXchange": "omics",
    "iProX": "omics", "ArrayExpress": "omics", "MetaboLights": "omics", "Panorama Public": "omics",
    "NCBI GEO": "omics", "NCBI SRA": "omics", "NCBI BioProject": "omics", "NCBI GenBank": "omics",
    "国家基因组科学数据中心 OMIX": "omics", "国家基因组科学数据中心 GSA": "omics",
    "国家基因组科学数据中心 GSA-Human": "omics", "EBI ENA": "omics",
    "OpenNeuro": "medimg", "PhysioNet": "medimg", "BioImage Archive": "medimg",
}


def score(matcher, weak_sets, *texts) -> dict[str, float]:
    """texts 为 (文本, 权重) 序列；同一类别按命中的不同词条计分，弱词权重 0.4。"""
    out: dict[str, float] = {}
    for text, w in texts:
        if not text:
            continue
        seen: dict[str, set] = {}
        for m in matcher.finditer(text):
            cid = m.lastgroup
            if cid:
                seen.setdefault(cid, set()).add((m.group(0).lower(), m.group(0).lower() in weak_sets[cid]))
        for cid, terms in seen.items():
            out[cid] = out.get(cid, 0.0) + w * sum(config.WEIGHT if is_weak else 1.0 for _t, is_weak in terms)
    return out


def pick(scores: dict[str, float], k: int = 2) -> list[str]:
    if not scores:
        return []
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    top = ranked[0][1]
    return [cid for cid, s in ranked if s >= MIN_SCORE and s >= REL_SHARE * top][:k]


def from_openalex_field(topics: list[dict]) -> str | None:
    for t in topics or []:
        sub = (t.get("subfield") or "").lower()
        if sub in config.OPENALEX_SUBFIELD_MAP:
            return config.OPENALEX_SUBFIELD_MAP[sub]
        fld = (t.get("field") or "").lower()
        if fld in config.OPENALEX_FIELD_MAP:
            return config.OPENALEX_FIELD_MAP[fld]
    return None


def classify(title: str, keywords: list[str], abstract: str, statement: str, topics: list[dict],
             repos: list[str]) -> tuple[list[str], list[str]]:
    kw = " ; ".join(keywords or [])
    kwext = kw + " ; " + " ; ".join(t.get("name") or "" for t in (topics or []))
    disc = pick(score(config.MATCH_DISC, config.WEAK_DISC, (title, 3.0), (kwext, 2.0), (abstract, 1.0)))
    if not disc:
        fb = from_openalex_field(topics)
        disc = [fb] if fb else ["other"]

    tscore = score(config.MATCH_TYPE, config.WEAK_TYPE, (title, 3.0), (kw, 2.0), (abstract, 1.0), (statement, 1.0))
    for r in set(repos or []):
        hint = REPO_TYPE_HINT.get(r)
        if hint:
            tscore[hint] = tscore.get(hint, 0.0) + 2.0
    dtype = pick(tscore) or ["other"]
    return disc, dtype
