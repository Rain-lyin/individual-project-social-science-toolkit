# 文献来源实测对比

- 原检索词：`household income consumption structure upgrading`
- 批次开始：2026-12-29T16:21:26+00:00
- 每源最多：5 条
- 各 API 的分词、字段和排序不同；同一关键词不代表完全相同检索语义。
- 以下独有数量仅针对本批次已成功获取的样本，不代表整个数据库的覆盖率。

| 来源 | 状态 | API 报告命中数 | 原始条数 | 去重论文数 | 有精确被引数 | 有被引区间 | 有完整摘要 | 本批次独有 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| openalex | success | 73834 | 5 | 5 | 5 | 0 | 5 | 4 |
| crossref | success | 1184057 | 5 | 5 | 5 | 0 | 3 | 4 |

## 各源在本批次的独有文献举例

- openalex：Digital inclusive finance and rural consumption structure – evidence from Peking University digital inclusive financial index and China household finance survey；INCOME INEQUALITY, HOUSEHOLD CONSUMPTION AND CO2 EMISSIONS IN CHINA；SYMPTOMS OF UPGRADING CONSUMPTION IN RURAL HOUSEHOLDS
- crossref：Research on the Upgrading of Household Cultural Consumption Based on Income Distribution Changes；The Influence of Digital Economy Development and Household Consumption Upgrading on Industrial Structure Upgrading；Driving Consumption Growth: How Media Convergence Shapes Household Consumption and Consumption Upgrading

## 去重与统计口径

- 顺序：DOI → 去版本 arXiv ID → 精确规范化题名；不同 DOI 等强标识冲突时不自动合并。
- 保留所有原始记录在 all_raw.csv；papers_unique.csv 仅用于去重后的阅读清单。初筛原料使用 all_raw.csv。
- 不对模糊近似题名自动合并；书籍版本、译名、年份差异和潜在重复仍需人工核查。
- AMiner 被引区间单列，不换算为精确被引次数；不同来源的被引数不直接作同口径比较。
- Crossref 当前客户端只请求部分字段，摘要缺失反映本次导出，不表示 Crossref 永远不提供摘要。
- API 报告总数可能为估计、截断上限或随时间变化；实际保存条数以原始 CSV 为准。

