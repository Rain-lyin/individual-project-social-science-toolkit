# My Paper Search（多源文献检索 Skill）

在项目根目录运行 `python -X utf8 -B .opencode/skills/my-paper-search/scripts/offline_demo.py` 即可离线验证去重、预筛和四种导出。默认使用临时目录。要留存演示结果可追加 `--output-dir demo-01`，需指定未使用过的目录。完整检索和浏览器测试仍需安装依赖。

`my-paper-search` 是一个面向社会科学研究的可复现多来源文献检索 Skill，用于**多来源学术文献检索、原始记录管理、去重、规则预筛选与结果导出**。它把 **arXiv、Google Scholar（SerpAPI）、Web of Science、OpenAlex、Crossref、AMiner、CNKI（知网）** 七个来源的查询与记录整理到同一套流程中；研究主题、检索式、年份、纳入/排除标准和分类关键词都放在 JSON 配置中，**切换研究主题不需要修改 Python 源码**。

> 工具边界：本工具只做“检索—留存—去重—规则预筛—导出”，**不替代研究者的全文阅读、方法判断和最终纳排决定**。它不自动修改 Zotero，不自动导入 RAG，不绕过付费墙、登录、验证码或机构权限，也不伪造未返回的来源或检索结果。规则预筛只给出候选建议，不是论文质量的最终判决。

## 1. 适用研究场景

- 课程论文、学期论文、学位论文和主题综述前期的多来源检索；
- 需要保留检索批次、原始记录、来源状态和可复现实验记录的研究；
- 同一论文在多个数据库重复出现，需要统一去重、区分版本与疑似重复；
- 需要按研究问题方向（A/B）和测度口径（B1–B4）做初步规则预筛；
- 希望把中文知网检索与英文 API 检索放入同一工作流；
- 需要导出 CSV、Markdown、RIS 或 BibTeX 供后续筛选与写作使用。

## 2. 七个检索来源

| 检索来源 | 适用场景 | 访问条件 | 是否需要 API Key | 是否需要浏览器 | 使用限制 |
|---|---|---|---|---|---|
| arXiv | 预印本、开放获取线索、快速主题检索 | 互联网 | 不需要 | 不需要 | 以预印本为主；社科主题覆盖可能有限；仅适合作为线索来源之一 |
| OpenAlex | 广泛期刊/预印本覆盖、被引排序、无商业 Key 检索 | 互联网 | 可选 `OPENALEX_API_KEY`；匿名可用 | 不需要 | 匿名调用有较低额度；关键词可能匹配全文，结果需核对标题与主题 |
| Crossref | DOI 与出版商元数据、期刊文章发现 | 互联网 | 不需要；可选 `CROSSREF_MAILTO` | 不需要 | 书目匹配较模糊；部分出版商未存缴摘要，摘要可能为空 |
| Google Scholar（SerpAPI） | Google Scholar 覆盖、被引信息、补充英文文献 | 互联网 + SerpAPI 账户 | 需要 `Serp_API_KEY` 或 `SERPAPI_API_KEY` | 不需要 | 按 SerpAPI 计划配额与计费；缺 Key 时该源被跳过；摘要覆盖有限 |
| Web of Science | 精选同行评议索引、被引排序 | 互联网 + WoS API 凭证 | 需要 `WOS_API_KEY` | 不需要 | 依订阅/API 计划；Starter 等计划的请求频率、每日次数和被引字段有限；缺 Key 时不能算成功检索 |
| AMiner | 中英文覆盖、引用区间信息 | 互联网 + AMiner Key | 需要 `AMINER_API_KEY` | 不需要 | 脚本使用免费搜索端点，匹配标题/关键词且无精确被引排序；付费 `paper_search_pro` 未集成；结果受配额限制 |
| CNKI（知网） | 中文期刊题录、摘要、详情页与可选 PDF 校验 | 互联网 + 院校/机构访问 + 可见浏览器 | 不需要 API Key | 需要 | 需要人工登录、验证码或机构授权；页面结构可能变化；不绕过任何访问限制；全文下载权限取决于用户机构 |

