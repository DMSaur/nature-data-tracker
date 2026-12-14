"""项目配置：期刊、数据仓库识别表、两套分类词表。改这里即可调整收录范围与分类。"""

from __future__ import annotations

import re

START_YEAR = 2018
MAILTO = "dimo@nature-data-tracker.local"
USER_AGENT = f"nature-data-tracker/0.1 (personal research; mailto:{MAILTO})"

# 抓取节奏（秒）。接口方普遍要求低频访问。
CROSSREF_DELAY = 1.0
EPMC_DELAY = 0.4
NCBI_DELAY = 0.45
OPENALEX_DELAY = 0.3
NCBI_BATCH = 80
OPENALEX_BUDGET = 300  # 每轮 OpenAlex 请求数上限，超出的留到下一轮

JOURNALS = {
    "nature": {
        "name": "Nature",
        "short": "Nature",
        "issn": "0028-0836",
        "doi_prefixes": ("10.1038/s41586",),
        "epmc_journal": "Nature",
        "default_type": "Article",
    },
    "scidata": {
        "name": "Scientific Data",
        "short": "Sci Data",
        "issn": "2052-4463",
        "doi_prefixes": ("10.1038/s41597", "10.1038/sdata."),
        "epmc_journal": "Scientific Data",
        "default_type": "Data Descriptor",
    },
}

# 更正、撤稿类文章的标题特征
CORRECTION_TITLE = re.compile(
    r"^\s*(author correction|correction to|correction:|corrigendum|erratum|editor'?s note|"
    r"retraction note|retraction|publisher correction|withdrawal note|expression of concern|"
    r"correction of|corrected and republished)",
    re.I,
)

# ---------------------------------------------------------------------------
# 数据仓库识别表
# ---------------------------------------------------------------------------

# DOI 前缀（DataCite / Crossref 注册机构）→ 仓库名
REPO_DOI_PREFIX = {
    "10.5281": "Zenodo",
    "10.6084": "Figshare",
    "10.17632": "Mendeley Data",
    "10.7910": "Dataverse",
    "10.5683": "Dataverse",
    "10.18115": "Dataverse",
    "10.5061": "Dryad",
    "10.18112": "OpenNeuro",
    "10.6019": "BioImage Archive",
    "10.1594": "PANGAEA",
    "10.15468": "GBIF",
    "10.31219": "OSF",
    "10.17605": "OSF",
    "10.25740": "Stanford Digital Repository",
    "10.11888": "国家青藏高原科学数据中心",
    "10.5066": "USGS",
    "10.3886": "ICPSR",
    "10.13026": "PhysioNet",
    "10.7303": "Synapse",
    "10.21227": "IEEE DataPort",
    "10.17882": "SEANOE",
    "10.5255": "UK Data Service",
    "10.17026": "DANS",
    "10.25835": "GFZ Data Services",
    "10.2210": "PDB（蛋白质数据库）",
    "10.57760": "Science Data Bank（科学数据银行）",
    "10.5285": "NERC 环境数据服务中心（英国）",
    "10.17863": "Apollo（剑桥大学仓库）",
    "10.25532": "OPARA（德累斯顿工业大学）",
    "10.63014": "AUB ScholarWorks",
    "10.4225": "ARDC（澳大利亚研究中心）",
    "10.24381": "Zenodo",
}

# 域名片段 → 仓库名（按顺序匹配）
REPO_HOST = [
    ("zenodo.org", "Zenodo"),
    ("figshare.com", "Figshare"),
    ("data.mendeley.com", "Mendeley Data"),
    ("datadryad.org", "Dryad"),
    ("dataverse", "Dataverse"),
    ("openneuro.org", "OpenNeuro"),
    ("bioimagearchive.org", "BioImage Archive"),
    ("pangaea.de", "PANGAEA"),
    ("gbif.org", "GBIF"),
    ("obis.org", "OBIS"),
    ("osf.io", "OSF"),
    ("gnps2.org", "GNPS"),
    ("gnps.ucsd.edu", "GNPS"),
    ("wwpdb.org", "PDB"),
    ("pdbj.org", "PDB"),
    ("pdbe", "PDB"),
    ("rcsb.org", "PDB"),
    ("tpdc.ac.cn", "国家青藏高原科学数据中心"),
    ("sciencebase.gov", "USGS"), ("water.usgs.gov", "USGS"), ("cida.usgs.gov", "USGS"),
    ("eros.usgs.gov", "USGS"), ("earthexplorer.usgs.gov", "USGS"), ("usgs.gov", "USGS"),
    ("icpsr.umich.edu", "ICPSR"),
    ("physionet.org", "PhysioNet"),
    ("synapse.org", "Synapse"),
    ("ieee-dataport.org", "IEEE DataPort"),
    ("seanoe.org", "SEANOE"),
    ("data.aussda.at", "AUSSDA"),
    ("ncbi.nlm.nih.gov", "NCBI"),
    ("identifiers.org", "Identifiers.org"),
    ("ebi.ac.uk", "EBI"),
    ("ddbj.nig.ac.jp", "DDBJ"),
    ("ngdc.cncb.ac.cn", "国家基因组科学数据中心"),
    ("github.com", "GitHub"),
    ("codeberg.org", "Codeberg"),
    ("gitlab.com", "GitLab"),
    ("bitbucket.org", "Bitbucket"),
    ("huggingface.co", "Hugging Face"),
    ("data.humdata.org", "HDX"),
    ("data.worldbank.org", "世界银行"), ("microdata.worldbank.org", "世界银行"),
    ("databank.worldbank.org", "世界银行"), ("datatopics.worldbank.org", "世界银行"),
    ("archives.datapipelines.worldbank.org", "世界银行"), ("datacatalogapi.worldbank.org", "世界银行"),
    ("ourworldindata.org", "Our World in Data"),
    ("kaggle.com", "Kaggle"),
    ("data.europa.eu", "欧盟开放数据"),
    ("data.gov", "Data.gov"),
    ("earthdata.nasa.gov", "NASA Earthdata"),
    ("data.nasa.gov", "NASA"), ("ntrs.nasa.gov", "NASA"), ("podaac.jpl.nasa.gov", "NASA"),
    ("lpdaac.usgs.gov", "NASA Earthdata"), ("nsidc.org", "NSIDC"),
    ("ncei.noaa.gov", "NOAA NCEI"), ("ngdc.noaa.gov", "NOAA NCEI"), ("coast.noaa.gov", "NOAA"),
    ("tidesandcurrents.noaa.gov", "NOAA"), ("aoml.noaa.gov", "NOAA"), ("pmel.noaa.gov", "NOAA"),
    ("fisheries.noaa.gov", "NOAA"), ("star.nesdis.noaa.gov", "NOAA"), ("seaturtle.noaa.gov", "NOAA"),
    ("ecmwf.int", "ECMWF"),
    ("copernicus.eu", "Copernicus"),
    ("earth.esa.int", "ESA"),
    ("geofabrik.de", "Geofabrik"),
    ("gadm.org", "GADM"),
    ("naturalearthdata.com", "Natural Earth"),
    ("sedac.ciesin.columbia.edu", "SEDAC"),
    ("landscan.org", "LandScan"),
    ("bodc.ac.uk", "BODC"),
    ("seadatanet.org", "SeaDataNet"),
    ("cdiac.ornl.gov", "CDIAC"),
    ("daac.ornl.gov", "ORNL DAAC"),
    ("nsidc.org", "NSIDC"),
    ("earthchem.org", "EarthChem"),
    ("marinespecies.org", "WoRMS"),
    ("iprox.org", "iProX"),
    ("panoramaweb.org", "Panorama Public"),
    ("metabolights.org", "MetaboLights"),
    ("metabolomicsworkbench.org", "Metabolomics Workbench"),
    ("biosino.org", "NODE"),
]

