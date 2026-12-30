# gap-analysis 最小案例：合成文献池中的候选研究缺口

> **本案例使用合成测试数据，仅用于演示工具操作、数据结构和科研工作流，不构成真实研究证据，不得用于正式学术引用。**

本案例沿用 `review-gen` 合成案例的 5 篇合成文献 `SYN-R01`–`SYN-R05`、相同题名、研究方法、局限和主题，构造 `review/10-pool.md`、`review/30-notes/` 与 `review/90-final.md` 的合成上游材料，并展示 3 个**待裁决候选缺口**的静态预期输出、证据表和人工裁决模板。

> **边界**：所有候选默认 **待裁决**，不是已确认的客观研究空白；本案例没有进行真实池外检索，没有读取真实全文，没有 Zotero/全文索引，没有运行真实 Agent，也没有写入正式 `gap-analysis/` 工作目录或 `state.json`。

## 1. 目录结构

```text
examples/minimal-case/
├── README.md
├── input/
│   └── review/
│       ├── 10-pool.md               # 合成纳入池（5 篇，规模不足）
│       ├── 30-notes/                # SYN-R01–SYN-R05 合成笔记
│       │   ├── SYN-R01.md
│       │   ├── SYN-R02.md
│       │   ├── SYN-R03.md
│       │   ├── SYN-R04.md
│       │   └── SYN-R05.md
│       └── 90-final.md              # 合成综述终稿材料（演示用，不是正式终审通过稿）
└── expected-output/
    ├── candidate-gaps.md            # 3 个候选缺口，全部待裁决
    ├── evidence-table.md            # 合成池内证据、推断、限制与待核查项
    └── decision-template.md         # 人工逐条裁决格式模板（非批准记录）
```

## 2. 前置材料

本案例模拟正式 `gap-analysis` 所需的上游材料角色：

| 正式流程角色 | 本案例对应文件 | 说明 |
|---|---|---|
| `review/10-pool.md` | `input/review/10-pool.md` | 5 篇合成文献的纳入池清单；明确标注规模不足，不能凑数 |
| `review/30-notes/` | `input/review/30-notes/SYN-R01.md`–`SYN-R05.md` | 逐篇合成笔记，含研究对象、方法、核心变量、模拟结论、研究局限和证据边界；与 `review-gen` 案例逐字一致 |
| `review/90-final.md` | `input/review/90-final.md` | 合成综述材料，汇总主题、对比、池内未见线索和局限；不是正式终审通过论文 |
| `gap-analysis/PROGRESS.md`、`state.json`、`memory/` | 本案例未创建正式状态 | 示例不写入正式工作目录，不伪造既有裁决或进度 |

**替换成自己的研究材料**：按以上文件角色放入自己真实项目的纳入池、逐篇笔记和综述终稿；不要复制本案例的合成编号、模拟结论或任何历史项目特有别编号作为固定输入。正式启动前核验材料完整性、实际纳入池规模、语言与 Zotero/全文索引可用性；缺失时按规范记录，不用候选 CSV 冒充纳入池。

## 3. 候选研究缺口（全部待裁决）

本案例从合成池内选择了 3 个候选，分别覆盖题目要求的三个方向：

| 候选 ID | 候选方向 | 初步类型（待核验） | 主要合成证据 | 人工状态 |
|---|---|---|---|---|
| CAND-01 | 收入增长对“消费结构升级”的直接证据，及其与“消费水平”的口径区分 | 知识真空（初步；可能涉及评价真空/测度差异） | SYN-R01、SYN-R02、SYN-R04、SYN-R05 | 待裁决 |
| CAND-02 | 地区收入分配指标与家庭消费结构之间的数据层级差异 | 方法冲突（初步；数据层级/生态推断） | SYN-R01–SYN-R05 | 待裁决 |
| CAND-03 | 数字支付/交易成本机制与收入分配位置、收入群体异质性的结合 | 理论应用真空（初步；待核验） | SYN-R01–SYN-R05 | 待裁决 |

每个候选的完整字段（名称、类型、池内证据、对应编号、推断过程、证据限制、需进一步核查、可提出的研究问题、人工裁决状态）见 [expected-output/candidate-gaps.md](expected-output/candidate-gaps.md)，逐条证据与限制见 [expected-output/evidence-table.md](expected-output/evidence-table.md)。

**重要声明**：