说明：

- 不需要商业 API Key 的来源为 arXiv、OpenAlex（匿名）和 Crossref（匿名）；CNKI 不需要 API Key，但依赖可见浏览器和人工授权。
- Google Scholar/SerpAPI、Web of Science、AMiner 的可用性取决于用户自己的 Key、配额和订阅；**不能把所有来源都描述为免费或无需认证**。
- 缺 Key、配额不足、网络失败与真实零命中是不同状态；脚本会在状态文件中记录，不应把“跳过”或“失败”算成“没有文献”。

## 3. 核心功能与工作流程

```text
研究问题
  → 检索策略设计（关键词、来源、年份、数量）
  → 多来源检索（保存原始记录与源状态）
  → 原始记录保存（不覆盖历史批次）
  → 去重（DOI / arXiv ID / 题名+年份+作者；标记疑似重复与版本）
  → 预筛选（用户确认标准后按规则给候选建议）
  → 人工复核（全文、口径、方法、纳入/排除）
  → 结果导出（CSV / Markdown / RIS / BibTeX）
```

核心能力：

- **七源检索与批次留存**：配置驱动 `research_search.py` 统一编排 API 与 CNKI 通道；每个查询的原始响应、逐源 CSV、`run.json`/`cnki_status.json` 和比较报告保存到独立目录。
- **去重与稳定编号**：`deduplicate_literature.py` 规范化 DOI、arXiv ID、题名与年份，标记版本/疑似重复；`paper_identity_registry.csv` 复用既有 `paper_id`，身份冲突留待人工核实。
- **规则预筛**：`screen_literature.py` 输出方向、A 子类（A1–A5）、B 分类（B1 候选等）、证据线索和 `拟纳入/拟排除/待定` 建议；`B1候选` 必须回原文核对公式、分母与页码后才能称为 B1。
- **审计与导出**：`export_literature.py` 输出 CSV、Markdown、RIS、BibTeX；缺失字段留空，不编造元数据，不自动写入 Zotero。

## 4. 目录结构

```text
my-paper-search/
├── SKILL.md                      # OpenCode Skill 入口与工作流说明
├── README.md                     # 本文件：独立安装与使用说明
├── requirements.txt              # python-dotenv、playwright、pypdf
├── .env.example                  # 环境变量占位符（不含真实密钥）
├── configs/
│   └── consumption-upgrading-research.json   # 示例/课程研究主题配置，可按需改写
├── examples/
│   ├── minimal-case/             # 最小演示案例（OpenAlex + Crossref，无商业 Key）
│   ├── trigger-cases.json        # 触发表达示例，不是自动触发实测记录
│   └── usage.md                  # 单源与组合用法示例
├── references/
│   ├── api-notes.md              # API 参数、配额和错误说明
│   ├── course-workflow.md        # 课程场景示例流程与验收步骤
│   ├── output-template.md        # Markdown 输出模板
│   └── screening-criteria.example.json
├── scripts/
│   ├── my_arxiv_search.py        # arXiv 单源客户端
│   ├── my_scholar_search.py      # Google Scholar via SerpAPI 客户端
│   ├── my_wos_search.py          # Web of Science 客户端
│   ├── my_openalex_search.py     # OpenAlex 客户端
│   ├── my_crossref_search.py     # Crossref 客户端
│   ├── my_aminer_search.py       # AMiner 客户端
│   ├── my_cnki_search.py         # CNKI 可见浏览器检索/详情/PDF
│   ├── cnki_pdf_check.py         # PDF 结构与标题重叠校验
│   ├── paper_search_common.py    # 环境变量、脱敏、CSV、项目根识别
│   ├── search_all.py             # 六 API 统一入口
│   ├── search_sources.py         # API 来源适配器
│   ├── search_pipeline.py        # API 批次管线
│   ├── screen_papers.py          # 通用预筛（兼容保留）
│   ├── research_search.py        # ★ 配置驱动七源编排
│   ├── deduplicate_literature.py # ★ 去重、历史池匹配、稳定编号
│   ├── screen_literature.py      # ★ 方向与 B1–B4 规则预筛
│   ├── export_literature.py      # ★ 文献列表导出
│   └── test_*.py                 # 离线测试（43 项）
└── tests/fixtures/mock_cnki/     # CNKI 离线 mock 页面与样例 PDF
```

