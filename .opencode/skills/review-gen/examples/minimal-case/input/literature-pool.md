# 合成文献池：SYN-R01–SYN-R05

> **本案例使用合成测试数据，仅用于演示工具操作、数据结构和科研工作流，不构成真实研究证据，不得用于正式学术引用。**

本文件是 `review-gen` 示例的候选文献池和来源登记演示；**没有真实论文、作者、DOI、期刊卷期或全文**。所有题名以 `Synthetic study` 开头，作者统一为 `SYN-Rxx Synthetic Research Team`，数据与结论均为模拟。该池尚未经过真实用户 G-纳入审批，不能当作已纳入文献池。

| 编号 | 完整合成题名 | 年份 | 数据类型 | 研究方法 | 核心变量 | 合成摘要/笔记 | 证据边界 |
|---|---|---:|---|---|---|---|---|
| SYN-R01 | Synthetic study SYN-R01: Household income growth and household consumption level | 2024 | 合成家庭面板 | 面板固定效应（模拟） | 家庭收入增长；家庭总消费支出（消费水平） | `notes/SYN-R01.md` | 仅合成摘要/笔记；未读全文；不能证明真实效应 |
| SYN-R02 | Synthetic study SYN-R02: Income distribution and household consumption structure in a fictional regional economy | 2023 | 合成地区面板 | 面板回归（模拟） | 收入分配指标；家庭消费结构指标 | `notes/SYN-R02.md` | 仅合成摘要/笔记；地区层面；未读全文 |
| SYN-R03 | Synthetic study SYN-R03: Digital payments and household consumption upgrading in a fictional survey | 2024 | 合成家庭调查（横截面） | 中介/机制分析（模拟） | 数字支付使用；交易成本；家庭消费升级 | `notes/SYN-R03.md` | 仅合成摘要/笔记；横截面；未读全文 |
| SYN-R04 | Synthetic study SYN-R04: Education, culture and entertainment expenditure share as a measure of household consumption structure upgrading | 2022 | 合成家庭预算调查 | 测度/指标分析（模拟） | 教育文化娱乐支出占家庭消费总支出比例；消费结构升级指标 | `notes/SYN-R04.md` | 仅合成摘要/笔记；测度演示；未读全文；不得称已核实 B1 |
| SYN-R05 | Synthetic study SYN-R05: Income groups and household consumption structure: a fictional urban-rural comparison | 2021 | 合成城乡比较（横截面） | 分组比较/描述性分析（模拟） | 收入组（分组变量）；城乡；家庭消费结构 | `notes/SYN-R05.md` | 仅合成摘要/笔记；收入仅作分组；未读全文 |

## 合成材料排除说明

`SYN-R06`（企业财务杠杆与投资）是 `my-paper-search` 离线示例中的无关记录，不属于本综述主题池；本示例不把它作为证据。`SYN-R01`–`SYN-R05` 的编号、题名和核心变量与 `my-paper-search` 离线案例保持一致，便于展示“检索记录 → 人工登记 → 综述证据整理”的衔接。

## 来源登记字段说明（供研究者替换成真实材料时参考）

正式 `review-gen` 通常需要 `review/corpus/source_registry.json` 中的完整题名和 `reference` 字段；本示例为合成材料，未写入正式 `review/`，也不提供可被编译为真实引用列表的注册表。实际使用时请将真实文献题名、作者、年份、来源、版本和原文位置填入对应材料，并完成 G-纳入审批。
