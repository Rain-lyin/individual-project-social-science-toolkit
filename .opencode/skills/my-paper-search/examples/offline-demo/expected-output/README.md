# offline-demo 预期输出说明

> **合成数据声明：本目录全部为合成测试数据的输出，仅用于演示数据结构与工作流，不构成真实研究证据，不得用于正式学术引用。**

本目录由 `my-paper-search` 的现有离线脚本实际生成，运行环境为项目 `.venv`（Python 3.13.17）、`-X utf8 -B`；未联网、未使用 API Key、未调用真实数据库或模型。

## 文件对应关系

| 实际文件 | 对应建议名称/用途 | 说明 |
|---|---|---|
| `deduplication/papers_unique.csv` | 去重后文献（建议的 `deduplicated.csv`） | 7 条原始记录合并为 6 项唯一文献；保留来源/匹配/身份字段 |
| `deduplication/all_records_clustered.csv` | 去重簇全表 | 保留全部原始记录与簇/重复关系 |
| `deduplication/paper_identity_registry.csv` | 稳定编号登记表 | 演示稳定 `paper_id` 的生成与复用结构 |
| `deduplication/dedup_report.md`、`dedup_summary.json` | 去重审计摘要 | 统计原始 7 条、唯一 6 项、重复 1 项、多记录簇 1 个 |
| `screening/screening_rules.csv` | 规则预筛结果（建议的 `screening-results.csv`） | 6 项唯一文献的逐篇规则建议、方向、B 分类、证据片段和理由 |
| `screening/screening_summary.md`、`screening_summary.json` | 预筛汇总 | 拟纳入 1、拟排除 1、待定 4；规则版本 1.8.1；人工列全部为空 |
| `literature/literature.csv`、`.md`、`.ris`、`.bib` | 全部去重文献导出 | 共 6 条，演示 CSV、Markdown、RIS、BibTeX 四种格式 |
| `literature/included.csv`、`.md`、`.ris`、`.bib` | 仅 `拟纳入` 导出 | 共 1 条（`SYN-R04`，B1候选），仍待人工复核 |

## 可移植性处理

脚本生成的 `deduplication/dedup_summary.json` 和 `dedup_report.md` 原本记录了本机绝对输入/登记表路径；为便于公开示例和跨机器阅读，这两个审计文件中的演示目录绝对路径已统一替换为 `<demo>/` 占位路径，统计数字和业务字段保持不变。其余脚本输出未改动内容。

## 不要误用

- 文件中的 `Synthetic study`、`(fictional)`、`example.invalid`、空的 DOI 字段和 `SYN-*` 编号均用于标记合成数据；不存在真实论文、真实作者结论、真实 DOI、期刊卷期或实证发现。
- `screening_criteria.json` 中的 `confirmed_by_user: true` 是合成演示的运行开关，`confirmation_note` 已注明并非真实用户批准；`screening_rules.csv` 的 `human_decision`、`human_reason`、`human_reviewed_at` 全部为空。
- `B1候选` 不是已经核实的 B1；需回全文核对分子、分母、公式和页码。
- 本目录不包含真实检索结果；如需重新生成，请按 [案例 README](../README.md) 的离线命令操作。
