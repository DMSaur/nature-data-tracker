# 公开数据追踪：Nature 与 Scientific Data

一个本机使用的页面，收录 Nature 的研究类文章和 Scientific Data 的数据描述文章（2018 年至今），
标注每篇文章的公开数据集放在哪个仓库、链接是什么，以及作者写的数据可用性声明。每周一上午自动更新。

**线上地址**：<https://dmsaur.github.io/nature-data-tracker/>（GitHub Pages，每周更新后自动发布）。
本机使用：双击本文件夹里的 `index.html`，不依赖网络和任何外部库，数据在 `data/` 里按年份分文件。

## 检索与资源口径

默认覆盖全部发表年份。中英文标题都可检索，中文为辅助机译，专业术语以英文为准。
资源页按 resource_key 合并同一 DOI 或规范化网址，保留不同版本。资源可能是参考文献引用的数据或代码，不保证可下载。
导出表保留每个论文与资源的关联，网页按页归组，单篇不再截断。构建统计见 data/manifest.js。
data/titles_zh.json 按论文 DOI 缓存中文标题，空值表示自动质量检查未通过。修正译文后执行 python3 fetch.py build。
离线增量翻译可选。cache/translate 下放置 Argos en_zh 1.9 的 model 目录和 sentencepiece.model，Python 需有 sentencepiece 和 ctranslate2（也可放在该目录的 libs 下）。模型缺失时沿用缓存和英文原题。

## 打开

双击本文件夹里的 `index.html`。页面不依赖网络和任何外部库，数据在 `data/` 里按年份分文件。

## 每周自动更新

已注册 macOS 定时任务 `com.dimo.naturedatatracker`，每周一 09:40 运行 `run_weekly.sh`。
流程是：先补上没抓完的历史，再更新近三周的文章、读开放全文、核验数据集，最后重建页面数据。
日志在 `logs/` 下。电脑在周一上午没开机的话，下次登录后 launchd 会补跑。

重新安装定时任务（比如移动了文件夹）：

```bash
launchctl unload ~/Library/LaunchAgents/com.dimo.naturedatatracker.plist
cp com.dimo.naturedatatracker.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.dimo.naturedatatracker.plist
```

## 手动更新

```bash
python3 fetch.py weekly          # 和定时任务相同的完整流程
python3 fetch.py recent --days 7 # 只更新近期文章
python3 fetch.py status          # 看当前库里有多少文章、读了多少全文
python3 fetch.py build           # 只重建页面数据和导出表
```

全部命令用 `python3 fetch.py -h` 查看。

## 页面怎么用

- 左侧筛选可以叠加：点一下只看该类，再点取消，「全部」恢复。时间、期刊、学科、数据类型、数据仓库、四个勾选项都同时作用于四个标签页。
- 默认搜索全部年份，选择时间后仅在该发表时间内搜索。
- 点文章一行原地展开摘要、声明和数据集；点标题在原文打开。
- 收藏和分类纠正保存在本机浏览器里（按 DOI 记录），只影响页面显示。
- 筛选状态写在网址里，刷新或收藏网址都能还原。
- 按 `/` 跳到搜索框。

四个标签页：**文章**（全部文章的三线表）、**资源检索**（资源去重后按关联论文分组，可按仓库、学科筛）、
**总览**（一句结论、历年柱状图、仓库排行、学科与数据类型的历年矩阵；点矩阵里的类别名跳到对应文章）、
**说明**（口径与来源）。

## 什么算"有关联资源"

文章至少有一个数据集链接，且该链接能对上已知的数据仓库（按 DOI 前缀或域名识别，如 Zenodo、Figshare、
Dryad、NCBI），或经 OpenAlex 确认为数据集类型。链接来自三处：

1. 开放全文里的 "Data Records"、"Data Citations" 与数据可用性声明（全文来自 NCBI 的批量接口）；
2. 参考文献里引用的数据集（来自 Crossref）；
3. 常见数据库编号（GEO、SRA、GenBank、PRIDE 等 accession）。

