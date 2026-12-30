# Gap Analysis（人在环路的研究缺口分析工具）

`gap-analysis` 用于辅助社会科学文献分析、研究缺口识别、证据核验、研究贡献评估与候选研究问题设计。它把“从已有综述与文献池中寻找可辩护的研究缺口”拆成可追溯的三阶段流程，并要求末端由真实用户逐条裁决；**候选研究缺口不是已确认的客观研究空白**，未经用户批准不得定稿、标记 `approved` 或当作已成立缺口交给下游。

## 1. 工具定位与适用场景

- 已有文献综述、逐篇笔记和纳入文献池，希望系统识别尚未解决的研究问题；
- 需要区分“伪空白、相邻研究、候选真空白”，避免把别人已做过的内容当作缺口；
- 需要从理论机制、方法冲突、评价口径或行动—知识差异等层面提出候选缺口；
- 需要评估最小可行研究（MVR）、数据/方法/时间/伦理可行性和贡献高度；
- 需要为后续方案生成准备经人工裁决的 Gap 证据表，但不能让 AI 代替用户作裁决。

## 2. 核心功能

- **池内语料分析**：按 `references/extraction.md` 扫描单篇研究局限/未来研究、跨篇转折与矛盾，并加入理论层质疑，只从池内证据形成候选。
- **单篇局限与跨文献差异**：区分作者自述局限、综述作者推断和跨文献冲突；记录真实锚点、上下文摘录与证据等级。
- **六类缺口标注**：矛盾证据、理论应用真空、评价真空、方法冲突、知识真空、行动-知识冲突；类型体系和理由必须可追溯。
- **理论及机制层面分析**：使用 S&A 式质疑入口追问“哪条默认假设未被检验、哪个构念的因果链断了”，避免只停留在技术参数或样本大小层面。
- **池外核验**：`gap-verifier` 可回查池内锚点，并按授权进行池外反证/最近邻检索；结果只用于核验，不改变 `review` 的纳入池。
- **贡献与可行性评估**：对核验幸存项给出数据/方法/时间/伦理四维可行性、MVR（最小可行研究）、理论/经验/方法论贡献类型与贡献高度档位（变革型/增量型/点缀型）；这些是 AI 预判材料，不是用户裁决。
- **候选缺口管理与人工逐条裁决**：候选与核验记录可追溯；末端逐条由用户同意/推翻/修正并给理由，版本与哈希绑定。

## 3. 前置材料

### 正式流程需要的上游材料

| 材料 | 作用 |
|---|---|
| `review/10-pool.md` | 纳入文献池清单与锚点回查依据；候选 CSV 不能冒充已纳入池 |
| `review/30-notes/` | 逐篇笔记，提供 single-paper limitations / future work 信号 |
| `review/90-final.md` | 综述终稿，提供跨篇转折、矛盾对照与理论框架线索 |
| `gap-analysis/PROGRESS.md`、`state.json`、`memory/decisions.md`、`memory/framework.md` 等 | 记录真实已确认范围、语言、进度、既有裁决与分析框架 |
| 池内全文/可核查摘录 | 证据核验与锚点引用；缺少全文时须标明证据层级，不得冒称已读原文 |

- 正式流程按 Skill 规范需要 `review/90-final.md`、`review/30-notes/`、`review/10-pool.md` 以及其他实际程序要求的材料；缺这些材料时，正确做法是补充上游证据，而不是用候选表或合成材料推进正式识别链。
- 课程/既有项目可能有特定文献编号或历史材料；**不要把某一篇历史文献编号当作所有用户必须拥有的固定输入**。自己的研究只需提供与上述角色等价的真实材料，并保持来源、版本、页码/定位和范围一致。

### 如何替换成自己的研究材料

1. 保留三个上游文件的角色：文献池清单、逐篇笔记、综述终稿/综合文本；用自己真实项目的对应内容替换。
2. 统一文献题名、作者、年份/版本、来源 ID 与定位方式；重复版本不重复计数，规模不足要如实标注。
3. 建立自己的 `gap-analysis` 工作目录和进度/框架记录；不要复制旧项目的用户裁决、原话或 `state.json`。
4. 正式启动前确认产出语言、研究范围、纳入池与索引可用性；如 Zotero 或语义索引不可用，按规范记录缺失或授权替代范围，不冒称已完成。