**不要只复制 `SKILL.md`**：完整安装需要保留 `scripts/`、`references/`、`configs/`、`examples/`、`tests/`、`requirements.txt` 和 `.env.example`。

## 5. 环境及依赖要求

- 已验证环境：Windows 11、Python **3.13.17**（项目 `.venv`）、OpenCode CLI **2.5.1**。其他操作系统与 Python 版本未完整验证，不在此声明最低 Python 版本。
- OpenCode 原生加载：本 Skill 位于 `.opencode/skills/my-paper-search/`；本发布版在独立验收中完成 Skill 结构与注册发现检查（见根 README）。原项目六个 Skill 的历史加载记录仅作背景参考。
- `requirements.txt` 固定声明：`python-dotenv==1.2.4`、`playwright==1.65.2`、`pypdf==7.2.0`。
  - `python-dotenv`：从本地 .env 文件加载凭据时需要；
  - `playwright`：CNKI 浏览器检索/下载与 mock 测试需要；
  - `pypdf`：CNKI PDF 解析与校验需要（`my_cnki_search.py` 顶层导入相关模块，运行 CNKI 脚本即需要）。
- 独立 `my_openalex_search.py` 与 `my_crossref_search.py` 只用 Python 标准库；离线演示不需要第三方包，使用本地 .env 文件时才加载 python-dotenv。
- **浏览器不是 pip 包**：CNKI 可使用系统已安装的 Edge/Chrome，或单独安装 Playwright Chromium；见第 6 节。
- 统一环境、其他平台参考命令和完整依赖矩阵见 [环境配置指南](../../../docs/skill-environment.md)。

### 环境变量

在项目根目录的本地 `.env` 中配置（模板见 `.env.example`）；**不要把真实密钥写进代码、文档、日志、截图或聊天**：

| 变量 | 用途 | 要求 |
|---|---|---|
| `Serp_API_KEY` 或 `SERPAPI_API_KEY` | Google Scholar via SerpAPI | scholar 来源需要（二选一） |
| `WOS_API_KEY` | Web of Science | wos 来源需要 |
| `AMINER_API_KEY` | AMiner | aminer 来源需要 |
| `OPENALEX_API_KEY` | OpenAlex | 可选；匿名也可用，Key 提高额度 |
| `CROSSREF_MAILTO` | Crossref 礼貌池联系邮箱 | 可选 |
| `PAPER_SEARCH_ROOT` | 指定项目根目录 | 可选；不是密钥 |

示例仅使用占位符：

```dotenv
Serp_API_KEY=<YOUR_SERPAPI_KEY>
WOS_API_KEY=<YOUR_WOS_API_KEY>
AMINER_API_KEY=<YOUR_AMINER_API_KEY>
OPENALEX_API_KEY=<YOUR_OPENALEX_KEY_OR_LEAVE_EMPTY>
CROSSREF_MAILTO=<YOUR_EMAIL>
```

`.env` 不要提交到版本库。脚本只检查 Key 是否存在，并对异常信息脱敏；输出目录不应包含密钥。

## 6. 安装步骤

所有命令默认从**项目根目录**执行（除非另注）。

### 6.1 安装 Skill

1. 将完整的 `my-paper-search/` 目录放到项目的 `.opencode/skills/my-paper-search/`；不要只复制 `SKILL.md`。
2. 重新打开/刷新 OpenCode 会话，在会话技能清单中确认出现 `my-paper-search`；或在 OpenCode 会话中显式请求加载该 Skill。OpenCode 2.5.1 可用以下注册表查询（PowerShell，显式传入当前项目目录）：

```powershell
$loc = [uri]::EscapeDataString((Get-Location).Path)
opencode api get "/api/skill?location%5Bdirectory%5D=$loc"
```

