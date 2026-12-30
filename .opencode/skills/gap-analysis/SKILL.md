---
name: gap-analysis
description: 池内四层语料（含理论层）抽取、池外三档核验、博士生四维侦察、最小可行研究与贡献高度评估，末端由用户逐条裁决；产出可追溯Gap证据表，交接W5。
---

# 人在环路的研究缺口识别

用于 `.opencode/agents/gap-analysis/` 的一主四子链：orchestrator 只编排，gap-extractor 抽取，gap-verifier 核验，gap-scout 侦察，audit-scribe 唯一落盘。角色模拟与真实独立子代理调用要分别留痕；配置发现不等于完整模型试跑。

当前项目已按 OpenCode CLI 2.5.1 的 V2 `permissions` 有序数组完成权限迁移。`.opencode/package.json` 中的 `@opencode-ai/plugin` 1.19.5 是插件依赖版本，不是当前 CLI 版本；历史 1.19.5 / V1 核查记录仅保留在 [OpenCode兼容说明](references/opencode-compatibility.md)，不代表当前环境。

## 开始与续跑

读 `gap-analysis/PROGRESS.md`、`state.json`、`memory/decisions.md`、`memory/framework.md`，保留真实已确认范围。校验 W3 `review/90-final.md`、`review/30-notes/`、`review/10-pool.md`；缺资产先补原有证据，不用候选CSV假充纳入池。不改旧用户裁决。
按实际纳入池计数；不足20篇须标小池试跑，课程规模未达标，不能凑数或静默扩充纳入。规范说明与实证研究分列、重复版本不重复计数。方法口径以课程与M&K六类原表为准：矛盾证据、理论应用真空、评价真空、方法冲突、知识真空、行动-知识冲突；MVR是最小可行研究，不是三个评分。
确认产出语言并记录PROGRESS首行，续跑沿用。由extractor只读确认Zotero连接和池内全文语义索引可用性；缺失或失败如实记录，经授权采用本地原文时注明替代范围，不冒称语义检索完成，不自动改索引。

## 识别链

1. [抽取](references/extraction.md)：四层逐一扫描（含理论层 S&A 式质疑入口），仅池内锚点；候选不设数量上下限，附三段式陈述、主副类型、带上下文的真实摘录与三轴（锚点数/原文支撑/抽象高度）信号定档；只召回不判真伪。
2. [核验](references/verification.md)：回查池内锚点并可检索池外，给伪空白/相邻/候选真空白三档；伪空白附反证供复核，相邻逐项对比后降权，候选真空白标待人工抽查及覆盖。超过10条每批约10条强信号优先，批次汇总后继续；检索失败另标存疑。
3. [侦察](references/reconnaissance.md)：仅核验幸存项；数据/方法/时间/伦理各给可行/存疑/不可行+具体理由与条件；MVR写最小数据、方法、成果、启动条件；预判理论/经验/方法论贡献并给贡献高度三档（变革型/增量型/点缀型），点缀型且无其他强项建议淘汰或降权。建议淘汰仍由人裁决。
4. [末端裁决](references/decision.md)：呈现完整待裁决表（含第六段一句话“填了它会改变什么”与贡献高度档位，高度为 AI 预判不裁决），用户逐条同意/推翻/修正+理由，提醒抽查锚点与核验。未经真实裁决禁止approved/定稿/交W5当已成立缺口。“继续”、自审或脚本通过不能代替。

可按用户要求集中呈现完整处置；用户明确接受整份已呈现版本时，绑定版本哈希、ID清单和各自理由，记录一次真实确认覆盖全部条目，不编造逐条另写原话。

## Agent 角色与协作

