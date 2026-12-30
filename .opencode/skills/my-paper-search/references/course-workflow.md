# 课堂交付与复用工作流

本项目使用 `.opencode/skills/my-paper-search/`（历史 OpenCode 1.19.5 环境曾使用单数目录 `.opencode/skill/`，已在第 1.5-B② 步统一迁移）。复制完整目录即可，避免同一项目保留两份同名技能。

## 1. 统一检索与原始数据

在项目根目录运行；Mac/Linux 将解释器替换成 `./.venv/bin/python`：

```powershell
.\.venv\Scripts\python.exe .opencode/skills/my-paper-search/scripts/search_all.py --query "factoryless goods producers" --sources arxiv,scholar,wos,openalex,crossref,aminer --limit 20 --from-year 2020
```

`--sources` 默认 `arxiv,scholar,wos`；支持六个 API 来源，CNKI 使用已有独立浏览器脚本。每源只取一页，最多 20 条，避免默认消耗大量配额。运行后以打印的批次目录为准。

- `raw/*.json`、`raw/*.xml`：API 响应正文，保存前移除凭据；不是请求头或登录记录。
- `<source>.raw.csv`：每源未去重记录，成功零命中时只有表头。缺密钥或失败不创建假的成功文件。
- `all_raw.csv`：完整的未去重标准记录，保留来源、原检索词、实际检索式、获取时间和 `record_id`，是初筛输入。
- `papers_unique.csv`：保守去重后的阅读清单，附各来源与原始记录 ID；不覆盖原始文件。
- `comparison.md`：批次对比，包含命中数、实际条数、摘要/被引字段覆盖、样本独有文献举例。
- `run.json`：每源成功、零命中、缺密钥、失败及整个批次的完整/部分完成状态。

原文件 `lesson2/my_arxiv.csv`、`my_scholar.csv` 等继续可用，它们是单源客户端的既有导出，不应补造为本次未去重原始响应。

统一入口退出码：0 表示有可用阶段成果且没有请求失败；仍需检查 `run.json` 中是否因缺密钥而为 `partial`。1 表示没有任何来源成功；2 表示至少一个来源请求/解析失败。WoS 尚未开通时，保留明确的缺项，不能声称课堂三源均完成。

## 2. 去重与对比

按 DOI → 去版本 arXiv ID → 精确规范化题名依次匹配。不同 DOI 等强标识发生冲突时保留为不同记录，避免经由缺失 DOI 的第三条记录错误合并。规范化题名匹配允许最多一年发表年份差异，近似题名、版本和译名需人工核对。

“独有文献”仅指本批次成功来源的样本中未出现，不是数据库的绝对覆盖率。同一关键词在各 API 中字段、分词、日期和排序可能不同；arXiv 按提交日期过滤，其他来源多按出版年份/日期过滤，保留这种差异。AMiner 被引区间与精确被引量分列。

## 3. 先定标准，再做元数据预筛

复制 `screening-criteria.example.json`，由研究者确定主题、年份、文献类型及纳排条件，确认后再设 `confirmed_by_user=true`。当前项目已根据用户回复保存 `lesson2/factoryless-screening-criteria.json`，范围是 2020 年起的无工厂生产商统计核算、产业分类和相关贸易统计，并包括官方指南、工作论文和学术论文。

将下面的 `批次目录` 替换为实际目录：

```powershell
.\.venv\Scripts\python.exe .opencode/skills/my-paper-search/scripts/screen_papers.py prepare --input 批次目录/all_raw.csv --criteria lesson2/factoryless-screening-criteria.json --output 批次目录/screened_library.csv
```

程序只根据标题、完整摘要、年份、出版类型给出可重复的元数据建议；不把 Scholar snippet 当完整摘要。不符合年份或明确排除类型时标 `拟排除`；主题和核算关联、出版类型均有证据时标 `拟纳入`；不足以判断时标 `待定`。所有标签均需研究者复核，不是全文评审或最终纳入。

程序拒绝覆盖已有筛选/抽查表，防止清除人工意见。标准调整后创建新版本文件、新的筛选输出，保留旧版以供比较。

## 4. 可选抽查（本次已取消）

2026-12-02，用户表示“这十条不要了，文献量够了”，因此撤掉本批次十条抽查表及统计文件，不再列为待办，也不继续追加文献。现有 80 条原始记录、67 篇候选及预筛库保留。

筛选命令默认不生成抽查样本。仅在以后用户明确要求时才指定可选 `--audit-output`，人工意见不冒填。本次取消抽查不等于已经完成或通过人工复核。

## 5. 新会话触发与同座互测

`examples/trigger-cases.json` 提供三种正向说法和两种排除说法。每次正向测试在新的 OpenCode 会话中进行，确认是否加载 `my-paper-search`，并记录实际会话、是否自动触发、有没有重新编造脚本。明确点名技能只能证明显式加载，不能充当自动触发成功。

填写项目的 `lesson2/trigger-test-record.csv`；同座测试需要在对方机器上真实执行，不能用 Python 单元测试或技能发现列表替代。课上要求的三组至少两组触发，须由真实记录支持。初始状态均为 `not_run`。

## 6. 离线验证与局限

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s .opencode/skills/my-paper-search/scripts -p test_search_pipeline.py -v
.\.venv\Scripts\python.exe -m unittest discover -s lesson2 -p test_paper_search.py -v
```

跨项目测试会复制脚本到一个没有 `AGENTS.md` 或 `lesson2` 的临时项目，检查统一入口和根目录定位。它证明模块可加载，不证明新电脑已安装依赖或网络/密钥可用。新项目仍需安装 Python 依赖并自行配置凭据；不要复制 `.venv`、真实 `.env` 或 CNKI 浏览器登录配置。