## 4. 三阶段工作流与人工闸口

```text
启动检查（材料/进度/范围/语言）
  → 阶段 1：extraction（抽取候选）
  → 阶段 2：verification（核验与最近邻对比）
  → 阶段 3：reconnaissance（可行性与贡献评估）
  → 末端人工逐条裁决（gap 闸口）
  → audit-scribe 留痕/定稿 → 交给 W5 方案生成
```

| 阶段 | 执行者 | 主要输出 | 进入下一步前的检查 |
|---|---|---|---|
| 启动检查 | `orchestrator` | 确认 W3 资产、进度、语言与范围 | 缺资产先补证据；不把候选 CSV 当纳入池 |
| 抽取（extraction） | `gap-extractor` | 候选清单、六类型、锚点/摘录、信号三轴、四层覆盖说明 | `complete --stage extraction` 检查 `candidates/registry.json` |
| 核验（verification） | `gap-verifier` | 伪空白/相邻/候选真空白三档、反证/最近邻对比、覆盖日志 | `complete --stage verification` 检查 `candidates/registry.json` 与 `audit/verification.md` |
| 侦察（reconnaissance） | `gap-scout` | 数据/方法/时间/伦理可行性、MVR、贡献类型与高度档位 | `complete --stage reconnaissance` 检查 `audit/reconnaissance.md` 等 |
| 人工裁决（gap 闸口） | 用户逐条决定；`orchestrator` 呈现；`audit-scribe` 留痕 | `20-gaps.md`、`memory/gap-decisions.json`、状态/哈希 | `check --stage gap` 必须验证三阶段、裁决文件与绑定哈希；未裁决时失败是预期 |

关键原则：

- 阶段顺序固定为 **extraction → verification → reconnaissance**；前一阶段未完成不能标记后一阶段完成。
- 候选不设数量上下限；每条须有池内锚点/真实摘录；无锚点不得作为正式候选。
- 池外核验可以标记伪空白或相邻研究，但不得静默把池外材料改为 W3 纳入文献。
- 贡献高度档位（变革型/增量型/点缀型）是 AI 预判，不是价值裁决；点缀型且无其他强项可建议淘汰或降权，但最终去留仍由用户决定。
- 检索失败、原文不可取或索引不可用时，标为存疑/限制，不能写成“没有研究”。

## 5. 五个 Agent 角色与权限边界

| Agent | 职责 | 输入/输出 | 权限与边界 |
|---|---|---|---|
| `orchestrator`（primary） | 启动/续跑检查，按序调度识别链，呈现末端人工裁决清单，收尾交接；只编排不生成内容 | 读 W3 资产、`gap-analysis/` 进度、语言确认和人工裁决；返回调度与待裁决表 | 不写文件、不改核验结论；只允许调用本组 4 个子 Agent（不得调用自身）；无 Shell/联网；Zotero 拒绝 |
| `gap-extractor`（subagent） | 四层语料抽取 gap 候选、六类型标注、锚点/摘录与信号强度；只召回不判真伪 | 读 `review/90-final.md`、`30-notes/`、`10-pool.md` 和池内 Zotero 只读材料；返回全量候选与覆盖说明 | 不落盘；无 Shell/联网；Zotero 只读（10 个只读工具）；不判真伪、不裁决 |
| `gap-verifier`（subagent） | 回查池内锚点，核验池外反证/最近邻，给三档判定与覆盖日志 | 读 extractor 的候选、锚点与摘录；必要时做池外检索；返回逐条判定与日志 | 不落盘；无 Shell；Zotero 只读（10 个只读工具）；允许可选 `websearch`/`webfetch`；检索失败须标明 |
| `gap-scout`（subagent） | 对核验幸存项评估理论/经验/方法论贡献高度，给四维可行性与 MVR | 读 verifier 幸存名单、三档判定与最近邻对比；返回贡献评估、MVR 与可行性条件 | 只建议不裁决、不落盘；无 Shell/联网；Zotero 拒绝 |
| `audit-scribe`（subagent） | 目录初始化、全程留痕、进度/状态、定稿前引用—列表一致性核对；唯一写入口 | 接收 orchestrator 转交的候选、核验、侦察、闸口文本与真实用户裁决 | 仅写 `gap-analysis/` 工作目录；无 Shell/联网；Zotero 拒绝；不得代替用户裁决或伪造原话 |