# 这些域名下的链接不是数据（论文页、预印本、社交平台等）
BLOCK_HOSTS = (
    "doi.org", "nature.com", "sciencedirect.com", "springer.com", "springernature.com", "wiley.com",
    "onlinelibrary.wiley.com", "tandfonline.com", "sagepub.com", "oup.com", "silverchair-cdn.com",
    "biomedcentral.com", "plos.org", "journals.aps.org", "iopscience.iop.org", "aip.org", "pubs.acs.org",
    "pubs.rsc.org", "cell.com", "elsevier.com", "linkinghub.elsevier.com", "ieee.org", "ieee-dataport.org",
    "acm.org", "arxiv.org", "biorxiv.org", "medrxiv.org", "chemrxiv.org", "researchsquare.com", "ssrn.com",
    "authorea.com", "preprints.org", "pubmed.ncbi.nlm.nih.gov", "europepmc.org", "semanticscholar.org",
    "scholar.google.com", "google.com", "googleapis.com", "twitter.com", "x.com", "facebook.com",
    "instagram.com", "linkedin.com", "youtube.com", "wikipedia.org", "researchgate.net", "academia.edu",
    "mendeley.com", "orcid.org", "crossref.org", "dimensions.ai", "scopus.com", "webofscience.com",
    "clarivate.com", "publons.com", "frontiersin.org", "mdpi.com", "jstage.jst.go.jp", "cambridge.org",
    "uchicago.edu", "annualreviews.org", "jstor.org", "projectmuse.org", "mitpress.mit.edu",
    "degruyter.com", "emerald.com", "siam.org", "ams.org", "zbmath.org", "wellcomeopenresearch.org",
    "f1000research.com", "elife.org", "embopress.org", "rupress.org", "science.org", "aaas.org",
    "pnas.org", "royalsocietypublishing.org", "royalsociety.org", "cellpress.com", "academic.oup.com",
    "link.springer.com",
)

# 网址里出现这些片段时不是数据集（许可协议、版权页、社交平台、百科）
BLOCK_URL_PARTS = (
    "creativecommons.org", "creativecommons", "openstreetmap.org/copyright", "/copyright", "/license",
    "/licenses/", "twitter.com", "x.com", "facebook.com", "orcid.org", "wikipedia.org", "rs.tdwg.org",
    "kos.lifewatch.eu", "/privacy", "/terms", "/help", "wordpress.com", "blogspot.com", "wiki.openstreetmap.org",
    "/news", "/speech", "/speeches", "/blog", "/press", "/events", "/about", "/video", "/videos", "/multimedia",
)

# 这些 DOI 前缀是期刊论文或预印本，不是数据集
PUBLISHER_DOI_PREFIXES = (
    "10.1038/", "10.1039/", "10.1016/", "10.1021/", "10.1073/", "10.1093/", "10.1101/", "10.48550/",
    "10.3390/", "10.1371/", "10.1186/", "10.3389/", "10.1002/", "10.1007/", "10.7554/", "10.1088/",
    "10.1098/", "10.1111/", "10.1145/", "10.1103/", "10.1109/", "10.1134/", "10.1063/", "10.1029/",
    "10.1057/", "10.1162/", "10.1097/", "10.1210/", "10.1172/", "10.7326/", "10.1056/", "10.21203/",
    "10.22541/", "10.26434/", "10.36227/", "10.31223/", "10.1091/", "10.1086/", "10.1049/", "10.1042/",
    "10.1534/", "10.1242/", "10.1044/", "10.1017/", "10.1353/", "10.1080/", "10.1155/", "10.1159/",
    "10.1158/", "10.1161/", "10.1177/", "10.1182/",
)

# 数据库编号模式：(正则, 仓库名, 链接模板)
ACCESSION_PATTERNS = [
    (r"\bGSE\d{3,7}\b", "NCBI GEO", "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc={id}"),
    (r"\bPRJ(?:NA|EB|DB)\d{3,7}\b", "NCBI BioProject", "https://www.ncbi.nlm.nih.gov/bioproject/{id}"),
    (r"\bGC[AF]_\d+\.\d+\b", "NCBI GenBank", "https://www.ncbi.nlm.nih.gov/datasets/genome/{id}"),
    (r"\bSR[PRXS]\d{4,8}\b", "NCBI SRA", "https://identifiers.org/ncbi/insdc.sra:{id}"),
    (r"\bE[PR][PRX]\d{4,8}\b", "EBI ENA", "https://www.ebi.ac.uk/ena/browser/view/{id}"),
    (r"\bPXD\d{5,7}\b", "ProteomeXchange", "https://www.ebi.ac.uk/pride/archive/projects/{id}"),
    (r"\bRPXD\d{4,7}\b", "Panorama Public", "https://panoramaweb.org/{id}.url"),
    (r"\bIPX\d{6,8}\b", "iProX", "https://www.iprox.org/page/project.html?id={id}"),
    (r"\bE-MTAB-\d{2,6}\b", "ArrayExpress", "https://www.ebi.ac.uk/biostudies/arrayexpress/studies/{id}"),
    (r"\bMTBLS\d{2,5}\b", "MetaboLights", "https://www.ebi.ac.uk/metabolights/{id}"),
    (r"\bMSV\d{6,9}\b", "Metabolomics Workbench",
     "https://www.metabolomicsworkbench.org/data/DRCCMetadata.php?Mode=Study&StudyID={id}"),
    (r"\bOMIX\d{4,6}\b", "国家基因组科学数据中心 OMIX", "https://ngdc.cncb.ac.cn/omix/release/{id}"),
    (r"\bCRA\d{5,7}\b", "国家基因组科学数据中心 GSA", "https://ngdc.cncb.ac.cn/gsa/browse/{id}"),
    (r"\bHRA\d{5,7}\b", "国家基因组科学数据中心 GSA-Human", "https://ngdc.cncb.ac.cn/gsa-human/browse/{id}"),
    (r"\bOEP\d{5,7}\b", "NODE", "https://www.biosino.org/opep/search?searchTerm={id}"),
]