"未发现"表示读过全文但没找到公开仓库里的数据集；"无开放全文"表示 PubMed Central 里暂时读不到全文；
"—"表示还没轮到读取。

Scientific Data 全部开放获取，所以它的覆盖最完整。Nature 只有一部分文章有开放全文，其余靠参考文献
里的数据集引用识别，会漏掉只在正文声明里给链接的文章。

## 数据来源

| 来源 | 用途 | 密钥 |
|---|---|---|
| Crossref | 文章清单、日期、作者、参考文献 | 不需要 |
| Europe PMC（PubMed） | 摘要、主题词、PMC 编号 | 不需要 |
| NCBI E-utilities | 开放全文（每批 80 篇） | 不需要 |
| OpenAlex | 开放获取状态、关键词、学科字段；核验候选 DOI 是否为数据集 | 不需要，但有密钥更稳 |

OpenAlex 的免费额度按 IP 共享，白天容易超限。代码里每轮有请求预算，超出的留到下一轮，失败不影响主流程。
想更稳的话，在 https://openalex.org/settings/api-key 申请密钥，然后在本文件夹新建 `.env`，写一行：

```
OPENALEX_API_KEY=你的密钥
```

## 调整收录与分类

都在 `config.py` 里：

- `JOURNALS`：期刊与 DOI 前缀。要加别的期刊，加一项即可（`issn` 用于 Crossref，`doi_prefixes` 用于识别文章，`epmc_journal` 是 PubMed 里的刊名）。
- `DISCIPLINES` / `DATA_TYPES`：两套分类的词表。`stems` 匹配以该词干开头的词，`exact` 匹配整词，`weak` 是区分度较低、只计 0.4 分的词。短词干容易误伤别的领域，一律放 `exact`。
- `REPO_DOI_PREFIX` / `REPO_HOST`：数据仓库识别表。发现某个仓库被归到"其他数据仓库"，把它的 DOI 前缀或域名加进去即可。

改完词表后运行 `python3 fetch.py build`，分类会按新词表重算；改了仓库识别表也会在 build 时自动把已入库的链接重新对一遍。
改了全文抽取规则（`tracker/extract.py`）后运行 `python3 fetch.py reextract`，会用本地缓存的全文重新抽取，不重新下载。

## 导出表

`export/articles.csv` 每篇文章一行：DOI、期刊、日期、标题、作者、是否开放获取、是否含数据集、仓库、学科、数据类型、声明。
`export/datasets.csv` 每条论文与资源的关联一行：标识、仓库、链接、所属文章及其分类。
都是 UTF-8（带 BOM），Excel 可直接打开。注意：浏览器里的分类纠正不进入导出表。

## 文件夹里有什么

```
index.html                 页面
data/2026.js … 2018.js     页面数据，按年
data/manifest.js           汇总数字与清单
data/tracker.sqlite        本地数据库（文章、数据集、进度）
export/*.csv               导出表
cache/xml/                 全文缓存（压缩），约 200–300 MB，可随时删除
logs/                      运行日志
config.py                  期刊、仓库识别表、分类词表
fetch.py                   命令行入口
tracker/                   抓取、抽取、分类、建库、建页各模块
run_weekly.sh              定时任务入口
com.dimo.naturedatatracker.plist  定时任务配置
```

## 可选：读取 nature.com 文章页（默认关闭)

要把 Nature 文章的数据声明补全，只能读 nature.com 的文章网页。该网站明确不欢迎自动访问，
所以这个模块默认关闭，是否开启由你决定。它的约束：如实表明身份、每篇只读一次、每次请求间隔 4 秒、
一旦返回人机验证立即停止、不做任何绕过。搭建时用两次请求确认过目前能正常读取。

开启：在 `.env` 里加一行 `ENABLE_NATURE_PAGES=1`，之后每周任务会顺带读取（每周最多 100 篇）；
或手动运行 `python3 fetch.py naturepages --limit 50`。

## 仓库反查与文件入口

