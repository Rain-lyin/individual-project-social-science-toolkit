# review-gen 最小案例：合成主题文献综述

> **本案例使用合成测试数据，仅用于演示工具操作、数据结构和科研工作流，不构成真实研究证据，不得用于正式学术引用。**

本案例使用 5 篇合成文献 `SYN-R01`–`SYN-R05`（与 `my-paper-search` 离线案例及 `gap-analysis` 案例使用同一套合成编号、题名、主题和变量设定），演示 `review-gen` 从文献池、合成笔记到主题分类、大纲、综述片段和审批清单的静态预期输出。

> **状态说明**：本案例的 `expected-output/` 是**静态预期示例**，不是正式 `review/` 工作目录，不是已通过四道人工闸口的稿件，也没有写入正式 `state.json` 或 `decisions.md`。所有审批状态均为待确认/未批准。

## 1. 目录结构

```text
examples/minimal-case/
├── README.md
├── input/
│   ├── research-topic.md            # 合成研究主题与范围
│   ├── literature-pool.md           # SYN-R01–SYN-R05 文献池
│   └── notes/
│       ├── SYN-R01.md               # 收入增长与消费水平
│       ├── SYN-R02.md               # 收入分配与消费结构（地区面板）
│       ├── SYN-R03.md               # 数字支付与消费升级（机制线索）
│       ├── SYN-R04.md               # 消费结构升级测度（B1 候选线索）
│       └── SYN-R05.md               # 收入组/城乡与消费结构
└── expected-output/
    ├── thematic-classification.md   # 主题分类、共同点与差异
    ├── outline.md                   # 概念中心综述大纲（静态）
    ├── review-excerpt.md            # 带题名锚点的综述片段（静态）
    └── approval-checklist.md        # 四道人工闸口检查清单（全部待确认）
```

## 2. 输入材料

- `input/research-topic.md`：合成研究主题“居民收入增长与家庭消费结构升级”和范围、证据口径。
- `input/literature-pool.md`：5 篇合成文献的题名、年份（虚构）、数据类型、方法、变量和证据边界；`SYN-R06` 是前序检索案例中的无关记录，不进入本池。
- `input/notes/SYN-R01.md`–`SYN-R05.md`：每篇包含文献编号、完整合成题名、研究问题、研究对象、数据类型、研究方法、核心变量、模拟研究结论、研究局限和证据边界。
- 所有材料均无真实作者、DOI、期刊卷期、页码或全文；不得把这些合成摘要/笔记当真实文献。

## 3. 预期输出

| 文件 | 内容 |
|---|---|
| `expected-output/thematic-classification.md` | 将 5 篇合成文献归入 5 个主题维度，列出共同点、差异和不能直接合并之处 |
| `expected-output/outline.md` | 以概念问题为中心的 6 节大纲，含每节支持来源覆盖表；未获 G-纳入/G-大纲批准 |
| `expected-output/review-excerpt.md` | 一段只引用合成池的综述片段，使用完整合成题名的题名引用锚点（`cite` 语法），并附锚点—编号对照；明确待审 |
| `expected-output/approval-checklist.md` | 四道闸口 `inclusion → outline → citations → final` 的到达条件、用户检查项、决定、停止与失效处理；当前全部未批准 |

## 4. 如何发起与阅读

在 OpenCode 会话中加载或请求 `review-gen`，可以把本案例作为“只读演示材料”提出任务：

```text
请使用 review-gen 的这个合成最小案例，按以下步骤说明并演示：
1. 阅读 input/research-topic.md、input/literature-pool.md 和 input/notes/ 下 5 篇合成笔记；
2. 给出主题分类和共同点/差异（不要引入池外文献）；
3. 说明四道人工闸口各自需要我检查什么、作出什么决定；
4. 展示到 G-纳入之前停止的状态。
这是合成教学案例，不是正式综述；在我明确确认纳入范围前不要进入正式大纲或写作。
```

若要检查 `workflow.py` 的闸口机制，只能在**项目外隔离临时目录**使用合成 fixture，不要对本项目正式 `review/` 目录运行或写入。本项目验证时在临时目录执行了 `workflow.py --root <临时目录>/review init`（成功）以及未审批的 `check --stage draft` / `check --stage final`，两者均按预期失败并提示缺失 `inclusion`、`outline` 等人工闸口；这验证了“未经批准不能进入下一阶段”，并不代表本案例已完成正式审批。

## 5. 四道人工闸口（本案例当前状态）

| 闸口 | 到达条件 | 用户需要检查 | 需要作出的决定 | 未通过/变化后的处理 |
|---|---|---|---|---|
| `inclusion` | 有文献池、范围、拟纳入/待定/排除理由 | 合成材料不能作为真实证据；真实使用时须核对题名、作者、年份、版本、全文与纳入标准 | 是否批准纳入清单 | 未批准则停在此处；`corpus/source_registry.json` 改变后原批准失效，需重新确认 |
| `outline` | `inclusion` 已获真实用户批准，有证据卡与大纲 | 是否围绕概念问题、来源覆盖是否充分、是否超出池外 | 是否批准大纲 | 未批准不写正文；`outline.md` 改变使后续依赖失效 |
| `citations` | 大纲已批准，草稿/证据定位可用 | 关键论断是否有原文支持、题名锚点是否在白名单内 | 是否确认引用核验结果 | 引用不成立或产物改变则停在此处，不能删错引掩盖 |
| `final` | 前三道有效、审阅/格式检查齐全 | 稿件、四准则审阅意见、未决问题；Word 还需格式与逐页检查 | 接受、修改或暂停 | 未批准不标终审；绑定文件变化导致批准失效 |

完整检查清单见 [expected-output/approval-checklist.md](expected-output/approval-checklist.md)。本案例没有真实 `state.json`、`memory/decisions.md` 或任何 `approved` 记录；不得把合成清单写进正式审批记录。

## 6. 验证方式与已知限制

- **验证状态**：B（文件/结构/链接检查通过）+ 局部 A（`workflow.py init` 及未审批拦截已在项目外临时目录实际运行）；内容输出为静态演示（C）。未调用真实模型、Zotero、Agent、网络或 Word 渲染。
- **已检查**：所有合成编号 `SYN-R01`–`SYN-R05` 与 `my-paper-search` 案例及 `gap-analysis` 案例一致；`review-excerpt.md` 仅引用这 5 篇合成题名；本案例无真实 DOI、真实作者、期刊卷期或页码。
- **未验证**：正式 `review-gen` 多 Agent 编排、真实证据卡、真实 Zotero 只读 MCP、真实引用编译/终审、Word 排版与逐页检查；完整流程需要真实研究材料、真实用户审批和外部环境。
- 本案例也没有自动生成 `gap-analysis` 所需的 `90-final.md` 等正式文件；进入缺口分析前需按 [gap-analysis 案例](../../../gap-analysis/examples/minimal-case/README.md) 进行人工整备。

上接 [review-gen README](../../README.md)；统一环境见 [环境配置指南](../../../../../docs/skill-environment.md)，各 Skill 案例导航见 [最小使用案例](../../../../../docs/skill-examples.md)。