| 角色 | 模式 | 职责 | 输入 | 输出与协作 |
|---|---|---|---|---|
| `gap-analysis/orchestrator` | primary | 启动与续跑检查、按序调度识别链、呈现末端人工裁决清单、收尾交接；只编排不生成内容 | 用户 W3 `review/` 资产、已有 `gap-analysis/` 进度、语言确认与人工裁决 | 调度四个子Agent，向用户呈现完整待裁决表并转交 scribe 留痕；不写文件、不改核验结论 |
| `gap-analysis/gap-extractor` | subagent | 四层语料抽取 gap 候选，六类型标注、锚点、原文摘录与信号强度；只召回不判真伪 | `review/90-final.md`、`review/30-notes/`、`review/10-pool.md`、池内 Zotero 只读检索 | 返回全量候选、四层覆盖说明与待核实项；不落盘，交 orchestrator 转 verifier |
| `gap-analysis/gap-verifier` | subagent | 对候选回查池内锚点并核验池外反证，给出伪空白/相邻/候选真空白三档及最近邻对比 | extractor 全部候选、锚点与摘录；池内只读 Zotero、必要时池外检索 | 返回逐条判定、反证/最近邻线索与检索覆盖日志；不落盘，交 orchestrator 转 scout |
| `gap-analysis/gap-scout` | subagent | 对核验幸存项评估理论/经验/方法论贡献高度三档，并给 MVR（最小可行研究）建议 | verifier 幸存名单、三档判定与最近邻对比 | 返回贡献高度评估、填空后果一句话、MVR 与可行性条件；只建议不裁决，不落盘 |
| `gap-analysis/audit-scribe` | subagent | 目录初始化、全程留痕、维护进度、定稿前引用-列表一致性核对；唯一写入口 | orchestrator 转来的候选、核验、侦察、闸口呈现文本与真实用户裁决 | 写 `gap-analysis/` 工作目录：`PROGRESS.md`、`20-gaps.md`、`candidates/registry.json`、`audit/verification.md`、`audit/reconnaissance.md`、`memory/decisions.md` 及状态记录 |

协作顺序固定为：orchestrator 启动检查 → gap-extractor → gap-verifier（超过约 10 条分批、强信号优先，全部汇总）→ gap-scout → 末端人工裁决 → audit-scribe 定稿留痕 → 交接 W5。orchestrator 不得调用自身，也不能调用本系统外的 Agent；四个子Agent均不能再调度子Agent。

## 产物与权限

audit-scribe 统一写 `gap-analysis/`：`20-gaps.md`、`candidates/registry.json`、`audit/verification.md`、`audit/reconnaissance.md`、`memory/decisions.md`、进度/状态。其余角色只返回结果，均不能写文件或运行 shell；只有 gap-verifier 能作池外联网检索。Zotero 全程只读，不改库、索引或 SQLite。

以下为当前 `opencode v2.5.1` 解析并由静态验证核对的 V2 权限结构（`permissions` 有序规则数组，`action`/`resource`/`effect`，最后匹配规则生效）：

| 角色 | 文件写入 | 敏感路径/外部目录 | Shell | 联网 | Zotero | 可调用子Agent | 其他 |
|---|---|---|---|---|---|---|---|
| orchestrator | 拒绝 | 拒绝 | 拒绝 | 拒绝 | 拒绝 | 仅本组 4 个子Agent，且不得调用自身 | 读取 `review/**`、`gap-analysis/**`、`.opencode/skills/gap-analysis/**`、`AGENTS.md`；允许 `glob`/`grep`/`question`/`skill: gap-analysis`；无 `list` |
| gap-extractor | 拒绝 | 拒绝 | 拒绝 | 拒绝 | 10 个只读工具 | 拒绝 | 读取同上；允许 `glob`/`grep`/`skill: gap-analysis` |
| gap-verifier | 拒绝 | 拒绝 | 拒绝 | 允许 `websearch`、`webfetch` | 10 个只读工具 | 拒绝 | 读取同上；允许 `glob`/`grep`/`skill: gap-analysis` |
| gap-scout | 拒绝 | 拒绝 | 拒绝 | 拒绝 | 拒绝 | 拒绝 | 读取同上；允许 `glob`/`grep`/`skill: gap-analysis` |
| audit-scribe | 仅 `gap-analysis/**` | 拒绝 | 拒绝 | 拒绝 | 拒绝 | 拒绝 | 读取同上；允许 `glob`/`grep`/`skill: gap-analysis` |