3. 如果只把本 Skill 复制到自己的项目或独立工作区，请保留完整目录，并确保脚本能定位项目根（见第 11 节“可移植性”）；也可用 `PAPER_SEARCH_ROOT` 指定项目根。

### 6.2 安装 Python 依赖

```powershell
# 从项目根目录执行
.\.venv\Scripts\python.exe -m pip install -r .opencode\skills\my-paper-search\requirements.txt
```

Linux/macOS 参考：

```bash
./.venv/bin/python -m pip install -r .opencode/skills/my-paper-search/requirements.txt
```

### 6.3 准备浏览器（CNKI 需要）

```powershell
# 仅在需要使用 CNKI 时；若已有 Edge/Chrome，可直接使用 --browser auto/msedge/chrome
.\.venv\Scripts\python.exe -m playwright install chromium
```

浏览器组件会从网络下载，属于独立的系统步骤，不是 Python 包依赖。CNKI 登录、验证码和机构授权由用户在可见浏览器中处理。

## 7. 快速开始

### 7.1 自然语言示例（OpenCode 会话）

安装完成后，可以在 OpenCode 中这样请求：

- “帮我检索文献：居民收入增长与家庭消费结构升级，先看方向 A 的中英文实证研究。”
- “补充文献：查找教育文化娱乐支出占比作为消费结构升级指标的测度依据，并按 B1–B4 分类。”
- “请用 OpenAlex 和 Crossref 查找中英文论文，不要使用需要商业 API Key 的来源。”
- “在 CNKI 帮我找‘可支配收入 消费结构升级’近五年的论文，保存题录和摘要。”
- “对这批 `all_raw.csv` 做去重和规则预筛，并导出 RIS 和 BibTeX。”

> 说明：以上是 Skill `description` 中的触发表达。**全新会话中的自然语言自动触发尚未实际测试**；可在会话中显式请求加载 `my-paper-search` 或直接运行下列命令。

### 7.2 最小命令行示例（无需商业 API Key）

该示例使用 `openalex` 与 `crossref` 两个匿名可用来源，数据来自一个展示用的小型配置；**本 README 的文档检查没有执行联网检索**，以下命令用于让用户自行运行，结果取决于数据库当时返回的内容。

```powershell
# 从项目根目录执行；输出到新目录，避免覆盖已有示例产物
.\.venv\Scripts\python.exe .opencode\skills\my-paper-search\scripts\research_search.py `
  --config .opencode\skills\my-paper-search\examples\minimal-case\config.json `
  --sources openalex,crossref --limit 5 `
  --output-dir my-paper-search-output/minimal-case
```

预期输出位置与结构：`my-paper-search-output/minimal-case/raw-results/...`、`deduplication/`、`screening/`、`literature/`。仓库中 `examples/minimal-case/output/` 保存的是一次历史演示结果，仅用于展示文件结构，不代表当前实时返回。

### 7.3 配置驱动的完整主题示例

```powershell
# 1) 先小规模试跑（--query-ids 控制查询，避免一次性消耗全部配额）
.\.venv\Scripts\python.exe .opencode\skills\my-paper-search\scripts\research_search.py `
  --config .opencode\skills\my-paper-search\configs\consumption-upgrading-research.json `
  --query-ids A-en-1,A-zh-1 --limit 5

# 2) 正式检索（示例；请先确认来源、Key、配额和输出目录）
.\.venv\Scripts\python.exe .opencode\skills\my-paper-search\scripts\research_search.py `
  --config .opencode\skills\my-paper-search\configs\consumption-upgrading-research.json `
  --query-ids A-en-1,A-zh-1,B-en-1,B-zh-1 --limit 10

# 3) 只复用已有缓存重新聚合与后处理（不调用 API/浏览器）
.\.venv\Scripts\python.exe .opencode\skills\my-paper-search\scripts\research_search.py `
  --config .opencode\skills\my-paper-search\configs\consumption-upgrading-research.json --aggregate-only
```

