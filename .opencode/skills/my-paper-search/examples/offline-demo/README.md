# my-paper-search 最小离线案例（offline-demo）

在项目根目录运行 `python -X utf8 -B .opencode/skills/my-paper-search/scripts/offline_demo.py` 即可离线验证去重、预筛和四种导出。默认使用临时目录。要留存演示结果可追加 `--output-dir demo-01`，需指定未使用过的目录。完整检索和浏览器测试仍需安装依赖。

> **合成数据声明：本案例使用合成测试数据，仅用于演示工具操作、数据结构和科研工作流，不构成真实研究证据，不得用于正式学术引用。**

本案例演示如何在不联网、不调用任何真实文献数据库的前提下，用 `my-paper-search` 的现有离线脚本完成**去重、规则预筛选和导出**。案例中的 7 条记录均为虚构（6 项合成文献 `SYN-R01`–`SYN-R06`，其中 `SYN-R01` 重复一次）；所有标题以“Synthetic study”开头，刊名含 `(fictional)`，不包含真实 DOI，URL 仅使用保留域名 `example.invalid`。

## 1. 这个案例展示什么

- 一组含重复记录、无关记录、边界记录的合成文献输入；
- 用 `deduplicate_literature.py` 将 7 条原始记录合并为 6 项唯一文献，并保留重复簇记录；
- 用 `screen_literature.py` 按示例标准生成规则建议（1 条 `拟纳入`、1 条 `拟排除`、4 条 `待定`；`human_decision` 保持为空）；
- 用 `export_literature.py` 导出 CSV、Markdown、RIS、BibTeX 文件；
- 展示哪些记录需要人工复核，以及规则建议不等于人工纳入。

本案例**没有执行任何文献检索**，也不访问 Google Scholar、OpenAlex、Crossref、Web of Science、AMiner、CNKI 或任何其他网络服务；它只处理已保存的合成 CSV。

## 2. 目录结构

```text
examples/offline-demo/
├── README.md                         # 本文件
├── input/
│   ├── search-topic.md               # 合成研究主题、关键词与检索策略设计
│   ├── synthetic-records.csv         # 7 条合成记录（6 项唯一文献）
│   └── screening-criteria.json       # 合成演示用筛选标准与规则词表
└── expected-output/
    ├── README.md                     # 实际输出文件说明
    ├── summary.md                    # 去重/预筛结果摘要与人工复核清单
    ├── deduplication/                # 去重实际输出
    ├── screening/                    # 规则预筛实际输出
    └── literature/                   # CSV/Markdown/RIS/BibTeX 实际导出
```

## 3. 输入材料

### 3.1 `synthetic-records.csv`

采用 `search_pipeline.RAW_FIELDS` 兼容的 CSV 字段结构，至少包含 `title`、`authors`、`year`、`venue`、`doi`、`source_id`、`abstract`、`url`、`source`、`retrieved_at`、`work_type`、`record_id` 等字段。7 条记录的设计如下：

| 合成文献 | 记录/来源 | 设计意图 |
|---|---|---|
| `SYN-R01` | REC-001 / OpenAlex；REC-002 / Crossref（重复） | 收入增长与家庭消费水平（主题词相关，但仅作为待人工判断的边界示例） |
| `SYN-R02` | REC-003 / Crossref | 收入分配与家庭消费结构（区域面板；收入角色不明确） |
| `SYN-R03` | REC-004 / OpenAlex | 数字支付与家庭消费升级（无收入变量的边界记录） |
| `SYN-R04` | REC-005 / Crossref | 教育文化娱乐支出占家庭消费总支出比例作为消费结构升级测度（B1 候选） |
| `SYN-R05` | REC-006 / OpenAlex | 收入分组与消费结构（收入仅作分组变量） |
| `SYN-R06` | REC-007 / Crossref | 企业财务杠杆与投资（明显无关记录，用于演示排除） |

### 3.2 `screening-criteria.json`

该文件复制了本项目规则预筛的参数结构（年份、主题词、A 子类、B 口径、排除语境等），但使用新的 `id: synthetic-offline-demo`。其中：

```json
{
  "synthetic": true,
  "confirmed_by_user": true,
  "confirmation_note": "SYNTHETIC DEMO ONLY: this switch enables rule-based screening for the offline example; it is not a real user approval or formal review decision."
}
```

`confirmed_by_user` 在这里**只是让合成演示可运行规则筛选的开关**，不代表任何真实用户批准；对应输出中的 `human_decision`、`human_reviewed_at` 等人工列全部为空。正式使用时，研究者必须先确认自己的纳入/排除标准；未确认时脚本对结果只给 `待定`。

## 4. 离线运行命令

以下命令在项目根目录执行，只用现有脚本处理本案例的合成 CSV；不需要 API Key，不需要浏览器，不联网。运行前请确认 `.venv` 已安装 [requirements.txt](../../requirements.txt)，并使用 `-X utf8 -B` 避免 Windows 编码问题和字节码缓存。

```powershell
# 1) 去重：7 条原始记录 -> 6 项唯一文献，并生成重复簇/登记表
.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\my-paper-search\scripts\deduplicate_literature.py `
  --input .opencode\skills\my-paper-search\examples\offline-demo\input\synthetic-records.csv `
  --config .opencode\skills\my-paper-search\examples\offline-demo\input\screening-criteria.json `
  --output-dir .opencode\skills\my-paper-search\examples\offline-demo\expected-output\deduplication