- 固定协作顺序：orchestrator 启动检查 → gap-extractor → gap-verifier → gap-scout → 末端人工裁决 → audit-scribe 定稿留痕 → 交接 W5。
- 实际 Agent 文件位于 `.opencode/agents/gap-analysis/`；本项目已完成静态权限核对，**真实多 Agent 编排与运行时权限尚未完整实测**。
- `audit-scribe` 拥有 `gap-analysis/**` 的写权限，技术上可触及状态/裁决文件，这是既有审批完整性风险；操作者必须通过 `workflow.py` 记录并人工复核差异，不能把提示词纪律等同于技术强制。当前没有为了本 README 修改 Agent 权限。

## 6. 安装步骤

命令默认从**项目根目录**执行。

### 6.1 放置 Skill 与 Agent

- Skill：将完整的 `gap-analysis/` 放在 `.opencode/skills/gap-analysis/`，保留 `SKILL.md`、`references/`、`scripts/`、`requirements.txt`。
- Agent 协作：将五个 Agent 文件放到 `.opencode/agents/gap-analysis/`。仅复制 Skill 目录时，纯提示词/脚本仍可按说明使用，但独立子 Agent 调度、角色隔离、权限限制、Zotero 只读工具和审计协作不会自动存在。
- 本发布版的 Skill 结构与注册检查见根 README；安装后可在会话中确认技能清单，或使用：

```powershell
$loc = [uri]::EscapeDataString((Get-Location).Path)
opencode api get "/api/skill?location%5Bdirectory%5D=$loc"
```

### 6.2 安装 Python 依赖

```powershell
.\.venv\Scripts\python.exe -m pip install -r .opencode\skills\gap-analysis\requirements.txt
```

- `requirements.txt` 声明 `PyYAML==6.0.4`，供 `verify_agents.py` 解析 Agent frontmatter。
- `workflow.py` 与 `test_workflow.py` 只使用标准库。
- Linux/macOS 参考：`./.venv/bin/python -m pip install -r .opencode/skills/gap-analysis/requirements.txt`。
- 统一环境说明：[docs/skill-environment.md](../../../docs/skill-environment.md)。

### 6.3 可选外部条件

- **OpenCode CLI**：`verify_agents.py` 的实时模式需要 `opencode`（可用 `--opencode-bin` 指定路径）；没有 CLI 时可用 `--static-only`。
- **Zotero 只读 MCP**：正式抽取/核验中 `gap-extractor`/`gap-verifier` 可读取 Zotero 只读材料；本项目已配置参考，但实际连接/语义索引可用性需在正式运行前检查。离线 `workflow.py` 不依赖 Zotero。
- **全文/语义索引**：正式抽取需可核查的池内全文/索引；缺失或失败如实记录，经授权采用本地原文替代时注明范围，不冒称语义检索完成，不自动改索引。
- **可选联网核验**：仅 `gap-verifier` 配置了可选 `websearch`/`webfetch` 权限；没有网络或搜索 Provider 时，记录核验限制，不能把未检索写成“无研究缺口”。

## 7. 快速开始与安全验证命令

### 7.1 验证 Agent 配置（只读，不写报告）

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\gap-analysis\scripts\verify_agents.py --no-write
```

- 该命令读取 OpenCode Agent 配置并做权限/角色/协议边界检查，不调用真实模型、不启动真实子 Agent、不写报告文件（本项目的验收中已实测通过）。
- 不依赖 OpenCode CLI 的静态版本：

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\gap-analysis\scripts\verify_agents.py --static-only --no-write
```

- 该检查是配置/规则核对，不能替代真实多 Agent 运行时验证。