`configs/consumption-upgrading-research.json` 是**示例/课程研究主题配置**（居民收入与消费结构升级），其中的 `reference_pools`、`historical_batches` 和历史输出目录属于该示例场景。用于自己的研究时，复制为新的 JSON 并替换这些字段；不要把它当作所有用户的固定输入。完整字段说明见第 9 节。

### 7.4 单独运行后处理模块

```powershell
.\.venv\Scripts\python.exe .opencode\skills\my-paper-search\scripts\deduplicate_literature.py `
  --input <all_raw.csv> --config <topic.json> --output-dir <dedup_dir>
.\.venv\Scripts\python.exe .opencode\skills\my-paper-search\scripts\screen_literature.py `
  --input <dedup_dir>/papers_unique.csv --config <topic.json> --output-dir <screen_dir>
.\.venv\Scripts\python.exe .opencode\skills\my-paper-search\scripts\export_literature.py `
  --input <screen_dir>/screening_rules.csv --output-dir <lit_dir> --decisions 拟纳入 --prefix included
```

参数名与源码一致；`<...>` 需替换为实际路径。

### 7.5 单源客户端示例

```powershell
# OpenAlex（无需 Key）
.\.venv\Scripts\python.exe .opencode\skills\my-paper-search\scripts\my_openalex_search.py `
  --query "household income consumption structure" --phrase --from-year 2015 --limit 5

# Crossref（无需 Key）
.\.venv\Scripts\python.exe .opencode\skills\my-paper-search\scripts\my_crossref_search.py `
  --query "household income consumption structure" --limit 5

# 六 API 统一入口（按需指定来源）
.\.venv\Scripts\python.exe .opencode\skills\my-paper-search\scripts\search_all.py `
  --query "household income consumption structure" --sources openalex,crossref --limit 5

# CNKI（可见浏览器；中文参数易受终端编码影响时可写入 UTF-8 单行 --query-file）
.\.venv\Scripts\python.exe .opencode\skills\my-paper-search\scripts\my_cnki_search.py `
  --query-file cnki-query.txt --limit 5 --detail all --browser auto
