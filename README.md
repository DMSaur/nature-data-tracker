# 公开数据追踪：Nature 与 Scientific Data

一个本机使用的页面，收录 Nature 的研究类文章和 Scientific Data 的数据描述文章（2018 年至今），
标注每篇文章的公开数据集放在哪个仓库、链接是什么，以及作者写的数据可用性声明。每周一上午自动更新。

**线上地址**：<https://dmsaur.github.io/nature-data-tracker/>（GitHub Pages，每周更新后自动发布）。
本机使用：双击本文件夹里的 `index.html`，不依赖网络和任何外部库，数据在 `data/` 里按年份分文件。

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
- 默认只载入最近 12 个月。点某个年份或「全部年份」会载入对应数据；搜索默认只搜已载入的年份，搜索框下方可以一键扩到全部。
- 点文章一行原地展开摘要、声明和数据集；点标题在原文打开。
- 收藏和分类纠正保存在本机浏览器里（按 DOI 记录），只影响页面显示。
- 筛选状态写在网址里，刷新或收藏网址都能还原。
- 按 `/` 跳到搜索框。

四个标签页：**文章**（全部文章的三线表）、**数据集**（每个数据集一行，可按仓库、学科筛）、
**总览**（一句结论、历年柱状图、仓库排行、学科与数据类型的历年矩阵；点矩阵里的类别名跳到对应文章）、
**说明**（口径与来源）。

## 什么算"含公开数据集"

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
`export/datasets.csv` 每个数据集一行：标识、仓库、链接、所属文章及其分类。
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