### 7.2 初始化工作目录并记录阶段

```powershell
# 新项目示例；如已有 state.json，不要删除正式状态，直接续跑
.\.venv\Scripts\python.exe .opencode\skills\gap-analysis\scripts\workflow.py --root gap-analysis init

# 三个阶段按顺序完成；脚本会检查对应产物与哈希
.\.venv\Scripts\python.exe .opencode\skills\gap-analysis\scripts\workflow.py --root gap-analysis complete --stage extraction
.\.venv\Scripts\python.exe .opencode\skills\gap-analysis\scripts\workflow.py --root gap-analysis complete --stage verification
.\.venv\Scripts\python.exe .opencode\skills\gap-analysis\scripts\workflow.py --root gap-analysis complete --stage reconnaissance

# 检查 gap 闸口；未获真实人工裁决时必须失败
.\.venv\Scripts\python.exe .opencode\skills\gap-analysis\scripts\workflow.py --root gap-analysis check --stage gap
```

这些命令由**操作者手动运行**；Agent 没有 Shell 权限。`init` 只初始化 `state.json`，不会自动创建候选/审计文件；`complete` 要求对应产物真实存在。

### 7.3 记录末端人工裁决

真实用户逐条裁决后，操作者准备逐条裁决 JSON（数组；每项含 `gap_id`、`decision`（`agree`/`overturn`/`revise`）、非空 `reason`、非空 `user_text`，覆盖 `candidates/registry.json` 全部候选 ID），再执行：

```powershell
.\.venv\Scripts\python.exe .opencode\skills\gap-analysis\scripts\workflow.py --root gap-analysis decide `
  --decision approve `
  --user-text "<真实用户原话>" `
  --scope "<该裁决覆盖的候选与范围>" `
  --decisions-file path/to/real-decisions.json
```

- `--decision approve` 需要有效的侦察阶段、`--decisions-file`、真实用户原话与范围；`--decision revise` 只记录修订请求，不是批准。
- 脚本只能校验记录格式、阶段顺序、文件存在与哈希一致性，**不能验证用户身份或原话真实性**；严禁 AI 代填原话、理由或伪造批准。“继续”、AI 自审或脚本通过都不能代替人工裁决。
- 未完成真实人工裁决时，`check --stage gap` 必须失败，这是正确行为。

## 8. 输入材料及输出成果

| 类型 | 文件/材料 | 说明 |
|---|---|---|
| 上游输入 | `review/90-final.md`、`review/30-notes/`、`review/10-pool.md` | 综述终稿、逐篇笔记与纳入池清单；本项目现有材料仅属于具体研究示例，其他用户替换为自己的真实材料 |
| 工作状态/输入 | `gap-analysis/PROGRESS.md`、`state.json`、`memory/decisions.md`、`memory/framework.md` | 记录范围、语言、进度、既有真实裁决与分析框架 |
| 抽取输出 | `candidates/registry.json`、候选清单 | 稳定 ID、类型、锚点/摘录、信号强度、四层覆盖与待核实项 |
| 核验输出 | `audit/verification.md` | 三档判定、反证/最近邻对比、覆盖日志与限制 |
| 侦察输出 | `audit/reconnaissance.md` | 四维可行性、MVR、贡献类型/高度与启动条件 |
| 人工裁决/定稿 | `20-gaps.md`、`memory/gap-decisions.json`、`state.json`、`memory/decisions.md` | 逐条裁决、原话/范围/时间/哈希；未裁决的 `20-gaps.md` 只能标待裁决 |
| 交接 W5 | 定稿的 `20-gaps.md` 与幸存 gap 清单 | 仅在人工批准后交给 `proposal-gen`；不能交未决草案 |

## 9. 工作流控制、哈希与失效机制