# 2018 年 3 月以前 Nature 研究文章用的是旧式 DOI（10.1038/nature 加数字），之后才改为 s41586
NATURE_LEGACY_DOI = re.compile(r"^10\.1038/nature\d+$")


def journal_for_doi(doi: str):
    d = (doi or "").lower().strip()
    if NATURE_LEGACY_DOI.match(d):
        return "nature"
    for key, j in JOURNALS.items():
        for p in j["doi_prefixes"]:
            if d.startswith(p):
                return key
    return None


def repo_for_doi(doi: str):
    prefix = (doi or "").lower().split("/", 1)[0]
    return REPO_DOI_PREFIX.get(prefix)


def repo_for_host(host: str):
    h = (host or "").lower()
    for frag, name in REPO_HOST:
        if frag in h:
            return name
    return None


def repo_for_url(url: str):
    from urllib.parse import urlparse

    return repo_for_host(urlparse(url).hostname or "")


def host_is_blocked(host: str) -> bool:
    h = (host or "").lower()
    return any(b in h for b in BLOCK_HOSTS)


def doi_is_publisher(doi: str) -> bool:
    return (doi or "").lower().startswith(PUBLISHER_DOI_PREFIXES)


# ---------------------------------------------------------------------------
# 分类词表
# ---------------------------------------------------------------------------
# 每个类别三段词表，匹配不区分大小写：
#   stems  以该词干开头的词（econom → economy, economic…），计 1 分
#   exact  整词或短语，计 1 分
#   weak   区分度较低的词，计 0.4 分
# 短词干（tax、star、gene、code）容易误伤别的领域，一律放 exact。