每周更新调用 `python3 fetch.py reverse` 对应的检索逻辑。手动全量重查可用 `python3 fetch.py reverse --all`。新论文先查，发表不到 120 天的论文每 14 天重查，其他每 90 天重查。只完成标题查询的记录 7 天后重试。仅提交公开标题片段和论文 DOI。失败的批次不更新检索时间。中间结果写入 cache/reverse.jsonl，匹配结果和时间保存在 data/reverse.json，重建不依赖在线接口。

按英文原题开头最多 11 个词做短语检索，同时查询 DataCite 的论文关联 DOI。返回量过大或请求失败时仅查标题。匹配时用完整标题、作者姓氏、发表年份前后 3 年交叉判断，或使用明确指向论文的仓库关系。仅标题相近或证据不足的候选单列，不累加到正式关联。导出表 datacite_match 为 related（仓库 DOI 关联）、title（题名与作者匹配）或空。原始 SQLite 保留原始抽取结果。

按“查看可下载文件”才会向 Zenodo 或 Figshare 请求公开文件元数据。若跨域或网络限制阻止读取，请使用仓库链接。data/files.json 保存已核对的固定版本文件清单。使用数据前应核对仓库许可。


## GLM 标题翻译

本机 translation.json 选择智谱 Anthropic 兼容接口（默认 glm-4.7），从现有密钥文件读取凭证，也支持 GLM_API_KEY 或 ZHIPU_API_KEY。该配置文件需加入 .gitignore，密钥不会进入页面或导出表。离线旧译文、手工修正继续保留。

每次更新处理全部待升级或新增标题，weekly_limit=0 表示不设篇数上限。成功后按批次保存译文及 data/translation_meta.json，失败保留进度。已成功处理的标题不会重复计费。

python3 fetch.py translate 会补译全部未升级的标题（包括此前手工修订的标题），--limit 50 可先处理 50 篇，--force 可重新处理已升级译文。每周更新和 build 会自动补译全部尚未处理的标题。已实测用户提供的 /api/anthropic/v1/messages 接口成功。脚本通过 protocol=anthropic 选择该协议，也保留标准 chat/completions 协议支持。

侧栏取消数据类型筛选，类型标签只用于说明。旧网址中的 y 参数不再生效。已匹配到仓库资源按论文数统计，依据 DOI 关联或题名、作者与年份匹配，文件下载权限仍以仓库为准。候选项证据不足，不计入正式资源数。

## 资源中文介绍（GLM）

为每项独立资源写三段中文：是什么、覆盖范围、研究用途。流程与 2026-12 的模型对比相同：读取仓库说明、README、文件清单或数据库编号摘要，配对论文摘要与数据声明，
再经事实草稿、通俗改写、原文核验三次调用。默认模型 glm-5.3-flash（默认思考），可在 translation.json 加 `"intro_model"` 或用 `--model` 覆盖。
密钥沿用标题翻译的配置，不进入仓库。

```bash
python3 fetch.py intros --limit 100                 # 试运行：只取资料并估算用量，不调用模型
python3 fetch.py intros --run --limit 100           # 实际生成，默认按被引用篇数从多到少
python3 fetch.py intros --run --limit 100 --order random   # 固定随机序，适合验收
python3 fetch.py intros --run --repo Zenodo         # 只处理某个仓库
python3 fetch.py intros --run --effort low          # 低思考，省约一半 tokens，事实错误更多
python3 fetch.py intros --preview                   # 只重建预览页
```

结果是 data/intros.json（页面字段）、data/intro_meta.json（每项的资料指纹、模型和累计用量）和 data/intros_preview.html（逐条预览，带标记的排在前面）。
标记含义：long 超过 220 字；jargon 含术语。核验未通过的条目已按核验意见替换，不另作标记，意见存放在 data/intro_meta.json 的 review_issues。资料不足的条目 state 为 unresolved、三段留空，不编造。
事实草稿和原文证据在 cache/intros_facts.json，不发布。失败的批次不记指纹，下次运行自动重试；只处理新资源和资料变化的资源。
目前没有接入每周更新，也没有显示在页面上。
