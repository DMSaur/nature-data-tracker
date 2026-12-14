"""从 JATS 全文 XML 中抽取数据可用性声明与数据集链接。

全文有两种排版（有 back / 无 back），两种都处理。数据集链接的来源优先级：
超链接 > 正文里的网址和 DOI > 被引用的参考文献里的 DOI/网址 > 常见数据库编号。
"""

from __future__ import annotations

import re
from urllib.parse import urlparse

from lxml import etree

import config

XL = "{http://www.w3.org/1999/xlink}href"
PARSER = etree.XMLParser(recover=True, resolve_entities=False, load_dtd=False, no_network=True,
                         huge_tree=True)
URL_RX = re.compile(r"https?://[A-Za-z0-9.\-]+(?::\d+)?(?:/[^\s<>\"'\]\[{}():]*)?", re.I)
DOI_RX = re.compile(r"\b10\.\d{4,9}/[^\s<>\"'\]\[{}():]+", re.I)
TRAIL = ".,;:"
DOI_URL = re.compile(r"^https?://(?:dx\.)?doi\.org/(.+)$", re.I)
# DOI 后面粘着的下一个词（原文里没有空格）
DOI_TAIL_JUNK = re.compile(
    r"\.(the|and|or|for|from|with|within|http|https|www|com|org|net|table|tables|figure|fig|figs|et|al|"
    r"was|is|are|in|on|at|to|by|of|as|see|also|available|accessed|downloaded|data|all)(\..*)?$", re.I)
# 未知域名下的链接，只有上下文在谈数据时才算数据集（否则多半是帮助页、词表页、版权页）
DATA_CUE = re.compile(
    r"\b(data|datas?ets?|database|databases|download|downloads|available|availability|repository|"
    r"repositories|archive|archived|record|records|file|files|ftp|accession|accessions|deposited|"
    r"stored|hosted|portal|catalog|catalogue|collection)\b", re.I)
# Identifiers.org 路径里的数据库名 → 仓库名
IDENTIFIERS_DB = [
    ("sra", "NCBI SRA"), ("bioproject", "NCBI BioProject"), ("biosample", "NCBI BioSample"), ("gds", "NCBI GEO"),
    ("geo", "NCBI GEO"), ("gca", "NCBI GenBank"), ("gcf", "NCBI GenBank"), ("assembly", "NCBI GenBank"),
    ("insdc", "NCBI GenBank"), ("nucleotide", "NCBI GenBank"), ("protein", "NCBI Protein"), ("gene", "NCBI Gene"),
    ("taxonomy", "NCBI Taxonomy"), ("pmc", None), ("pubmed", None), ("ncbi", "NCBI"),
    ("arrayexpress", "ArrayExpress"), ("pride", "ProteomeXchange"), ("embl", "EBI ENA"), ("ena", "EBI ENA"),
    ("ega", "EGA"), ("biostudies", "EBI"), ("bioimage", "BioImage Archive"), ("ebi", "EBI"), ("pdb", "PDB"),
    ("uniprot", "UniProt"), ("ddbj", "DDBJ"), ("metabolights", "MetaboLights"), ("biomodels", "BioModels"),
    ("omix", "国家基因组科学数据中心 OMIX"),
]
NCBI_PATH = [
    ("/geo/", "NCBI GEO"), ("/gds/", "NCBI GEO"), ("/sra", "NCBI SRA"), ("/bioproject", "NCBI BioProject"),
    ("/biosample", "NCBI BioSample"), ("/datasets/genome", "NCBI GenBank"), ("/nuccore", "NCBI GenBank"),
    ("/genbank", "NCBI GenBank"), ("/assembly", "NCBI GenBank"), ("/projects/gap", "dbGaP"),
    ("/pmc", None), ("/pubmed", None), ("/mesh", None), ("/books", None),
    ("/taxonomy", "NCBI Taxonomy"), ("/gene", "NCBI Gene"), ("/protein", "NCBI Protein"),
]
EBI_PATH = [
    ("/pdbe", "PDB"), ("/emdb", "EMDB（电镜数据库）"), ("/ena", "EBI ENA"), ("/eva", "EBI ENA"),
    ("/arrayexpress", "ArrayExpress"), ("/bioimages", "BioImage Archive"), ("/pride", "ProteomeXchange"),
    ("/metabolights", "MetaboLights"), ("/biostudies", "EBI BioStudies"), ("/chembl", "ChEMBL"),
    ("/interpro", "InterPro"), ("/uniprot", "UniProt"), ("/pfam", "InterPro"),
]