DISCIPLINES = [
    {
        "id": "econ", "name": "经济与商业",
        "stems": ["econom", "market", "firm", "income", "wage", "financ", "bank", "taxation", "consumer",
                  "investment", "investor", "business", "industr", "employment", "unemploy", "labour",
                  "exporter", "importer", "tariff", "monetary", "fiscal", "wealth", "pension", "insurance",
                  "loan", "revenue", "monopol", "auction", "procurement", "entrepreneur", "gdp",
                  "credit card", "stock market", "supply chain"],
        "exact": ["firms", "labor", "labor force", "labor market", "trade", "trades", "trading",
                  "free trade", "trade policy", "trade flows", "markets", "prices", "banks", "taxes",
                  "export", "exports", "exported", "import", "imports", "imported", "debt", "capital",
                  "profit", "profits", "welfare", "inequality"],
        "weak": ["cost", "costs", "price", "demand", "supply", "productivity", "policy"],
    },
    {
        "id": "social", "name": "社会与人口",
        "stems": ["population", "demograph", "migrat", "immigra", "emigra", "education", "school",
                  "poverty", "gender", "crimin", "urban", "rural", "housing", "household", "social",
                  "commut", "wellbeing", "well-being", "happiness", "election", "voting", "politici",
                  "politic", "polic", "conflict", "refugee", "religio", "languag", "twitter",
                  "ethnic", "racism", "discriminat", "municipal", "neighbourhood", "neighborhood",
                  "settlement", "public opinion", "misinformation", "inequality", "census", "literacy",
                  "student", "voter", "protest", "corruption", "governance", "segregat", "gentrification",
                  "urbanization", "urbanisation", "tourism", "crowdsourc", "volunteer"],
        "exact": ["war", "wars", "cities", "city", "trust", "vote", "votes", "education", "schools",
                  "religion", "languages", "migration", "migrants", "immigrants", "refugees", "urban",
                  "rural", "housing", "households", "populations", "demography", "fertility", "mortality",
                  "families", "women", "men", "gender", "crime", "crimes", "poverty", "inequality",
                  "policies", "policy", "politics", "elections", "internet", "societal", "society",
                  "community", "communities"],
        "weak": ["human", "humans", "people", "country", "countries"],
    },
    {
        "id": "climate", "name": "气候与环境",
        "stems": ["climate", "climat", "precipitat", "rainfall", "emission", "carbon", "greenhouse",
                  "warming", "pollut", "air quality", "drought", "flood", "extreme weather", "heatwave",
                  "heat wave", "sea level", "sea-level", "hydrolog", "water quality", "atmospher", "aerosol",
                  "ozone", "methane", "wildfire", "burned area", "deforest", "land cover", "land use",
                  "land-use", "weather", "monsoon", "cyclone", "hurricane", "evapotranspiration", "runoff",
                  "soil moisture", "sustainab", "acidification", "eutrophication", "desertification",
                  "wind speed", "heat stress", "environment", "co2"],
        "exact": ["fire", "fires", "pollution", "emissions", "warming", "drought", "droughts", "floods",
                  "weather", "climate", "rain", "snow", "ice", "environmental", "carbon", "temperature",
                  "storm", "storms", "smoke"],
        "weak": ["season", "seasonal", "risk", "change", "impact"],
    },
    {
        "id": "eco", "name": "生态与生物",
        "stems": ["ecolog", "ecosystem", "biodivers", "species", "habitat", "conservation", "wildlife",
                  "forest", "tree", "plant", "bird", "fish", "fisheries", "mammal", "insect", "pollinator",
                  "beetle", "coral", "reef", "plankton", "predator", "herbivor", "carniv", "invasive",
                  "extinct", "endanger", "trophic", "vegetation", "grassland", "wetland", "mangrove",
                  "seagrass", "kelp", "amphibian", "reptile", "phenolog", "nest", "benthic", "megafauna",
                  "primat", "camera trap", "animal", "parasit", "fungi", "fungal", "mushroom", "lichen",
                  "moss", "fern", "biogeograph", "population dynamics", "metapopulation", "home range",
                  "biomass", "freshwater", "species richness", "phylogen", "breeding", "spawning",
                  "cetacean", "whale", "dolphin", "shark", "turtle", "penguin", "rodent", "butterfl",
                  "spider", "nematode", "earthworm", "zooplankton", "phytoplankton", "diatom", "algae"],
        "exact": ["trees", "plants", "birds", "fishes", "mammals", "insects", "animals", "bee", "bees",
                  "forests", "corals", "ecology", "ecological", "biodiversity", "conservation",
                  "amphibians", "reptiles", "nests", "wildlife", "marine", "predator", "predators", "prey",
                  "parasite", "parasites", "forest", "reef", "reefs", "mangrove", "wetland", "wetlands",
                  "grassland", "grasslands", "meadow", "savanna", "steppe", "tundra", "rainforest",
                  "riparian", "estuary", "seagrass", "bat", "bats", "moth", "moths"],
        "weak": [],
    },
    {
        "id": "health", "name": "健康与医学",
        "stems": ["patient", "disease", "cancer", "tumor", "tumour", "carcinoma", "clinical", "clinic",
                  "health", "hospital", "epidemi", "covid", "sars-cov-2", "virus", "viral", "infection",
                  "mental", "psychiatr", "depress", "anxiety", "suicide", "drug", "therap", "treatment",
                  "diagnos", "mortal", "morbid", "surgery", "surgical", "nutrition", "obes", "diabet",
                  "cardiovascular", "stroke", "alzheimer", "dementia", "parkinson", "disorder", "symptom",
                  "vaccin", "antibody", "immun", "pathogen", "bacteri", "antimicrobial", "antibiotic",
                  "pharmac", "cohort", "biobank", "smoking", "alcohol", "pregnan", "infant", "adolescent",
                  "aging", "ageing", "disability", "sleep", "pain", "blood", "serum", "biomarker",
                  "prognos", "hiv", "tuberculosis", "malaria", "dengue", "influenza", "respirat", "asthma",
                  "chronic", "fracture", "renal", "kidney", "liver", "lung", "lesion", "public health",
                  "zika", "ebola", "hepatitis", "metastas", "chemotherap", "hospitaliz",
                  "emergency department", "mortality", "morbidity", "vaccination", "maternal", "neonatal",
                  "pediatric", "paediatric", "randomized", "randomised", "placebo", "opioid",
                  "antidepress", "obesity"],
        "exact": ["trial", "trials", "death", "deaths", "disease", "diseases", "patients", "cancers",
                  "covid-19", "hiv", "heart", "infections", "fever", "cancer", "tumor", "tumour", "obesity",
                  "pandemic"],
        "weak": ["child", "children", "adult", "adults", "risk"],
    },
    {
        "id": "omics", "name": "基因组与组学",
        "stems": ["genome", "genomic", "transcriptom", "proteom", "metabolom", "metagenom", "microbiom",
                  "single-cell", "scrna", "rna-seq", "gene expression", "snp", "gwas", "genetic", "locus",
                  "genotyp", "phenotyp", "crispr", "epigen", "methylation", "chromatin", "isoform",
                  "alphafold", "glycan", "lipidom", "interactom", "eqtl", "cell atlas", "cell-type",
                  "stem cell", "organoid", "single-nucleus", "atac", "chip-seq", "histone", "omic",
                  "plasmid", "clonal", "phylodynam", "molecular biology", "regulatory network",
                  "metabolic network", "16s", "amplicon", "rrna", "mitochondri", "chloroplast", "ortholog",
                  "paralog", "haplotyp", "allele frequency", "population genetic", "fasta", "fastq",
                  "genbank", "blast", "kegg", "gene ontology", "differential expression", "exon", "intron",
                  "protein-coding", "non-coding", "ncrna", "mirna", "lncrna", "sirna", "pcr", "sequencing",
                  "contig", "scaffold", "splicing", "peptide", "nucleotide", "metabolite", "phosphorylation",
                  "nucleosome", "telomere", "recombination", "dna repair", "apoptosis", "knock-out",
                  "knockout", "knockdown", "transgenic", "mutant", "chromosome"],
        "exact": ["gene", "genes", "dna", "rna", "genome", "genomes", "proteome", "proteomes",
                  "transcriptome", "transcriptomes", "genotypes", "variant", "variants", "mutations",
                  "reads", "proteins", "peptides", "metagenome", "metagenomes", "microbiome",
                  "microbiomes", "exome", "16s", "chromosomes", "allele", "alleles"],
        "weak": ["cell", "cells", "protein", "sample", "samples", "sequence", "sequences"],
    },
    {
        "id": "neuro", "name": "神经与心理",
        "stems": ["neuro", "brain", "cortic", "cortex", "cortical", "neuron", "fmri", "eeg", "hippocamp",
                  "synap", "dopamin", "cognit", "percept", "emotion", "decision-making", "decision making",
                  "psycholog", "behavioral", "behavioural", "reaction time", "psychophysic", "speech",
                  "retina", "optic", "visual cortex", "connectom", "neuroimaging", "brain imaging",
                  "autism", "adhd", "schizophrenia", "eye-tracking", "eye tracking", "gaze", "pupil",
                  "somatosensory", "auditory", "olfactor", "psychiatric", "neurological",
                  "electrophysiology", "calcium imaging", "two-photon", "neuropil", "glia", "astrocyte",
                  "microglia", "cerebell", "amygdala", "striatum", "prefrontal", "spiking",
                  "neural activity", "neural response", "neural population", "neural circuit",
                  "neural signal", "neural coding", "neural data", "bilingual", "personality", "creativity",
                  "reasoning", "judgment", "judgement", "anesthesia", "anaesthesia", "seizure", "epilepsy"],
        "exact": ["memory", "emotion", "emotions", "brain", "brains", "neurons", "cognitive", "perception",
                  "decisions", "behavior", "behaviour", "reward", "motivation", "fmri", "eeg", "meg",
                  "sleep", "dreams", "coma", "seizure", "epilepsy"],
        "weak": ["attention", "memory", "participant", "participants", "subject", "subjects", "task",
                  "response", "responses", "learning", "motor"],
    },
    {
        "id": "earth", "name": "地球与海洋",
        "stems": ["geolog", "earthquake", "seismic", "seismolog", "volcan", "tectonic", "oceanograph",
                  "seafloor", "bathymetr", "glacier", "ice sheet", "ice shelf", "sea ice", "arctic",
                  "antarctic", "greenland", "permafrost", "remote sensing", "satellite", "landsat", "modis",
                  "geospatial", "digital elevation", "terrain", "topograph", "soil", "sediment",
                  "groundwater", "aquifer", "watershed", "streamflow", "rock", "mineralog", "geochem",
                  "geophys", "magma", "mantle", "crust", "erosion", "landslide", "gravity", "magnetic field",
                  "tide", "tsunami", "cryospher", "snow", "weathering", "paleoclimate", "ice core",
                  "tree ring", "geochronolog", "zircon", "meteorite", "lidar", "insar", "drone",
                  "photogrammetr", "coastal", "estuar", "river delta", "submarine", "hydrotherm",
                  "seamount", "mountain", "valley", "basin", "canyon", "dune", "loess", "karst", "cave",
                  "tundra", "taiga", "boreal", "salinity", "ocean colour", "ocean color", "sea surface",
                  "upwelling", "geomorpholog", "geoscience", "earth science", "earth observation",
                  "earth system", "geodesy", "geodetic", "subduction", "orogen", "lithosphere",
                  "aftershock", "epicenter", "epicentre", "seismogram", "sedimentolog", "stratigraph",
                  "paleontolog", "fossil", "paleoecolog", "abyssal", "pelagic"],
        "exact": ["sea", "seas", "ocean", "oceans", "lake", "lakes", "river", "rivers", "soil", "soils",
                  "rock", "rocks", "sand", "mountain", "mountains", "earthquake", "earthquakes",
                  "volcano", "volcanoes", "tide", "tides", "waves", "coast", "coastal", "terrain",
                  "currents", "glacier", "glaciers", "ice", "sentinel-1", "sentinel-2"],
        "weak": ["water", "surface", "field", "site", "area"],
    },
    {
        "id": "materials", "name": "材料与化学",
        "stems": ["material", "crystal", "batter", "cataly", "catalys", "polymer", "nanoparticle",
                  "nanotube", "graphene", "alloy", "steel", "semiconductor", "synthesis", "synthesize",
                  "chemical", "chemistry", "thin film", "perovskite", "metal", "oxide", "ceramic",
                  "composite", "coating", "corros", "photonic", "laser", "plasmon", "quantum dot",
                  "organometallic", "porous", "zeolite", "hydrogel", "colloid", "surfactant", "electrode",
                  "electrolyte", "supercapacitor", "fuel cell", "thermoelectric", "piezo", "ferroelectric",
                  "superconduct", "spintronic", "wafer", "transistor", "adsorption", "electrochem",
                  "catalyst", "nanostructur", "heterostructure", "bandgap", "band gap", "photoluminesc",
                  "electroluminesc", "raman", "ftir", "doping", "doped", "dopant", "lattice",
                  "self-assembly", "supramolecular", "chromophore", "photochem", "photocatal", "oligomer",
                  "monomer", "resin", "epoxy", "cement", "concrete", "glass", "copolymer", "elastomer",
                  "nanomaterial", "nanocrystal", "nanowire", "fullerene", "silicon", "silica", "sol-gel",
                  "sputtering", "epitax", "single crystal", "sintering", "calcination", "annealing",
                  "porosity", "tensile", "stiffness", "thermal conductivity", "dielectric",
                  "magnetoresistance", "multiferroic", "metallic glass", "liquid crystal", "nanoporous",
                  "coordination polymer", "polymerization", "crosslink", "block copolymer", "dendrimer",
                  "emulsion", "micelle", "aerogel", "molecular", "molecule"],
        "exact": ["metal", "metals", "alloys", "crystals", "polymers", "catalysts", "surfaces",
                  "electrodes", "electrolytes", "ceramics", "oxides", "nanoparticles", "materials",
                  "raman", "ftir", "nmr", "xrd", "xps", "tem", "sem", "afm", "cvd", "ald", "molecule",
                  "molecules"],
        "weak": ["surface", "structure", "properties", "phase", "particles"],
    },
    {
        "id": "physics", "name": "物理与天文",
        "stems": ["astronom", "astrophys", "astrochem", "stellar", "galax", "exoplanet", "planet",
                  "cosmolog", "cosmic", "universe", "black hole", "neutron star", "pulsar", "quasar",
                  "supernova", "dark matter", "dark energy", "gravitational", "quantum", "qubit",
                  "particle", "photon", "plasma", "accelerator", "collider", "higgs", "boson", "fermion",
                  "entangle", "atomic", "condensed matter", "fluid dynamics", "turbulen",
                  "statistical mechan", "relativ", "neutrino", "muon", "nuclear", "telescope",
                  "observatory", "spectroscop", "x-ray", "neutron", "synchrotron", "luminesc",
                  "topological", "wavefunction", "wave function", "hamiltonian", "field theory",
                  "string theory", "entanglement", "decoherence", "superposition", "quantum computing",
                  "quantum information", "quantum optics", "atomic clock", "ion trap", "rydberg",
                  "interferomet", "waveguide", "metamaterial", "phonon", "exciton", "polariton",
                  "magnon", "skyrmion", "weyl", "dirac", "majorana", "topological insulator",
                  "superfluid", "bose-einstein", "strongly correlated", "many-body",
                  "density functional", "ab initio", "first-principles", "gravitational wave",
                  "relativity", "particle physics", "high-energy physics", "quantum mechanics",
                  "quantum field", "standard model", "quark", "gluon", "cern", "lhc", "femtosecond",
                  "attosecond", "cold atom", "optical lattice", "hawking", "event horizon",
                  "white dwarf", "red giant", "protostar", "interstellar", "galactic", "milky way",
                  "cosmic microwave", "redshift", "magnetar", "fast radio burst", "gravitational lensing",
                  "light curve", "accretion", "star formation", "star cluster", "galaxy cluster",
                  "large-scale structure", "baryon", "reionization", "protoplanetary"],
        "exact": ["star", "stars", "galaxies", "planets", "quantum", "photons", "atoms", "spins",
                  "lattices", "nuclei", "nucleus", "relativity", "mechanics", "electrodynamics",
                  "thermodynamics", "optics", "acoustics", "magnetism", "isotope", "isotopes", "neutron",
                  "protons", "electrons", "positron", "neutrinos", "quarks", "gluon", "dft", "cmb",
                  "plasma"],
        "weak": ["energy", "field", "light", "wave", "waves", "mass", "spin"],
    },
    {
        "id": "computing", "name": "计算与工程",
        "stems": ["algorithm", "machine learning", "deep learning", "neural network",
                  "artificial intelligence", "llm", "large language", "computer vision", "software",
                  "benchmark", "robot", "robotic", "iot", "wireless", "signal processing",
                  "image processing", "computational", "high-performance", "digital twin",
                  "open-source", "open source", "toolbox", "toolkit", "circuit", "chip", "fpga",
                  "embedded", "cyber", "human-computer", "speech recognition", "natural language", "nlp",
                  "text mining", "knowledge graph", "linked data", "ontology", "interoperab", "blockchain",
                  "federated", "edge computing", "cloud computing", "convolutional", "transformer model",
                  "graph neural", "reinforcement learning", "self-supervised", "few-shot", "zero-shot",
                  "transfer learning", "classifier", "clustering", "object detection", "segmentation",
                  "feature extraction", "representation learning", "generative", "gpu", "computing",
                  "programming", "hardware", "firmware", "wearable", "visualization", "visualisation",
                  "interactive", "user interface", "augmented reality", "virtual reality",
                  "neuromorphic", "operating system", "compiler", "runtime", "evaluation metric",
                  "hyperparameter", "training set", "test set", "validation set", "ground truth",
                  "ablation", "python", "pytorch", "tensorflow"],
        "exact": ["ai", "code", "codes", "sensor", "sensors", "algorithm", "algorithms", "computing",
                  "computation", "database", "databases", "machine-learning", "deep-learning",
                  "neural-networks", "gpu", "cpu", "iot", "nlp", "robot", "robots", "circuit", "circuits",
                  "chip", "chips", "python", "matlab", "julia", "cuda", "pytorch", "tensorflow", "keras",
                  "arduino", "fpga", "embedded", "firmware", "hardware", "wearable", "wearables",
                  "smartphone", "smartphones", "app", "apps", "platform", "ontology", "ontologies",
                  "metadata", "classifier", "classifiers"],
        "weak": ["learning", "training", "network", "networks", "computation", "digital", "model",
                  "models", "tool", "tools", "pipeline", "workflow", "framework"],
    },
    {
        "id": "energy", "name": "能源",
        "stems": ["renewable", "photovoltaic", "solar cell", "solar panel", "solar energy",
                  "wind turbine", "wind farm", "offshore wind", "wind power", "wind energy", "power grid",
                  "smart grid", "microgrid", "electricity", "electric vehicle", "electric vehicles",
                  "hydropower", "hydroelectric", "geothermal", "fuel cell", "lithium-ion", "li-ion",
                  "energy storage", "battery storage", "carbon capture", "nuclear fusion",
                  "nuclear fission", "nuclear power", "nuclear energy", "uranium", "fossil fuel",
                  "fossil fuels", "natural gas", "coal-fired", "oil and gas", "petroleum", "shale gas",
                  "shale oil", "crude oil", "biofuel", "bioenergy", "biogas", "biodiesel",
                  "green hydrogen", "hydrogen fuel", "hydrogen storage", "hydrogen production", "hydrogen economy", "electrolyz", "energy transition", "energy policy",
                  "energy market", "electricity market", "energy demand", "electricity demand",
                  "energy consumption", "energy efficiency", "energy-efficient", "clean energy",
                  "tidal energy", "wave energy", "energy generation", "electricity generation",
                  "power generation", "power plant", "power plants", "decarboniz", "decarbonis",
                  "net-zero", "net zero", "carbon-neutral", "electrification",
                  "charging infrastructure", "energy poverty", "energy access", "energy security",
                  "levelized cost", "smart meter", "demand response", "heat pump", "turbine"],
        "exact": ["energy", "electricity", "power", "fuel", "fuels", "coal", "solar", "wind", "hydro",
                  "nuclear", "turbines", "battery", "batteries", "renewables"],
        "weak": [],
    },
    {
        "id": "agri", "name": "农业与食品",
        "stems": ["agricultur", "crop", "livestock", "farm", "irrigat", "fertiliz", "pesticide",
                  "herbicide", "weed", "wheat", "maize", "soybean", "barley", "cotton", "potato", "tomato",
                  "horticultur", "vineyard", "wine", "orchard", "cultivar", "germplasm", "legume",
                  "precision agriculture", "land suitability", "food security", "crop model",
                  "plant breeding", "arable", "pasture", "fodder", "agroecolog", "agroforest",
                  "greenhouse cultivation", "manure", "tillage", "no-till", "cover crop", "intercrop",
                  "crop rotation", "monoculture", "agrobiodivers", "landrace", "transgenic",
                  "genetically modified", "yield gap", "smallholder", "food production", "food system",
                  "food loss", "food waste", "food price", "food supply", "crop production", "cropland",
                  "farmland", "rice paddy", "paddy", "sorghum", "millet", "cassava", "sugarcane",
                  "rapeseed", "canola", "sunflower", "groundnut", "peanut", "lentil", "chickpea",
                  "grape", "banana", "citrus", "coffee", "cocoa", "flax", "hemp", "tobacco", "forage",
                  "silage", "broiler", "duck", "goose", "turkey", "camel", "llama", "alpaca", "yak",
                  "buffalo", "beekeep", "honey", "wool", "shrimp", "prawn", "tilapia", "carp", "catfish",
                  "mussel", "oyster", "feedlot", "rangeland", "swine", "porcine", "bovine", "ovine",
                  "olive"],
        "exact": ["rice", "corn", "farms", "farmers", "food", "foods", "pigs", "seeds", "fertilizer",
                  "fertilizers", "irrigation", "grain", "grains", "tea", "hen", "hens", "olive",
                  "olives", "harvest", "harvested", "harvests"],
        "weak": ["plant", "plants", "growth", "yield", "production", "land"],
    },
]

