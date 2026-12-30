# 最小可运行案例：Household income and consumption structure

- **主题**：Household income and consumption structure（居民收入与消费结构升级课题的最小演示）
- **来源**：OpenAlex + Crossref（均无需商业订阅/API Key；不使用 SerpAPI、WoS、AMiner）
- **规模**：1 条英文查询；每个来源 5 条（`--limit 5`）；从输入配置到来源对比报告、去重、规则预筛与导出全流程
- **年份**：`from_year = 2015`
- **预筛标准**：复制自课程主题配置的 `criteria`；仅作规则演示，`confirmed_by_user=true` 只表示演示标准已给定，不是人工纳排结论

## 运行步骤（从项目根目录）

```powershell
.\.venv\Scripts\python.exe .opencode\skills\my-paper-search\scripts\research_search.py `
  --config .opencode\skills\my-paper-search\examples\minimal-case\config.json `
  --sources openalex,crossref --limit 5 `
  --output-dir .opencode\skills\my-paper-search\examples\minimal-case\output
```

重新聚合（不调用网络）：

```powershell
.\.venv\Scripts\python.exe .opencode\skills\my-paper-search\scripts\research_search.py `
  --config .opencode\skills\my-paper-search\examples\minimal-case\config.json `
  --sources openalex,crossref --limit 5 --aggregate-only `
  --output-dir .opencode\skills\my-paper-search\examples\minimal-case\output
```

## 输入

- `config.json`：主题、查询 `household income consumption structure upgrading`、来源 `["openalex","crossref"]`、`limit_per_source=5`、`from_year=2015`、`criteria`（主题词/收入词/A-B词/排除词等）。

## 输出（真实运行生成，位于 `output/`）

- **来源对比报告**：`output/raw-results/queries/MIN-A-en-1/api/comparison.md`（逐源条数、DOI/摘要覆盖、本批独有论文、跨源重叠等）
- 原始响应与逐源 CSV：`output/raw-results/queries/MIN-A-en-1/api/raw/{openalex,crossref}.json`、`openalex.raw.csv`、`crossref.raw.csv`、`all_raw.csv`
- 聚合原始表：`output/raw-results/aggregate-<UTC>/all_raw.csv`
- 去重：`output/deduplication/{all_records_clustered.csv,papers_unique.csv,dedup_report.md,dedup_summary.json,...}`
- 规则预筛：`output/screening/{screening_rules.csv,screening_summary.md,screening_summary.json}`
- 导出：`output/literature/literature_all.{csv,md,ris,bib}` 与 `literature_included_pending.*`

## 本次真实运行结果（2026-12-29 UTC，见证据目录 `logs/minimal-case.log`）

- OpenAlex：success（5 条）；Crossref：success（5 条）；合计原始 10 条。
- 批次内去重后：9 篇（1 条重复被合并）；无历史参考池（配置未设置 `reference_pools`，全部标记“全新”）。
- 规则预筛：拟纳入 3、拟排除 3、待定 3；方向 A 3 篇、未分类 6 篇；无非B/A/B 分层命中（B 类均为“非B/未识别”）。
- 演示候选（规则口径，非人工结论）：
  - P0001（OpenAlex，2022）Impact of rural residents' income on consumption upgrading…，DOI `10.1201/9781003304791-40`，方向 A、拟纳入；
  - P0005（OpenAlex，2021）Effect of Chinese industrial structure upgrading on household consumption structure…，DOI `10.1088/1742-6596/1941/1/012015`，方向 A、拟纳入；
  - P0003（OpenAlex，2017）INCOME INEQUALITY, HOUSEHOLD CONSUMPTION AND CO2 EMISSIONS IN CHINA，DOI `10.1142/s0217590817400239`，方向 A、拟纳入（规则命中收入+消费结构，但主题为 CO2 排放，需人工复核——体现规则预筛局限）。

## 说明

- 本案例不使用任何付费/需 Key 来源；CNKI 需可见浏览器与人工登录等待，不放进最小自动化案例（其真实运行见 `configs/consumption-upgrading-research.json` 的正式批次）。
- 结果只代表本查询、本日样本；不可当作完整文献综述或人工纳入结论。