```

CNKI 中文查询文件示例（UTF-8、单行）：`居民收入增长 消费结构升级`。

## 8. 输入材料及输出成果

| 项目 | 内容 |
|---|---|
| 主要输入 | 研究主题、来源列表、关键词/检索式、年份范围、每源条数、纳入/排除标准、输出目录；需要 Key 的来源配置；可选的既有文献池/历史批次 |
| 典型输出 | 原始响应与逐源 CSV、`all_raw.csv`、`papers_unique.csv`、`comparison.md`、`run.json`、`cnki_status.json`、去重报告、规则预筛结果、导出文献列表 |
| 导出格式 | CSV、Markdown、RIS、BibTeX；另含 JSON/CSV 审计摘要和报告 |
| 人工材料 | 研究者的纳入/排除决定、全文核对记录、对 B1 口径和疑似重复的最终判断 |

输出内容包括候选和规则建议，**不是自动完成同行评议或全文质量评价**。

## 9. 配置主题与切换研究问题

复制 `configs/consumption-upgrading-research.json` 为新文件（不要覆盖示例），按需修改：

| 字段 | 作用 |
|---|---|
| `id` / `title` / `description` | 主题标识与说明 |
| `confirmed_by_user` / `confirmation_note` | 研究者是否已确认纳排标准；未确认时规则预筛只给“待定” |
| `output_dir` | 输出根目录（相对项目根；可被 `--output-dir` 覆盖） |
| `sources` / `limit_per_source` / `from_year` | 默认来源、每源条数（1–20）、年份起点 |
| `directions.<A/B>.queries.en/zh` | 查询列表；每条含 `id`、`query`；可选 `target`（如 `"cnki"` 或 `"openalex"`）、`field`（CNKI `SU`/`TI`/`KY`/`AB`）、`note` |
| `criteria` | 规则预筛参数：年份、主题词、A1–A5 线索、B1–B4 词表及语义混淆排除词等 |
| `identity_registry` | 稳定编号登记表路径；默认 `deduplication/paper_identity_registry.csv` |
| `reference_pools` | 参考池（只读）；可用 `format` 与字段映射适配自己的列表或 `dict_papers` 文件 |
| `historical_batches` | 历史真实批次只读聚合；指定 `path` 与 `files` |

换题时至少修改 `id/title/output_dir/from_year/criteria` 和 `directions` 中的查询；如果引用历史文献池，请把 `reference_pools` 改为自己项目中的有效路径，或设为空列表。改完先用 `--query-ids` 与 `--limit 3` 试跑，再扩大范围。

## 10. 去重、预筛与人工判断

- **单源失败不中断**：逐源记录 `success/skipped/failed/error`；缺 Key 标为 `skipped`，CNKI 的 `blocked/error` 记录在 `cnki_status.json`，不转为零命中成功。
- **缓存与防覆盖**：每查询保存到 `raw-results/queries/<query_id>/api*` 或 `cnki*`；已有状态和 CSV 默认复用（`cached=true`）；需要重查时使用 `--force` 新建重试目录，不覆盖历史。参数还包括 `--directions`、`--languages`、`--sources`、`--limit 1..20`、`--max-queries`、`--query-ids`、`--no-postprocess`、`--output-dir`、`--retry-cnki`。
- **去重规则**：规范化 DOI（排除 arXiv DOI）→ arXiv ID（去版本号）→ 规范化题名相同且年份差不超过 1 年、作者兼容；不同非 arXiv DOI 不自动合并；近似题名、版本关系、身份冲突只标记，不强行合并；原始记录全部保留。
- **稳定编号**：`paper_identity_registry.csv` 记录既有 `paper_id`，重复运行优先复用；多候选身份冲突写入 `identity_conflicts.csv`，需人工核实。
- **规则预筛**：`screening_rules.csv` 给出方向、A 子类、B 分类、证据线索和 `拟纳入/拟排除/待定` 建议。`B1候选` 要求同时有分子、分母和单列测度证据，且必须回原文核对公式、分母、页码后才能称为 B1；A4/A5、`B待核验` 等默认需人工复核。
- **人工判断**：最终纳入/排除、全文阅读、研究质量评价和是否进入综述由研究者决定；AI/规则辅助列不应冒充人工决定。

## 11. 输出文件与可移植性

### 输出目录（典型）

```text
<output_dir>/
├── raw-results/
│   ├── queries/<query_id>/api*/        # 逐源 CSV、脱敏响应、all_raw.csv、papers_unique.csv、comparison.md、run.json
│   ├── queries/<query_id>/cnki*/       # cnki.csv、cnki_status.json、query.txt、command.json、日志
│   ├── aggregate-<UTC>/all_raw.csv     # 聚合原始表（含历史只读复用）
│   ├── aggregate-<UTC>/run.json
│   └── last_run_summary.json
├── deduplication/
│   ├── all_records_clustered.csv
│   ├── papers_unique.csv
│   ├── paper_identity_registry.csv
│   ├── identity_conflicts.csv
│   ├── history_matches.csv
│   ├── relation_flags.csv
│   ├── dedup_summary.json
│   └── dedup_report.md
├── screening/
│   ├── screening_rules.csv
│   ├── screening_summary.json
│   └── screening_summary.md
└── literature/
    ├── literature_all.{csv,md,ris,bib}
    └── literature_included_pending.{csv,md,ris,bib}