- 这 3 个候选仅由 5 篇合成材料启发，**没有完成真实池外检索、反证/最近邻对比或人工裁决**；
- 样例池没有覆盖某一问题，**不能据此断言整个学术领域从未研究过该问题**；
- 不得把候选缺口直接标为正式通过、已确认研究空白或正式研究结论；
- `expected-output/decision-template.md` 中的决定和原话均为占位符，没有任何真实的 `agree/overturn/revise` 或 `approved` 记录。

## 4. 三阶段流程与人工闸口

```text
启动检查（W3 资产/进度/范围/语言）
  → extraction（候选/六类型/锚点/信号）
  → verification（池内回查；如获授权再做池外反证/最近邻；三档判定）
  → reconnaissance（数据/方法/时间/伦理可行性；MVR；贡献高度）
  → 末端人工逐条裁决（gap 闸口）
  → audit-scribe 留痕/定稿 → 可衔接 proposal-gen
```

- **阶段顺序**：`extraction → verification → reconnaissance`，前一阶段未完成不能标记后一阶段完成。
- **证据边界**：候选必须有池内锚点/真实摘录；本案例的锚点只能是合成笔记章节，正式使用时须换成真实全文定位。
- **核验层**：池外核验需真实检索并记录库、查询串、日期、时间窗和覆盖；没有做检索不能标记“候选真空白”。
- **人工裁决**：所有候选保持 `待裁决`；由真实用户逐条选择 `agree` / `overturn` / `revise`，给出非空理由和原话；本案例未执行正式 `workflow.py decide`。
- **哈希、gate_history 与失效**：正式流程中，完成阶段/批准会绑定产物哈希；修改 `candidates/registry.json`、`audit/verification.md`、`audit/reconnaissance.md`、`20-gaps.md` 等会使后续状态/审批失效；重复记录闸口会保留 `gate_history`。本案例没有创建正式 `state.json`，也不写入正式 `gap-analysis/`。

## 5. 如何发起与阅读

在 OpenCode 会话中加载或请求 `gap-analysis`，可以提出只读演示任务：

```text
请使用 gap-analysis 的这个合成最小案例，先只做演示和核对：
1. 阅读 input/review/10-pool.md、input/review/30-notes/ 与 90-final.md；
2. 说明哪些是合成证据、哪些只是推断、哪些是待核查假设；
3. 展示 expected-output 中的 3 个候选及其证据限制；
4. 说明三阶段流程和人工逐条裁决要求；
5. 所有候选保持待裁决，在我确认真实材料并作出裁决前不要进入定稿或交接。
```

如需验证 `workflow.py` 的机制，必须在**项目外隔离临时目录**中用合成 fixture 运行，不得触碰正式 `gap-analysis/` 目录，不得把合成审批文本写入正式状态。本项目验证时在临时目录实际运行了 `workflow.py init`、缺少产物时的 `complete` 失败、补齐合成占位产物后的三阶段 `complete` 成功，以及 `check --stage gap` 因缺少真实人工裁决而按预期失败；这验证的是阶段/哈希/门禁机制，不是正式缺口研究已经完成。

安全验证 Agent 配置（只读，不写报告；本项目历史验收已实际运行通过）：

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\gap-analysis\scripts\verify_agents.py --no-write
```

该命令只检查配置/规则，不调用真实模型、不启动真实子 Agent，也不证明运行时权限已全部验证。

## 6. 验证方式与已知限制

- **验证状态**：B（文件/结构/链接检查通过）+ 局部 A（`workflow.py` 的初始化、阶段产物缺失失败、三阶段完成和未裁决 `gap` 闸口失败已在临时目录实测）；候选内容为静态合成演示（C）。
- **未验证**：真实 W3 资产与真实纳入池、Zotero 只读 MCP 与全文语义索引、真实池外检索、真实五 Agent 编排、真实用户裁决、`proposal-gen` 下游交接。
- **规模**：合成池只有 5 篇，远小于课程常规参考规模；正式研究必须如实说明规模不足或补足真实池，不得凑数。
- **角色边界**：本案例没有调用或冒充 `orchestrator`、`gap-extractor`、`gap-verifier`、`gap-scout`、`audit-scribe`；只展示流程与材料结构。五个 Agent 的实际权限见 [gap-analysis README](../../README.md)。

上接 [gap-analysis README](../../README.md)；上游综述示例见 [review-gen 最小案例](../../../review-gen/examples/minimal-case/README.md)；统一环境见 [环境配置指南](../../../../../docs/skill-environment.md)，各 Skill 案例导航见 [最小使用案例](../../../../../docs/skill-examples.md)。