# OpenAlex 学科字段 → 类别 id（规则判断不出时兜底）
OPENALEX_FIELD_MAP = {
    "economics, econometrics and finance": "econ",
    "business, management and accounting": "econ",
    "decision sciences": "computing",
    "social sciences": "social",
    "arts and humanities": "social",
    "psychology": "neuro",
    "medicine": "health",
    "health professions": "health",
    "dentistry": "health",
    "nursing": "health",
    "veterinary": "agri",
    "biochemistry, genetics and molecular biology": "omics",
    "immunology and microbiology": "health",
    "neuroscience": "neuro",
    "earth and planetary sciences": "earth",
    "environmental science": "climate",
    "energy": "energy",
    "engineering": "computing",
    "computer science": "computing",
    "materials science": "materials",
    "chemical engineering": "materials",
    "chemistry": "materials",
    "physics and astronomy": "physics",
    "mathematics": "computing",
    "pharmacology, toxicology and pharmaceutics": "health",
}

DATA_TYPES = [
    {
        "id": "remote", "name": "遥感与影像",
        "stems": ["remote sensing", "satellite", "landsat", "sentinel-1", "sentinel-2", "modis",
                  "viirs", "imagery", "land cover", "land-cover", "night-time light",
                  "nighttime light", "night light", "aerial", "drone", "unmanned aerial",
                  "thermal imagery", "hyperspectral", "multispectral", "sar image", "radar image",
                  "insar", "lidar", "digital elevation model", "elevation model", "photogrammetr",
                  "orthophoto", "earth observation", "avhrr", "worldview", "quickbird", "ikonos",
                  "ndvi", "leaf area index", "snow cover", "cloud cover", "fire detection",
                  "burned area", "flood map", "crop type", "tree cover", "impervious", "built-up",
                  "land surface temperature", "sea surface temperature", "ocean color", "ocean colour",
                  "altimetr", "gravimetr", "magnetometr", "radiometer", "scatterometer",
                  "spectroradiomet", "spaceborne", "airborne", "astronomical survey", "sky survey",
                  "radio image", "planetary image", "lunar", "image mosaic", "image collection",
                  "image archive", "camera trap", "camera-trap", "telescope"],
        "exact": ["dem", "sar", "image", "images", "imagery", "photo", "photos", "satellites",
                  "satellite", "elevation", "uav", "mars", "moon", "telescope", "observatory"],
        "weak": [],
    },
    {
        "id": "geo", "name": "地图与空间数据",
        "stems": ["gis", "geographic information", "shapefile", "geopackage", "geojson", "geospatial",
                  "georeferenc", "gridded", "grid cell", "raster", "vector data", "polygon",
                  "administrative boundar", "administrative unit", "gazetteer", "road network",
                  "street network", "building footprint", "points of interest", "trajectory",
                  "trajectories", "gps trace", "gps track", "origin-destination", "od matrix",
                  "od flow", "commuting flow", "travel flow", "geocod", "postcode", "postal code",
                  "zip code", "land parcel", "cadastral", "census tract", "census block", "hexagon",
                  "spatial", "land use", "land-use", "zoning", "catchment", "watershed", "mapping",
                  "atlas", "cartogra", "coordinate system", "wgs84", "kriging", "geostatist",
                  "heatmap", "kernel density", "accessibility", "proximity", "travel time", "routing",
                  "walkability", "hazard map", "geological map", "soil map", "fault map", "ecoregion",
                  "biome", "habitat map", "species distribution map", "range map", "protected area",
                  "landscan", "gadm", "natural earth", "openstreetmap", "osm", "geofabrik",
                  "worldpop", "human settlement", "population grid", "population raster",
                  "gridded population", "dasymetric", "population density", "land-use change",
                  "land cover change", "urban footprint", "settlement layer", "basemap", "land mask",
                  "coastline", "hydrography", "river network", "stream network", "drainage network",
                  "slope", "hillshade", "relief", "topography", "bathymetry", "seafloor", "bedrock",
                  "point cloud", "citygml", "city model", "street view", "streetscape", "urban canopy",
                  "vegetation cover", "green space", "greenspace", "mangrove extent", "coral reef map",
                  "reef map", "benthic map", "habitat suitability", "niche model", "protected areas",
                  "conservation area", "indigenous land", "land tenure", "land reform",
                  "land registration", "real estate", "house price", "housing price", "airbnb",
                  "cadastre", "boundar"],
        "exact": ["gis", "grid", "grids", "map", "maps", "spatial", "coordinates", "shapefile",
                  "polygon", "polygons", "trajectory", "trajectories", "gps", "region", "regions",
                  "district", "districts", "county", "counties", "parcel", "parcels"],
        "weak": ["area", "areas", "site", "sites", "zone", "zones"],
    },
    {
        "id": "omics", "name": "基因组与组学",
        "stems": ["genome", "genomic", "sequencing", "transcriptom", "proteom", "metabolom",
                  "metagenom", "microbiom", "single-cell", "scrna", "rna-seq", "gene expression",
                  "genotyp", "snp", "gwas", "crispr", "epigen", "methylation", "chromatin",
                  "cell atlas", "cell-type", "single-nucleus", "atac", "chip-seq", "histone", "omic",
                  "plasmid", "16s", "amplicon", "rrna", "mitochondri", "haplotyp", "allele frequency",
                  "fasta", "fastq", "genbank", "blast", "kegg", "differential expression", "exon",
                  "intron", "protein-coding", "non-coding", "ncrna", "mirna", "lncrna", "sirna", "pcr",
                  "contig", "scaffold", "splicing", "peptide", "nucleotide", "metabolite",
                  "phosphorylation", "nucleosome", "telomere", "recombination", "dna repair",
                  "apoptosis", "knock-out", "knockout", "knockdown", "transgenic", "mutant",
                  "chromosome"],
        "exact": ["gene", "genes", "dna", "rna", "genome", "genomes", "proteome", "proteomes",
                  "transcriptome", "transcriptomes", "genotypes", "variants", "mutations", "reads",
                  "proteins", "peptides", "metagenome", "metagenomes", "microbiome", "microbiomes",
                  "exome", "16s", "chromosomes"],
        "weak": ["cell", "cells", "protein", "sequence", "sequences", "sample", "samples"],
    },
    {
        "id": "medimg", "name": "医学影像与生理信号",
        "stems": ["mri", "fmri", "eeg", "ecg", "ekg", "x-ray", "xray", "ultrasound", "histolog",
                  "histopatholog", "microscop", "electrophysiolog", "wearable", "heart rate",
                  "pet scan", "tomograph", "radiolog", "radiograph", "mammograph", "endoscop",
                  "two-photon", "calcium imaging", "light-sheet", "confocal", "electron microscop",
                  "fluoresc", "bioluminesc", "dti", "dwi", "skin conductance", "pupil",
                  "eye-tracking", "eye tracking", "gaze", "emg", "eog", "physiological",
                  "heart rate variab", "hrv", "blood pressure", "respiration", "electrodermal",
                  "oximetr", "nirs", "fnirs", "photoacoustic", "thermograph", "dermatoscop",
                  "fundus", "retinal", "angiograph", "elastograph", "micrograph", "whole-slide",
                  "slide image", "ct scan"],
        "exact": ["meg", "oct", "sem", "tem", "afm", "scan", "scans", "image", "images", "microscopy",
                  "micrograph", "micrographs"],
        "weak": ["signal", "signals", "recording", "recordings"],
    },
    {
        "id": "survey", "name": "调查与访谈",
        "stems": ["survey", "questionnaire", "interview", "respondent", "census", "polling",
                  "pollster", "self-report", "self-administered", "telephone survey",
                  "online survey", "web survey", "sampling frame", "household survey",
                  "labour force", "labor force", "health survey", "demographic and health", "lsms",
                  "living standards", "pisa", "timss", "piaac", "eurobarometer", "barometer",
                  "world values", "gallup", "pew research", "yougov", "ipsos", "attitude", "perception",
                  "opinion", "interviewer", "fieldwork", "enumerator", "response rate",
                  "nonresponse", "non-response", "likert", "psychometric", "factor analysis",
                  "item response"],
        "exact": ["poll", "polls", "attitudes", "beliefs", "perceptions", "opinions"],
        "weak": ["participants", "respondents", "sample", "sampling"],
    },
    {
        "id": "admin", "name": "行政记录与经济统计",
        "stems": ["administrative", "transaction", "credit card", "customs", "trade flow", "patent",
                  "procurement", "billing", "phone record", "call detail", "cdr", "insurance claim",
                  "electronic health record", "ehr", "medical record", "vital registration",
                  "voter file", "voter roll", "payroll", "social security", "firm-level",
                  "business register", "invoice", "loan-level", "mortgage", "property tax",
                  "land registry", "price index", "statistical office", "national accounts",
                  "unemployment rate", "official statistics", "register-based", "tax record", "vat",
                  "firm registry", "bank account", "credit record", "utility bill", "transit record",
                  "ridership", "mobile phone"],
        "exact": ["patents", "patent", "customs", "transactions", "claims", "imports", "exports",
                  "payrolls", "mortgages", "registry", "registries", "register"],
        "weak": ["record", "records", "official"],
    },
    {
        "id": "panel", "name": "时间序列与面板",
        "stems": ["time series", "time-series", "longitudinal", "panel data", "historical",
                  "reanalysis", "observational record", "archival", "since 19", "from 19",
                  "over the period", "trend", "temporal", "time-varying", "follow-up",
                  "multi-decadal", "multi-year", "time span", "spanning", "decadal", "centennial",
                  "interannual", "change over time", "temporal coverage", "long-term", "long term",
                  "since 20"],
        "exact": ["panel", "annual", "monthly", "daily", "hourly", "archive", "archives", "trends",
                  "baseline"],
        "weak": ["year", "years", "period"],
    },
    {
        "id": "text", "name": "文本与语料",
        "stems": ["corpus", "corpora", "speech", "audio", "language", "tweet",
                  "social media", "news", "sentence", "token", "lexical", "nlp",
                  "natural language", "sentiment", "topic model", "bert", "llm", "large language",
                  "gpt", "wikipedia", "web text", "web crawl", "crawl", "scraped", "ocr",
                  "handwritten", "manuscript", "paragraph", "passage", "headline", "forum", "blog",
                  "email", "chat", "dialogue", "conversation", "utterance", "voice", "spoken",
                  "pronunciation", "phonetic", "acoustic", "music", "song", "podcast", "textual",
                  "text corpus", "text mining"],
        "exact": ["text", "texts", "transcript", "transcripts", "tweets", "documents", "words", "tokens",
                  "dialogues", "post", "posts"],
        "weak": ["word", "words", "english", "chinese"],
    },
    {
        "id": "sensor", "name": "观测与传感",
        "stems": ["sensor", "monitoring", "station", "flux tower", "eddy covariance", "buoy", "iot",
                  "telemetry", "gauge", "in situ", "in-situ", "field campaign", "field measurement",
                  "logger", "datalogger", "rain gauge", "tide gauge", "seismometer", "accelerometer",
                  "gyroscope", "anemometer", "sonar", "echo sounder", "ctd", "mooring", "glider",
                  "argo", "drifter", "acoustic recorder", "biologging", "bio-logging", "gps tracker",
                  "ground station", "weather station", "climate station", "air quality station",
                  "sampling site", "field survey", "field data"],
        "exact": ["sensor", "sensors", "station", "stations", "measurements", "specimen", "specimens",
                  "observatory", "buoy", "buoys", "floats", "gliders", "mooring", "moorings", "argo"],
        "weak": ["measure", "measured", "observed", "observation", "observations", "field"],
    },
    {
        "id": "model", "name": "模型与模拟输出",
        "stems": ["simulation", "simulated", "model output", "modelled", "modeled", "projection",
                  "projected", "scenario", "emulator", "numerical experiment", "synthetic data",
                  "generative", "reanalysis", "forecast", "hindcast", "cmip", "gcm", "downscal",
                  "earth system model", "climate model", "circulation model", "hydrological model",
                  "hydrologic model", "land surface model", "dynamic vegetation", "crop model",
                  "economic model", "agent-based", "computational fluid", "finite element",
                  "predicted", "prediction", "imputation", "interpolation", "extrapolat",
                  "reconstruction", "reconstructed", "assimilat", "data assimilation", "nowcast",
                  "retrieval", "inverse model", "ensemble", "perturbation", "parameterization",
                  "synthetic dataset"],
        "exact": ["simulations", "synthetic", "forecasts", "ensembles", "predictions", "estimates"],
        "weak": ["model", "models", "estimated", "estimate"],
    },
    {
        "id": "code", "name": "代码与软件",
        "stems": ["software", "script", "github", "toolbox", "toolkit", "open-source",
                  "open source", "python", "jupyter", "notebook", "api", "implementation",
                  "source code", "codebase", "bitbucket", "gitlab", "codeberg", "compiler",
                  "interpreter", "dependencies", "conda", "makefile", "fortran", "perl", "javascript",
                  "sql"],
        "exact": ["code", "codes", "scripts", "package", "packages", "github", "matlab", "julia",
                  "notebooks", "api"],
        "weak": ["tool", "tools", "program", "programs", "pipeline", "workflow", "framework"],
    },
]