```

### 项目根识别与 `PAPER_SEARCH_ROOT`

- `paper_search_common.py` 按以下顺序确定项目根：环境变量 `PAPER_SEARCH_ROOT` → 从脚本位置向上寻找含 `AGENTS.md` 或 `.opencode/` 的目录 → 当前工作目录。
- 如果把本 Skill 复制到别的项目，请把完整目录放在该项目的 `.opencode/skills/my-paper-search/`，或设置 `PAPER_SEARCH_ROOT` 指向你的项目根（该目录应有项目 `.env`、`lesson2`/研究输出目录等）。
- 未显式指定 `--output-dir` 时，统一入口的输出会放在项目根下：如果存在 `lesson2/` 则使用 `lesson2/paper-search-runs`，否则使用 `paper-search-results/paper-search-runs`。**`lesson2`、`lesson3` 等目录名是课程/既有研究示例约定，不是所有用户必须创建的目录**；自己的项目可通过 `--output-dir` 或配置中的 `output_dir` 指定其他位置。
- 单源脚本的默认输出文件同样遵循项目根约定；复制单个 Skill 时，保留 `scripts/` 与 `references/`，不要只复制 `SKILL.md`。

## 12. 与 review-gen 的衔接

检索完成不等于综述开始。`my-paper-search` 的导出结果要与 `review-gen` 配合时，仍需人工完成：

1. 核对题名、作者、年份、DOI/版本和摘要；
2. 获取并核对全文或可核查摘要，建立证据卡；
3. 将符合条件的文献登记到 `review/corpus/source_registry.json` 等语料材料中；
4. 由研究者在 `review-gen` 的 G-纳入等人工闸口作出纳入决定。

当前没有“文献检索→综述生成”的全自动无缝转换；`my-paper-search` 的 CSV/RIS/BibTeX 可以作为候选输入，但需要人工整理、补充和审批。详见 [review-gen README](../review-gen/README.md)。

## 13. 验证及测试方法

### 基础格式与注册检查

```powershell
# 需要项目中保留 skill-creator（提供 quick_validate.py）与 PyYAML
.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\skill-creator\scripts\quick_validate.py .opencode\skills\my-paper-search
```

`-X utf8` 用于避免 Windows cp936 读取中文 UTF-8 文件时的编码问题；`-B` 避免生成字节码缓存。预期输出 `Skill is valid!`。

OpenCode 注册表查询：

```powershell
$loc = [uri]::EscapeDataString((Get-Location).Path)
opencode api get "/api/skill?location%5Bdirectory%5D=$loc"
```

### 离线回归测试

以下四组测试共 43 项，使用 mock/合成数据和临时目录，不访问真实站点（项目已有验收记录中全部通过；本文档不重新运行）：

```powershell
foreach ($name in 'test_my_cnki_search.py','test_research_workflow.py','test_screening_181.py','test_search_pipeline.py') {
  .\.venv\Scripts\python.exe -B -m unittest discover -s .opencode\skills\my-paper-search\scripts -p $name -v
}
```

- `test_my_cnki_search.py`：本地 `--mock` 页面与样例 PDF，不访问真实知网；
- `test_research_workflow.py`、`test_screening_181.py`、`test_search_pipeline.py`：合成或 mock 数据，不联网、不使用真实 Key。

真实 API/CNKI 联网运行和结果质量需要用户在自己的网络、Key 和机构权限下验证；本 README 的示例命令不构成已经联网成功的声明。更多环境检查见 [统一环境配置指南](../../../docs/skill-environment.md)。

## 14. 常见问题

| 现象 | 原因 | 处理 |
|---|---|---|
| `ModuleNotFoundError: No module named 'dotenv'` | 未安装依赖或使用了错误的 Python | 在项目 `.venv` 中执行 `pip install -r .opencode/skills/my-paper-search/requirements.txt` |
| Scholar/WoS 显示 `skipped` | 缺对应 API Key | 在本地 `.env` 配置；不要把 Key 发到聊天；跳过不代表该来源无文献 |
| AMiner 报错并提示配置 | 缺 `AMINER_API_KEY` | 配置 AMiner Key；脚本不使用付费 `paper_search_pro` 接口 |
| `Executable doesn't exist` 或找不到浏览器 | 未安装系统 Edge/Chrome，且未安装 Playwright Chromium | 安装系统浏览器并使用 `--browser auto`，或执行 `python -m playwright install chromium` |
| CNKI 停在登录/验证码/机构授权 | 需要用户在可见浏览器中处理 | 手动完成登录或授权；脚本等待后继续；不绕过验证；超时退出不代表抓取成功 |
| CNKI 中文查询乱码 | 终端参数编码不匹配 | 把查询写入 UTF-8 单行文本，使用 `--query-file cnki-query.txt` |
| 某查询返回 0 条 | 关键词过窄、来源覆盖不适合该主题 | 查看 `run.json`：`success` 且 0 条是真实零命中，不是失败；调整查询词或来源 |
| 重复运行没有调用网络 | 命中了缓存 | 需要重查时使用 `--force`（新建目录，不覆盖）；只想重算时用 `--aggregate-only` |
| Crossref 摘要为空 | 出版商未向 Crossref 存缴摘要 | 用 OpenAlex、CNKI 或出版商页面补充核对，不要编造摘要 |
| 终端中文显示异常 | Windows 控制台代码页 | 查看 CSV/日志文件或调整显示编码；不把乱码当作文件损坏依据 |