def _txt(el) -> str:
    if el is None:
        return ""
    # 相邻元素之间补空格，避免网址/DOI 与后一个词粘在一起
    return " ".join(" ".join(t.strip() for t in el.itertext()).split())
SECTION_DATA = re.compile(
    r"^(data records?|data citations?|usage notes|data availability.*|availability of data.*|"
    r"datasets?|data sources?|the data|accession numbers?|data descriptor|data and materials.*|"
    r"accessing the data.*|data archiv.*|data deposition.*|records?)$", re.I)
SECTION_CODE = re.compile(r"^(code availability.*|software availability.*|codes?|code and software.*|custom code.*)$", re.I)
ACCESSION = [(re.compile(rx), repo, tmpl) for rx, repo, tmpl in config.ACCESSION_PATTERNS]


def _txt(el) -> str:
    if el is None:
        return ""
    return " ".join("".join(el.itertext()).split())


def _body_text(el) -> str:
    ps = [_txt(p) for p in el.iter("p")]
    return " ".join(p for p in ps if p).strip()


def _local(el) -> str:
    return etree.QName(el).localname if isinstance(el.tag, str) else ""


def normalize(kind: str, raw: str):
    """返回 (ident, kind, url, repo)。doi.org 链接与 doi: 前缀统一成裸 DOI。"""
    raw = (raw or "").strip().rstrip(TRAIL)
    if kind == "url":
        m = DOI_URL.match(raw)
        if m:
            kind, raw = "doi", m.group(1)
        elif raw.lower().startswith("doi:"):
            kind, raw = "doi", raw[4:]
    if kind == "doi":
        doi = raw.lower().rstrip(TRAIL)
        doi = DOI_TAIL_JUNK.sub("", doi)
        if not re.match(r"^10\.\d{4,9}/\S+$", doi):
            return "", kind, "", None
        return doi, "doi", f"https://doi.org/{doi}", config.repo_for_doi(doi)
    if not raw.lower().startswith(("http://", "https://")):
        return "", kind, "", None
    u = urlparse(raw)
    host = (u.hostname or "").lower()
    path = u.path.lower()
    if any(part in (host + path) for part in config.BLOCK_URL_PARTS):
        return "", kind, "", None
    repo = config.repo_for_host(host)
    if "identifiers.org" in host:
        dbpart = u.path.strip("/").split(":", 1)[0].lower()
        repo = "Identifiers.org"
        for frag, name in IDENTIFIERS_DB:
            if frag in dbpart:
                repo = name
                break
    elif host.endswith("ncbi.nlm.nih.gov"):
        repo = "NCBI"
        for frag, name in NCBI_PATH:
            if frag in path:
                repo = name
                break
    elif host.endswith("ebi.ac.uk"):
        repo = "EBI"
        for frag, name in EBI_PATH:
            if frag in path:
                repo = name
                break
    if repo is None:
        return "", kind, "", None
    return raw, "url", raw, repo


def _statement_elements(root):
    """返回 (声明正文, 包含声明的元素列表)。"""
    els = []
    for notes in root.iter("notes"):
        if (notes.get("notes-type") or "").lower() != "data-availability":
            continue
        t = _txt(notes.find("title")).lower()
        if "code" in t or "software" in t:
            continue
        els.append(notes)
    for sec in root.iter("sec"):
        st = (sec.get("sec-type") or "").lower()
        t = _txt(sec.find("title")).lower()
        if "data-availability" in st or t.startswith("data availability") or t.startswith("availability of data"):
            els.append(sec)
    text = ""
    for el in els:
        text = _body_text(el)
        if text:
            break
    return text, els