OTHER_DISCIPLINE = {"id": "other", "name": "其他"}
OTHER_TYPE = {"id": "other", "name": "其他"}

# OpenAlex 子学科 → 类别 id（比 field 更细，优先于 OPENALEX_FIELD_MAP）
OPENALEX_SUBFIELD_MAP = {
    "agronomy and crop science": "agri", "animal science and zoology": "agri", "food science": "agri",
    "forestry": "agri", "horticulture": "agri",
    "soil science": "earth", "aquatic science": "earth", "geology": "earth", "oceanography": "earth",
    "paleontology": "earth", "geotechnical engineering and engineering geology": "earth",
    "atmospheric science": "climate", "global and planetary change": "climate",
    "environmental chemistry": "climate",
    "microbiology": "omics", "genetics": "omics", "molecular biology": "omics", "biochemistry": "omics",
    "immunology": "health",
    "ecology": "eco", "ecology, evolution, behavior and systematics": "eco",
    "nature and landscape conservation": "eco", "insect science": "eco", "plant science": "eco",
    "management of technology and innovation": "econ", "strategy and management": "econ",
    "geography, planning and development": "social", "urban studies": "social",
    "sociology and political science": "social", "education": "social", "demography": "social",
    "health (social science)": "social", "communication": "social", "transportation": "social",
    "space and planetary science": "physics", "astronomy and astrophysics": "physics",
    "condensed matter physics": "physics", "nuclear and high energy physics": "physics",
    "atomic and molecular physics, and optics": "physics",
    "artificial intelligence": "computing", "software": "computing", "information systems": "computing",
    "human-computer interaction": "computing", "computer networks and communications": "computing",
    "computational theory and mathematics": "computing",
    "electrical and electronic engineering": "computing", "mechanical engineering": "computing",
    "civil and structural engineering": "computing", "industrial and manufacturing engineering": "computing",
    "general materials science": "materials", "materials chemistry": "materials", "general chemistry": "materials",
    "organic chemistry": "materials", "physical and theoretical chemistry": "materials",
    "fuel technology": "energy", "energy engineering and power technology": "energy",
    "renewable energy, sustainability and the environment": "energy",
    "general medicine": "health", "public health, environmental and occupational health": "health",
    "clinical medicine": "health", "internal medicine": "health", "epidemiology": "health",
    "neurology": "neuro", "clinical neurology": "neuro", "psychiatry and mental health": "neuro",
    "experimental and cognitive psychology": "neuro", "neuropsychology and physiological psychology": "neuro",
    "applied psychology": "neuro", "developmental and educational psychology": "neuro",
    "general neuroscience": "neuro",
}