- **三阶段绑定**：`extraction` 绑定 `candidates/registry.json`；`verification` 再绑定 `audit/verification.md`；`reconnaissance` 再绑定 `audit/reconnaissance.md`。任一早期文件改动都会使后续阶段/闸口哈希失效，需要重新检查与确认。
- **人工闸口绑定**：`gap` 闸口绑定 `candidates/registry.json`、`audit/verification.md`、`audit/reconnaissance.md`、`20-gaps.md` 与 `memory/gap-decisions.json`；`workflow.py` 会记录这些产物哈希与 `user_text`/`scope`/时间。
- **裁决完整性**：`--decisions-file` 必须覆盖 registry 的全部候选 ID，不允许重复或遗漏；每项须有真实理由和用户原话。
- **gate_history**：再次记录 `gate` 时，先前的非 pending 闸口记录会追加到 `state.json` 的 `gate_history`，保留历史而不悄悄覆盖。
- **失效**：修改已绑定的证据、候选、核验、侦察或定稿文件，会使对应哈希不匹配；已批准结果不能被当作仍有效，必须重新核验并取得真实用户确认。
- **边界**：`workflow.py` 只能校验记录与哈希，不能证明用户真实身份或原话真实性；操作者必须忠实记录，不能把脚本通过当作学术结论成立。

## 10. 与其他工具的衔接

```text
my-paper-search / review-gen 等上游
  → 研究者人工整备：10-pool.md、30-notes/、90-final.md 与真实纳入材料
  → gap-analysis 三阶段
  → 用户逐条裁决并批准
  → 定稿 20-gaps.md 与幸存 gap 清单
  → proposal-gen（9 个 Agent，W5；其自身有必停闸口）
```

- 从 [review-gen](../review-gen/README.md) 到 gap-analysis **不是全自动转换**：`review-gen` 的脚本不自动生成/整理全部 `90-final.md`、`30-notes/` 内容、`10-pool.md`；需要研究者或操作者人工整备、核对并交接。
- `proposal-gen` 位于 `.opencode/agents/proposal-gen/`，共 9 个 Agent，不在发布版 Skill 清单中；它读取经人工批准的 `gap-analysis/20-gaps.md` 定稿证据表和幸存清单，并有自己的押 gap、押问题、筛假设闸口。未获批准的缺口不得交给它当作已成立前提。
- 当前没有“检索→综述→缺口→方案”的全自动研究流水线；每个阶段都有独立的输入、人工操作和审批要求。

## 11. 学术诚信与人工责任

- 不得把候选研究缺口直接表述为“已确认的客观研究空白”；核验后也只能标“候选真空白，待人工抽查确认”，除非真实用户完成裁决。
- 不得虚构文献、锚点、摘录、检索结果、覆盖日志或用户裁决；缺全文/检索失败须如实标注。
- 低规模纳入池须如实说明，不通过凑数或静默扩充文献来制造“足够”的池；重复版本不重复计数。
- AI 的贡献高度、可行性、MVR 和评分只是材料，不是价值或真伪的最终裁决；研究者需对理论和经验判断负责。
- 最终研究问题、假设和方案文本应由研究者确认和撰写；下游 `proposal-gen` 也要求用户押注与裁决，不能以本工具自动替代。

## 12. 验证及测试方法

1. 在 OpenCode 会话中显式加载 `gap-analysis`，确认来源目录为 `.opencode/skills/gap-analysis`；本发布版的加载与结构检查见根 README。
2. 基础格式验证（需 [skill-creator](../skill-creator/README.md) 的 `quick_validate.py` 与 PyYAML）：

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\skill-creator\scripts\quick_validate.py .opencode\skills\gap-analysis
```

3. Agent 配置只读验证（本项目的验收记录中已实测通过）：

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\gap-analysis\scripts\verify_agents.py --no-write
```

4. 离线工作流回归测试（5 项，仅标准库；项目已有验收记录中全部通过，本文档不重新运行）：

```powershell
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
Push-Location .opencode\skills\gap-analysis\scripts
& $python -B -m unittest -v test_workflow
Pop-Location
```

5. 统一环境、依赖检查与平台限制见 [docs/skill-environment.md](../../../docs/skill-environment.md)。

## 13. 常见问题