def _ref_idents(ref):
    out = []
    for el in ref.iter():
        tag = _local(el)
        if tag == "pub-id" and (el.get("pub-id-type") or "").lower() == "doi" and el.text:
            out.append(("doi", el.text.strip()))
        elif tag == "ext-link" and el.get(XL):
            href = el.get(XL).strip()
            out.append(("doi" if el.get("ext-link-type") == "doi" else "url", href))
    text = _txt(ref)
    out += [("doi", m) for m in DOI_RX.findall(text)]
    out += [("url", m) for m in URL_RX.findall(text)]
    return out


def extract(xml: bytes, article_doi: str) -> dict:
    root = etree.fromstring(xml, PARSER)
    statement, stmt_els = _statement_elements(root)
    refs = {r.get("id"): r for r in root.iter("ref") if r.get("id")}
    found: dict[str, dict] = {}
    candidates: list[str] = []

    def add(kind, raw, section, label=None, context="", via="link"):
        ident, kind, url, repo = normalize(kind, raw)
        if not ident:
            return
        if kind == "doi":
            if ident == article_doi or config.doi_is_publisher(ident):
                return
            if repo is None:
                # 声明或数据章节里以链接形式出现的未知 DOI，上下文在谈数据时多半是机构仓库里的数据集；
                # 来自参考文献的只登记为候选，交给 OpenAlex 核验。
                if via == "link" and ((label and DATA_CUE.search(label)) or DATA_CUE.search(context)):
                    repo, conf = "其他数据仓库", "med"
                else:
                    if ident not in candidates:
                        candidates.append(ident)
                    return
            else:
                conf = "high"
        else:
            host = (urlparse(ident).hostname or "").lower()
            if config.host_is_blocked(host):
                return
            if repo is None:
                repo = host[4:] if host.startswith("www.") else host
                conf = "med" if (label and DATA_CUE.search(label)) or DATA_CUE.search(context) else "low"
            else:
                conf = "high"
        prev = found.get(ident)
        ds = prev or {"ident": ident, "kind": kind, "repo": repo, "label": None, "url": url,
                      "source": "fulltext", "section": section, "conf": conf}
        if label and not ds["label"] and not label.lower().startswith(("http", "doi:", "10.")):
            ds["label"] = label[:200]
        rank = {"high": 3, "med": 2, "low": 1}
        if rank[conf] > rank[ds["conf"]]:
            ds["conf"] = conf
            ds["repo"] = repo
        if prev is None:
            found[ident] = ds

    sections = []
    for sec in root.iter("sec"):
        t = _txt(sec.find("title"))
        if SECTION_DATA.match(t):
            sections.append(("data", sec))
        elif SECTION_CODE.match(t):
            sections.append(("code", sec))
    for el in stmt_els:
        sections.append(("statement", el))

    for name, el in sections:
        for e in el.iter():
            tag = _local(e)
            if tag == "ext-link" and e.get(XL):
                add("doi" if e.get("ext-link-type") == "doi" else "url", e.get(XL), name, _txt(e), _txt(e.getparent()))
            elif tag == "uri" and e.get(XL):
                add("url", e.get(XL), name, _txt(e), _txt(e.getparent()))
            elif tag == "xref" and (e.get("ref-type") or "") == "bibr":
                ref = refs.get(e.get("rid") or "")
                if ref is not None:
                    for k, i in _ref_idents(ref):
                        add(k, i, name, via="ref")
        text = _txt(el)
        for m in URL_RX.finditer(text):
            add("url", m.group(0), name, None, text[max(0, m.start() - 90):m.start()])
        for m in DOI_RX.finditer(text):
            add("doi", m.group(0), name, None, text[max(0, m.start() - 90):m.start()])
        if name == "data":
            for rx, repo, tmpl in ACCESSION:
                for m in rx.findall(text):
                    if m in found:
                        continue
                    found[m] = {"ident": m, "kind": "accession", "repo": repo, "label": None,
                                "url": tmpl.format(id=m) if tmpl else "", "source": "fulltext",
                                "section": "data", "conf": "high"}

    datasets = [d for d in found.values() if d["section"] != "code" and d["conf"] != "low"]
    code = [d for d in found.values() if d["section"] == "code"]
    return {
        "statement": " ".join(statement.split())[:1500],
        "datasets": datasets,
        "code": code,
        "candidates": candidates,
    }