def _compile_rules(cats: list[dict]):
    """把一组类别合并成一个带命名分组的正则，一次扫描即可给所有类别计分。
    返回 (regex, {类别 id: set(小写弱词)})。"""
    weak_sets = {}
    groups = []
    for cat in cats:
        stems = sorted({s for s in cat.get("stems", []) if s}, key=len, reverse=True)
        exact = sorted({e for e in cat.get("exact", []) if e}, key=len, reverse=True)
        weak = sorted({w for w in cat.get("weak", []) if w}, key=len, reverse=True)
        weak_sets[cat["id"]] = {w.lower() for w in weak}
        alts = []
        if stems:
            alts.append("(?:" + "|".join(re.escape(s) for s in stems) + r")\w*")
        if exact:
            alts.append("(?:" + "|".join(re.escape(e) for e in exact) + r")(?![\w-])")
        if weak:
            alts.append("(?:" + "|".join(re.escape(w) for w in weak) + r")\w*(?![\w-])")
        if alts:
            groups.append(f"(?P<{cat['id']}>" + "|".join(alts) + ")")
    return re.compile(r"(?<!\w)(?:" + "|".join(groups) + ")", re.I), weak_sets


MATCH_DISC, WEAK_DISC = _compile_rules(DISCIPLINES)
MATCH_TYPE, WEAK_TYPE = _compile_rules(DATA_TYPES)
WEIGHT = 0.4