- 五个角色均以 `{action: "*", resource: "*", effect: deny}` 默认拒绝，再按职责授权；敏感文件（`.env*`、凭据、密钥、`backups/**`、`.opencode/backup/**`、浏览器缓存等）显式拒绝。
- Zotero 只读白名单为 10 个工具：`search_items`、`advanced_search`、`semantic_search`、`get_item_metadata`、`get_item_fulltext`、`get_item_children`、`get_notes`、`get_annotations`、`get_collections`、`get_collection_items`；无任何写入、删除、索引更新或切换库授权。
- 上述规则由 OpenCode CLI 权限机制执行（当前仅完成静态配置与规则模拟验证，运行时拦截尚未验证）。提示词中的“只读/不写/不虚构/不代替用户裁决”等行为要求属于角色纪律，不等同于 CLI 强制权限；联网 allow 也不保证服务实际可用。
- 已知边界：audit-scribe 的 `gap-analysis/**` 写权限在技术上覆盖 `state.json`、`memory/decisions.md` 与 `memory/gap-decisions.json`，存在直接改写审批记录的风险；操作者应通过 `workflow.py` 写入并复核差异。`glob`/`grep` 与 `read` 的运行时联动也尚未验证。

## 工作流运行说明

`scripts/workflow.py` 是操作者在终端手动运行的离线记账与门禁检查工具，不是 Agent 可自动执行的脚本。当前五个 Agent（包括 audit-scribe）的 Shell 权限均为拒绝，因此所有 `init`、`complete`、`check`、`decide` 命令均须由操作者在项目根目录用项目虚拟环境 Python 手动运行（Windows 示例 `.venv\Scripts\python.exe`，Linux/macOS 示例 `.venv/bin/python`，仅作跨平台使用示例）：

```bash
python .opencode/skills/gap-analysis/scripts/workflow.py --root gap-analysis init
python .opencode/skills/gap-analysis/scripts/workflow.py --root gap-analysis complete --stage extraction
python .opencode/skills/gap-analysis/scripts/workflow.py --root gap-analysis complete --stage verification
python .opencode/skills/gap-analysis/scripts/workflow.py --root gap-analysis complete --stage reconnaissance
python .opencode/skills/gap-analysis/scripts/workflow.py --root gap-analysis check --stage gap
python .opencode/skills/gap-analysis/scripts/workflow.py --root gap-analysis decide \
  --decision approve --user-text "<真实用户原话>" --scope "<适用范围>" \
  --decisions-file <逐条裁决.json>
```

- 三阶段顺序为 `extraction → verification → reconnaissance`，完成阶段须有相应产物（`candidates/registry.json`、`audit/verification.md`、`audit/reconnaissance.md`）并记录文件 SHA256；修改早期证据会使下游阶段与已批准闸口失效。逐条裁决须覆盖 `registry.json` 全部候选 ID，每项包含 `gap_id`、`decision`（`agree`/`overturn`/`revise`）、非空 `reason` 与非空 `user_text`。
- `decide approve` 须在侦察阶段有效后执行，写入 `memory/gap-decisions.json`、以产物哈希绑定 `state.json` 中的 `gap` 闸口，并把先前闸口记录保留到 `gate_history`、追加写入 `memory/decisions.md`；`--decision revise` 只记录修订请求，不是批准。未完成真实人工裁决时，`check --stage gap` 必须失败；未决状态写“待裁决”。
- 脚本只能校验记录格式、阶段顺序、文件存在与哈希一致性，不能验证用户身份或原话是否真实；操作者必须忠实记录用户裁决，严禁 AI 代填原话、理由或伪造批准。“继续”、AI 自审或脚本通过都不能代替人工裁决。
- 核心科研纪律不变：只使用池内锚点，严禁虚构文献、锚点、检索结果或研究缺口；无锚点不得作为正式候选，缺全文、检索失败或未核实处如实标注；重复版本不重复计数；规模不足须明示。完整操作示例见 [裁决规程](references/decision.md)。

OpenCode 版本、V1→V2 权限语法、CLI 检查命令与 `verify_agents.py` 用法见 [OpenCode兼容说明](references/opencode-compatibility.md)。