## 15. 已知限制

1. **自然语言自动触发尚未在新会话实测**；以显式加载 Skill 或命令行执行为准。
2. **规则预筛只是候选建议**：规则可能存在漏判或误报；B1 口径、方向分类和测度判断必须回原文核对。
3. **元数据层级有限**：Crossref 摘要可能缺失，CNKI DOI 可能不在 Crossref/OpenAlex 中；中文卷期页码常需全文核对。
4. **去重边界**：中文译名与英文原文不自动匹配；同一题名不同 DOI、预印本与正式版可能只标记不合并，需要人工判断。
5. **来源配额和覆盖差异**：Google Scholar、WoS、AMiner 受账户/配额和覆盖范围影响；WoS Starter 等计划返回字段和次数有限。
6. **CNKI 依赖浏览器与人工授权**：页面结构、登录、验证码和机构权限都会影响可用性；不绕过限制、不批量下载受限全文。
7. **不自动修改 Zotero/RAG**：导入、去重后的进一步处理和全文获取由研究者决定。
8. **不做期刊等级或论文质量的最终认定**：如标注 CSSCI/核心等，需要可靠依据；没有依据时应留空或说明未知。
9. **实时联网能力未在本文档中验证**：本 README 只说明命令、依赖和离线材料；首次真实运行请在授权网络和自己的 Key 下小规模试验。

## 16. 来源及方法参考

- 本项目内的方法与字段说明：[API 说明](references/api-notes.md)、[输出模板](references/output-template.md)、[课程场景流程](references/course-workflow.md)、[使用示例](examples/usage.md)。
- 最小演示案例：[examples/minimal-case/README.md](examples/minimal-case/README.md)。
- 环境与依赖的统一说明：[docs/skill-environment.md](../../../docs/skill-environment.md)。
- arXiv、OpenAlex、Crossref、Google Scholar/SerpAPI、Web of Science、AMiner、CNKI 是各自机构的第三方服务，其数据、接口、配额和使用条款由相应机构决定；本工具只提供调用与整理流程，不宣称与这些服务存在隶属或授权关系。请遵守各来源的使用条款和所在机构的学术规范。
- 文献纳入、全文阅读和研究结论由研究者负责；AI 或规则生成的候选建议不能代替研究者的学术判断。

## 17. 最小案例入口

- **位置**：[examples/offline-demo/README.md](examples/offline-demo/README.md)。输入位于 `examples/offline-demo/input/`，预期输出位于 `examples/offline-demo/expected-output/`；它与之前的 `examples/minimal-case/` 分开保留，未覆盖原案例。
- **所需输入**：合成研究主题、7 条合成文献记录（`synthetic-records.csv`）、合成筛选标准 JSON；全部为虚构材料。
- **如何查看或运行**：先读离线案例 README；在项目根目录执行其中的去重、预筛、导出命令即可复现（只处理合成 CSV，不访问网络）。
- **预期输出**：6 项唯一文献、规则建议（`拟纳入` 1、`拟排除` 1、`待定` 4）及 CSV/Markdown/RIS/BibTeX 导出；详见 [expected-output/summary.md](examples/offline-demo/expected-output/summary.md)。
- **联网/API Key/验证**：不需要联网，不需要 API Key；已使用项目 `.venv` 实际离线运行通过（不调用任何真实检索来源）。