# 2) 规则预筛：对去重后的唯一文献生成规则建议
.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\my-paper-search\scripts\screen_literature.py `
  --input .opencode\skills\my-paper-search\examples\offline-demo\expected-output\deduplication\papers_unique.csv `
  --config .opencode\skills\my-paper-search\examples\offline-demo\input\screening-criteria.json `
  --output-dir .opencode\skills\my-paper-search\examples\offline-demo\expected-output\screening

# 3) 导出全部去重文献（CSV/Markdown/RIS/BibTeX）
.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\my-paper-search\scripts\export_literature.py `
  --input .opencode\skills\my-paper-search\examples\offline-demo\expected-output\screening\screening_rules.csv `
  --output-dir .opencode\skills\my-paper-search\examples\offline-demo\expected-output\literature `
  --prefix literature

# 4) 只导出规则建议为“拟纳入”的记录（仍待人工复核）
.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\my-paper-search\scripts\export_literature.py `
  --input .opencode\skills\my-paper-search\examples\offline-demo\expected-output\screening\screening_rules.csv `
  --output-dir .opencode\skills\my-paper-search\examples\offline-demo\expected-output\literature `
  --decisions 拟纳入 --prefix included
```

这些命令会在 `expected-output/` 下写入结果；如果输出目录已包含同名文件，请先备份或换用新输出目录。若只复制本案例目录到新位置，按实际相对路径替换命令中的输入/输出路径即可。

## 5. 预期输出与实际验证结果

本案例已在项目虚拟环境中实际离线运行通过（状态 A；未联网、未调用真实 API/模型/Zotero）。实际结果：

| 指标 | 实际结果 |
|---|---|
| 原始记录数 | 7 |
| 去重后唯一文献 | 6（`SYN-R01` 的两条记录合并；去重删除/合并 1 条） |
| 重复簇 | 1 个多记录簇，来源为 openalex/crossref |
| 规则预筛输入 | 6 项唯一文献 |
| 规则建议分布 | `拟纳入` 1、`拟排除` 1、`待定` 4 |
| 方向分布 | A 方向 2（其中 A4 1、A5 1）、B 方向 1（`B1候选` 1）、未分类/非A 4 |
| 人工列 | `human_decision` 等全部为空；无真实人工审批记录 |
| 导出格式 | CSV、Markdown、RIS、BibTeX（全部 6 条 + 仅 `拟纳入` 1 条） |

详细预期输出在 [expected-output/README.md](expected-output/README.md) 和 [expected-output/summary.md](expected-output/summary.md)。

## 6. 需要人工复核的记录

| 合成文献 | 规则结果 | 为什么需要人工复核 |
|---|---|---|
| `SYN-R01` | 待定 | 标题匹配消费主题，但主题是消费水平而非消费结构；规则无法确认收入对消费结构的作用，需要研究者判断是否纳入及是否与结构升级问题相关 |
| `SYN-R02` | 待定（A5） | 涉及收入分配和消费结构，但收入的具体角色不明确；需读摘要/全文确认 |
| `SYN-R03` | 待定 | 涉及数字支付和消费升级，但没有收入变量，是否属于本综述范围由研究者决定 |
| `SYN-R04` | 拟纳入（B1候选） | 规则只做句级判断；“B1候选”不等于已确认为 B1，必须取全文核对分子、分母、公式、页码和单列测度 |
| `SYN-R05` | 待定（A4） | 收入只作为分组变量，不是核心解释变量；需判断是否作为异质性/背景文献 |
| `SYN-R06` | 拟排除 | 明显不相关（企业财务杠杆），可抽查确认排除；规则建议仍不是最终人工决定 |

**规则预筛的 `拟纳入` 只是候选；最终纳入/排除、全文阅读和证据判断由研究者负责。**

## 7. 输出格式说明

- `expected-output/deduplication/`：去重后的 `papers_unique.csv`、记录簇 `all_records_clustered.csv`、去重报告、身份登记表、冲突/关系标记等。
- `expected-output/screening/`：`screening_rules.csv`（逐篇规则建议、方向/B 分类、证据片段和决策理由）、`screening_summary.md/json`。
- `expected-output/literature/`：`literature.csv/md/ris/bib`（全部去重记录）和 `included.csv/md/ris/bib`（按 `拟纳入` 过滤的待复核记录）。
- CSV 使用 UTF-8-BOM 便于常见表格软件读取；Markdown、RIS、BibTeX 均为 UTF-8 文本。缺失字段留空，不编造。实际输出文件以 `expected-output/README.md` 为准。

## 8. 与真实检索、review-gen 的关系

- 本案例不调用任何检索来源；真实检索请回到 [技能 README](../../README.md) 的来源表和命令，在获得网络/账户授权后自行执行。
- 本案例的合成文献不是 `review-gen` 正式文献池；若要把真实的 `my-paper-search` 结果交给 [review-gen](../../../review-gen/README.md)，仍需人工核对元数据/全文、建立语料登记与证据卡，并通过 `review-gen` 的 G-纳入审批。不存在自动无缝转换。
- 统一示例导航与三工具衔接见 [社科研究AI工具箱最小使用案例](../../../../../docs/skill-examples.md)；环境与依赖见 [环境配置指南](../../../../../docs/skill-environment.md)。