| 问题 | 处理 |
|---|---|
| `Missing or stale stages/gates` | 前置阶段未完成、产物文件缺失或绑定文件已改变；按顺序补齐/复核，并由真实用户重新确认 |
| `workflow.py check --stage gap` 失败 | 没有真实人工裁决或绑定产物变化；这是设计行为，不要伪造裁决或改状态绕过 |
| 缺 `review/90-final.md` / `30-notes/` / `10-pool.md` | 先补 W3 上游材料并人工整备，不要用候选 CSV 或合成材料冒充纳入池 |
| `ModuleNotFoundError: No module named 'yaml'` | 在 `.venv` 安装 `gap-analysis/requirements.txt`（PyYAML） |
| `verify_agents.py` 找不到 OpenCode CLI | 使用 `--static-only --no-write` 做配置静态检查，或安装/指定 `opencode` 后重试实时模式 |
| Zotero/全文检索不可用 | 如实记录缺失；经授权才可用本地原文替代并注明范围，不得冒称语义检索完成或造假证据 |
| 候选太多/信号参差 | 核验超过约 10 条时每批约 10 条、强信号优先、全量汇总；不要截断凑数，严格按锚点与覆盖判断 |
| 下游 `proposal-gen` 不能直接用 | 先取得真实用户逐条裁决并批准定稿 `20-gaps.md`，未批准草案不能交 W5 |

## 14. 已知限制

- 正式流程依赖 W3 上游资产；`review-gen` 脚本不会自动生成所有需要的 `90-final.md`、`30-notes/` 和 `10-pool.md`，需要人工整备。
- 真实五 Agent 编排、Agent 运行时权限、Zotero 只读 MCP、全文语义索引和可选外网核验尚未在本项目完整实测；`verify_agents.py` 的验证是配置/静态/CLI 规则核对，不是运行时拦截证明。
- `workflow.py` 不能验证用户身份或原话真实性；`audit-scribe` 写范围较宽属于既有审批完整性风险，操作者需复核。
- 离线 `workflow.py` 不需要 Zotero、OpenCode CLI 或联网，但这只表示状态/哈希/门禁脚本可离线运行，不代表正式缺口识别可以在缺少证据和 Zotero/全文条件时完成。
- 其他平台与 Python 版本未完整验证；本项目已验证环境为 Windows 11、Python 3.13.17、OpenCode CLI 2.5.1。

## 15. 方法参考与相关工具

- 方法规则文件：[抽取](references/extraction.md)、[核验](references/verification.md)、[侦察](references/reconnaissance.md)、[人工裁决](references/decision.md)、[检索与池内定位](references/retrieval.md)、[OpenCode 兼容说明](references/opencode-compatibility.md)。
- 六类缺口口径（矛盾证据、理论应用真空、评价真空、方法冲突、知识真空、行动-知识冲突）与 M&K 六类原表、理论层 S&A 式质疑入口、MVR 概念均见上述规则文件；这些是方法规范，不是需要 pip 安装的运行时依赖。
- 上游工具：[review-gen](../review-gen/README.md)、[my-paper-search](../my-paper-search/README.md)；配套 Agent 文件：[orchestrator.md](../../agents/gap-analysis/orchestrator.md)（同目录含其余四个角色）。
- 统一环境说明：[docs/skill-environment.md](../../../docs/skill-environment.md)。

## 16. 最小案例入口

- **位置**：[examples/minimal-case/README.md](examples/minimal-case/README.md)。
- **所需输入**：`examples/minimal-case/input/review/10-pool.md`、`30-notes/SYN-R01.md`–`SYN-R05.md`、`90-final.md`（均为合成上游材料）。
- **如何查看或运行**：按案例 README 的只读演示请求阅读；预期输出为 `expected-output/candidate-gaps.md`、`evidence-table.md`、`decision-template.md`，3 个候选全部待裁决。
- **预期输出**：3 个带池内合成证据的候选缺口、证据表和人工裁决格式模板；没有正式批准记录。
- **联网/API Key/验证**：不需要联网和 API Key；未做真实池外检索、未调用 Zotero/模型/真实 Agent。`workflow.py` 的阶段产物、三阶段完成和未裁决 `gap` 闸口失败路径已在项目外临时目录用合成占位物实测；正式 `gap-analysis/` 未被触碰。
