# Review Gen（人在环路的主题文献综述工具）

`review-gen` 是一个面向社会科学研究的主题文献综述辅助 Skill，用于把已有文献库、真实元数据、全文/摘要证据、主题归纳、大纲、草稿、引用核验与 Word 格式处理组织成可追溯的流程。它的核心不是“自动生成一篇综述”，而是**把研究者的证据管理和四道人工审批闸口固定下来**：文献是否纳入、提纲是否成立、引用是否支持论断、终稿是否接受，都必须由真实用户决定。

> 边界：本工具不虚构文献、作者、年份、DOI、页码或研究结论；不替代研究者的全文阅读、方法判断和学术写作责任；不把 AI 自审说成独立同行评审；不自动运行外部模型或 Zotero。四道人工闸口未通过时，不能把稿件标记为已接受终稿。

## 1. 适用研究场景

- 基于已收集文献写一篇有明确范围的主题文献综述；
- 把已有文献笔记、CSV/BIB/RIS、Zotero 只读元数据整理为可核查的证据卡和“文献—主题—论断”矩阵；
- 通过概念化大纲组织综述，而不是逐篇摘要拼接；
- 对引用、范围和重要论断做人工可追溯核验；
- 按课程、学校或期刊要求处理 Word 排版，并保留结构检查与人工逐页检查记录。

## 2. 核心功能

- **文献准备与纳入管理**：读取已有语料、真实元数据、全文/摘要与用户范围，建立 `corpus/source_registry.json`，保留纳入/待定/排除理由。
- **证据整理**：按来源 ID、完整题名、作者、年份/版本、研究问题、理论/概念、数据方法、发现、局限、适用主题与原文定位建立提取记录和证据卡；仅有题名不能支撑论断。
- **主题归纳与大纲**：按概念、机制、方法、分歧和覆盖边界组织大纲，说明每节问题与支持来源。
- **分节写作与编辑**：草稿以完整题名锚点 `[[cite:完整题名]]` 写作；编辑只改表达、衔接与重复，不新增事实、数字或引用。
- **引用核验与编译**：只允许 `source_registry` 白名单内的题名进入引用编译；白名单外题名编译必须失败，不通过删错引掩盖问题。
- **Word 格式处理**：按 `format-profile.json` 处理 DOCX 或 Markdown，生成结构化检查报告；脚本不代替人工逐页视觉检查。
- **人在环路审批**：G-纳入、G-大纲、G-引用、G-终审四个闸口，记录用户原话、范围、时间和产物哈希。

## 3. 核心工作流程

```text
文献准备（已有论文/笔记/元数据/全文）
  → 文献纳入（G-纳入）
  → 证据整理（证据卡、论断矩阵、原文定位）
  → 主题归纳
  → 大纲设计（G-大纲）
  → 综述写作（分节草稿）
  → 引用核验（G-引用）
  → Word 格式处理与人工逐页检查
  → 人工终审（G-终审）
```

1. **文献准备**：读取已有 CSV、BIB、RIS、Zotero 元数据和附件，记录检索/读取工具、查询、返回 key、时间与失败；用户已有足量材料时只核验已有文献，不擅自扩充候选池。
2. **筛选与提取**：按用户范围提议纳排；区分预印本、期刊版、在线年与卷期年；同一研究多版本不重复计数；区分领域研究、统计规范和方法文献。
3. **G-纳入**：呈现拟纳入清单、版本、证据层级与待定/排除理由，等待用户裁决后才进入正式大纲阶段。
4. **组织与 G-大纲**：给出概念中心的大纲、各节问题和支持来源，等待用户确认。
5. **生成与编辑**：每节先明确回答的问题并取证，再写作；草稿使用完整题名锚点；摘要和结论在正文稳定后写。
6. **G-引用与审查**：检查重要论断、引用支持关系和范围；Word 终审同时展示格式要求、结构检查和逐页检查结果。
7. **G-终审**：展示稿件、版本、四准则意见、未决问题，由用户决定接受、修改或暂停；未通过终审前文件名/状态明确为“待终审”。

## 4. 四道人工闸口

| 闸口 | 阶段 | 需要的主要输入 | 主要产物 | 用户作出什么决定 | 通过后如何进入下一步 | 已批准内容变化后的失效 |
|---|---|---|---|---|---|---|
| **G-纳入**（inclusion） | 文献筛选与纳入 | 已有文献库/全文/元数据、检索留痕、候选清单、纳排范围 | `corpus/source_registry.json`、纳入/待定/排除理由 | 是否批准纳入的文献、版本与证据层级 | 纳入批准后进入正式大纲设计 | `source_registry.json` 改变使纳入批准失效，后续闸口回到待定 |
| **G-大纲**（outline） | 主题归纳与大纲 | 已批准的纳入范围、证据卡/矩阵、研究问题 | `outline.md`（概念结构、各节问题、支持来源、覆盖边界） | 是否批准大纲结构、合并/拆分与材料薄弱点 | 大纲批准后进入分节草稿写作 | `outline.md` 改变使大纲批准失效，并影响引用/终审 |
| **G-引用**（citations） | 引用与论断核验 | 草稿、证据卡、`evidence/claims.json`、`corpus/source_registry.json` | 引用核验记录、`audit/` 审阅材料 | 关键论断、引用来源、原文定位与 AI 核验是否成立 | 引用核验通过后进入终审准备 | `manuscript.md` 或 `evidence/claims.json` 改变使引用批准失效，并使终审待定 |
| **G-终审**（final） | 终稿审查 | 完整稿件、四准则审阅意见、未决问题；Word 还需格式配置、结构检查、逐页检查记录 | `audit/reviewer.md`、终审记录与绑定产物 | 接受、修改或暂停；是否将稿件视为终审通过 | 全部前序闸口有效且终审通过后才可标记终审状态 | 绑定产物或格式/版式文件改变使终审批准失效 |

### 原话留痕与哈希绑定

`scripts/workflow.py` 的 `decide` 会在 `review/state.json` 记录：

- `status`（`approved` 或 `revision_requested`）、`actor: user`、时间；
- 用户的**真实原话** `user_text` 与适用范围 `scope`；
- 当前闸口绑定文件的 SHA-256 哈希（`artifacts`）。

同时向 `review/memory/decisions.md` 追加记录。脚本只校验记录格式、文件存在和哈希一致性，**不能验证用户身份或原话真实性**；操作者必须忠实记录用户决定，不能由 AI 代填原话、理由或伪造批准。前序闸口未批准时，`decide` 不能批准后续闸口；产物变化后，之前的哈希不再匹配，后续审批会失效。`workflow.py check --stage final` 在缺少有效人工批准（或 Word 格式/逐页检查不满足）时必须失败，这是预期行为。

## 5. 两种运行方式与七个 Agent

### A. 纯 Skill 模式

在 OpenCode 当前会话中，按 `SKILL.md` 和 `references/` 依次承担 Researcher、Outline Drafter、Writer、Editor、Reviewer 等角色。角色分工是同一会话内的职责划分，不启动独立 Agent，不代表独立同行评审；用户仍负责四道闸口裁决。

### B. Agent 协作模式

使用 `.opencode/agents/review-gen/` 下七个 Agent，由 `review-gen/orchestrator` 主 Agent 调度：

| Agent | 主要职责 | 输入/输出与权限边界 |
|---|---|---|
| `orchestrator` | 主流程编排、启动/续跑、闸口呈现与交接；只调度不写内容 | 无文件写入、无 Shell、无联网；允许调用本组 6 个子 Agent；不能代替用户裁决 |
| `researcher` | 检索与提取，建立文献—主题—论断矩阵和证据卡 | 只读；不写文件、不联网、不启动子代理；Zotero 只读（15 个只读工具） |
| `outline-drafter` | 起草概念中心的大纲与各节核心问题 | 只读；不新增证据卡外事实、题名或用户裁决；输出在回复中返回 |
| `writer` | 分节写作，使用完整题名锚点 | 仅可写 `review/drafts/**`；不使用池外题名；无 Shell |
| `editor` | 调整表达、衔接和组织，保留原意与引用 | 仅可写 `review/drafts/**`；不新增事实/数字/题名/论断；无 Shell |
| `reviewer` | 节级评审（完整性、透明性、清晰性、贡献四准则）、G3 检索相关性、G4 引用三查 | 只读；不修改正文、不运行 Shell、不执行批准；Zotero 只读（15 个只读工具） |
| `audit-scribe` | 目录初始化、人工闸口原话与哈希留痕、进度和审计归档 | 仅写 `review/` 白名单内的记录/状态/草稿路径；无 Shell；不代替用户裁决；其写权限与“不改正文”的职责纪律需要操作者复核 |

说明：

- 本项目七个 Agent 的静态权限已按 OpenCode 2.5.1 的 V2 规则核对；本项目 Agent 协作模式**尚未完成真实多 Agent 模型编排试跑**，不能把静态配置称为运行时已完全验证。
- 所有七个 Agent 均不授予 Shell；`workflow.py`、`format_docx.py` 和测试脚本由**操作者在终端手动执行**。
- 仅复制 `.opencode/skills/review-gen/` 时，纯 Skill 提示词与脚本仍可按说明使用，但七个 Agent 的调度、角色隔离、权限限制、Zotero 只读授权和审计协作不会自动出现；需要同时复制 `.opencode/agents/review-gen/` 并配置相应 OpenCode 权限/MCP。

## 6. 目录结构

```text
.opencode/skills/review-gen/
├── SKILL.md
├── README.md                     # 本文件
├── requirements.txt              # python-docx==1.2.0
├── references/
│   ├── retrieval.md              # 检索与来源记录规程
│   ├── extraction.md             # 提取、证据卡与矩阵
│   ├── outline.md                # 概念中心大纲
│   ├── writing.md                # 分节写作与题名锚点
│   ├── formatting.md             # Word 格式与人工逐页检查
│   └── review.md                 # 四准则、G-引用与 G-终审
├── scripts/
│   ├── workflow.py               # 标准库：状态、闸口、哈希、题名白名单编译
│   ├── format_docx.py            # python-docx：DOCX/Markdown 格式处理
│   ├── test_workflow.py          # 标准库离线测试
│   └── test_format_docx.py       # python-docx 离线测试
└── assets/
    └── chinese-course-paper.json # 中文课程格式起点，可按需修改

.opencode/agents/review-gen/      # 可选：Agent 协作模式
├── orchestrator.md
├── researcher.md
├── outline-drafter.md
├── writer.md
├── editor.md
├── reviewer.md
└── audit-scribe.md
```

## 7. 环境及依赖要求

| 项目 | 要求与现状 |
|---|---|
| 原项目验证环境 | Windows 11、Python **3.13.17**、OpenCode CLI **2.5.1**；原项目记录六个 Skill 通过 OpenCode 2.5.1 原生加载验证。本发布版的独立环境验收结果见根 README |
| Python 依赖（[requirements.txt](requirements.txt)） | `python-docx==1.2.0`；用于 `format_docx.py` 与 `test_format_docx.py` |
| 纯工作流脚本 | `workflow.py` 与 `test_workflow.py` 仅使用 Python 标准库 |
| Word/PDF 检查 | Word、LibreOffice、PDF 查看器或等效渲染环境由操作者提供；人工逐页检查不可省略，这些不是 pip 依赖 |
| 可选 Zotero | Agent 协作模式下 `researcher`/`reviewer` 可配置 Zotero 只读 MCP（各 15 个只读工具）；纯工作流不需要 Zotero |
| MCP/外部服务 | 不强制要求；不把 Zotero、Word、OpenCode CLI 写入 Python requirements |
| 统一说明 | [docs/skill-environment.md](../../../docs/skill-environment.md) |

## 8. 安装步骤

以下命令默认从**项目根目录**执行；只有明确 `Push-Location` 的部分会切换目录。

### 8.1 放置 Skill 目录

将完整的 `review-gen/` 放在 `.opencode/skills/review-gen/`，保留 `SKILL.md`、`references/`、`scripts/`、`assets/` 和 `requirements.txt`；不要只复制 `SKILL.md`。

安装后可在 OpenCode 会话中显式加载 `review-gen`，或用以下命令确认注册：

```powershell
$loc = [uri]::EscapeDataString((Get-Location).Path)
opencode api get "/api/skill?location%5Bdirectory%5D=$loc"
```

### 8.2 安装 Python 依赖

```powershell
.\.venv\Scripts\python.exe -m pip install -r .opencode\skills\review-gen\requirements.txt
```

Linux/macOS 参考：

```bash
./.venv/bin/python -m pip install -r .opencode/skills/review-gen/requirements.txt
```

### 8.3 可选：安装七个 Agent 协作目录

如果使用 Agent 协作模式，将 `.opencode/agents/review-gen/` 的七个文件按原层级放入项目的 `.opencode/agents/review-gen/`，并确认 OpenCode 配置中的 Agent 权限和 MCP 设置。只安装 Skill 目录时，请使用纯 Skill 模式，不要假定七个 Agent 会自动存在。

- 本项目参考 Agent 文件：[orchestrator.md](../../agents/review-gen/orchestrator.md)。其他角色位于同一目录。
- Agent 没有 Shell 执行权限；所有 Python 脚本由操作者在终端手动运行。

## 9. 快速开始与命令示例

### 9.1 初始化工作目录（新项目示例）

`workflow.py init` 只在指定根目录创建初始 `state.json`，不会自动创建证据卡、大纲、草稿或审阅报告。新项目可先初始化，再按 `SKILL.md` 准备输入材料；如果 `state.json` 已存在，脚本会拒绝覆盖，应使用既有状态续跑。

```powershell
.\.venv\Scripts\python.exe .opencode\skills\review-gen\scripts\workflow.py --root review init
```

如果只想对现有工作目录执行检查而不初始化，通常已有 `review/state.json`；不要为测试而删除正式项目中的 `review/` 或状态文件。

### 9.2 登记人工裁决（必须由真实用户作出）

```powershell
.\.venv\Scripts\python.exe .opencode\skills\review-gen\scripts\workflow.py --root review decide `
  --gate inclusion --decision approve `
  --user-text "<真实用户确认原话>" --scope "<该确认覆盖的文献范围>"
```

`--gate` 可为 `inclusion`、`outline`、`citations`、`final`；`--decision` 为 `approve` 或 `revise`。示例中的 `<...>` 必须由真实用户的原话和实际适用范围替换，不能由 AI 代填。未批准前不要尝试批准后续闸口；修改前序产物后，需重新确认受影响的闸口。后续闸口（如大纲、引用、终审）也使用同一 `decide` 命令。

### 9.3 检查闸口与编译草稿

```powershell
# 写作/编译前检查 G-纳入 与 G-大纲（workflow.py 的 draft 阶段）
.\.venv\Scripts\python.exe .opencode\skills\review-gen\scripts\workflow.py --root review check --stage draft

# 将带 [[cite:完整题名]] 的草稿编译为带编号引用的稿件（输入示例文件须存在）
.\.venv\Scripts\python.exe .opencode\skills\review-gen\scripts\workflow.py --root review compile `
  --input review/drafts/merged.md --output review/manuscript.md
# compile 拒绝覆盖已有文件。重新编译请指定新文件名，审阅后再更新正式稿并重验审批。

# 终审前检查全部闸口与 Word 格式/逐页验收记录
.\.venv\Scripts\python.exe .opencode\skills\review-gen\scripts\workflow.py --root review check --stage final
```

`compile` 会在编译前检查 `inclusion` 与 `outline` 闸口，并按 `review/corpus/source_registry.json` 的完整题名白名单替换锚点；白名单外题名会使编译失败。编译产物仍是待审稿件，不等于已获终审批准。

### 9.4 Word 格式处理

格式处理脚本接受 `.docx` 或 `.md` 输入，读取 `format-profile.json`，默认不覆盖已有输出，并生成结构检查报告；不会自动替代人工逐页检查：

```powershell
.\.venv\Scripts\python.exe .opencode\skills\review-gen\scripts\format_docx.py `
  --input review/manuscript.md `
  --profile review/format-profile.json `
  --output review/output/review-formatted.docx `
  --report review/audit/format-check.json
```

- `--input`、`--output`、`--profile`、`--report` 为必需参数；确需覆盖时显式加 `--overwrite`。
- `assets/chinese-course-paper.json` 是**中文课程格式起点**，不是对所有学校/期刊的固定要求；复制为 `review/format-profile.json` 后，应按实际模板/要求修改，并按 `workflow.py` 的终审绑定需要补全 `output_docx` 等字段。
- 结构检查通过后，仍应使用 Word/LibreOffice 或等效工具渲染 DOCX，逐页核对；按 `references/formatting.md` 记录 `audit/format-layout-check.json`（页数、已检查页、哈希等）。人工逐页检查不可省略；本项目没有已验证的自动 PDF 渲染器。

### 9.5 离线回归测试（可选）

```powershell
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
Push-Location .opencode\skills\review-gen\scripts
& $python -B -m unittest -v test_workflow
& $python -B -m unittest -v test_format_docx
Pop-Location
```

本项目已有 11 项 review-gen 离线测试通过记录（9 项 workflow + 2 项 DOCX）；本文档不重新运行测试。测试使用临时目录，不代表真实多 Agent 或 Word 逐页检查已经完成。

## 10. 输入材料及输出成果

| 类别 | 文件/材料 | 说明 |
|---|---|---|
| 输入文献库 | `review/corpus/source_registry.json`、CSV/BIB/RIS、Zotero 只读元数据/附件 | 题名、作者、年份/版本、来源、DOI 等必须真实可核；`source_registry` 中的 `title`/`reference` 用于题名白名单与编译 |
| 全文与笔记 | PDF/全文、`review/30-notes/`、阅读笔记、证据摘录 | 关键论断需要原文定位；仅题名或只读摘要时不得夸大为已读全文 |
| 提取与证据 | `review/evidence/`、证据卡、`evidence/claims.json` | 记录研究问题、理论、数据方法、发现、局限、适用主题、原文定位与支持关系 |
| 大纲与草稿 | `review/outline.md`、`review/drafts/**` | 概念中心结构；草稿使用 `[[cite:完整题名]]` |
| 稿件与审阅 | `review/manuscript.md`、`review/audit/reviewer.md`、`audit/` | 编译后的稿件和审阅意见；终审需要用户决定 |
| 状态与审批 | `review/PROGRESS.md`、`state.json`、`memory/decisions.md`、`audit/` | 记录阶段、原话、范围、时间和哈希绑定 |
| 格式与 Word | `review/format-profile.json`、`audit/format-check.json`、`audit/format-layout-check.json`、输出的 DOCX/PDF | 结构检查 + 人工逐页检查；模板优先级：用户/教师/学校/期刊要求 > 起点模板 |
| 与缺口分析衔接的材料 | `review/10-pool.md`、`review/30-notes/`、`review/90-final.md` | `gap-analysis` 期望的上游资产；`review-gen` 的脚本不会自动生成/整理全部这些文件，需在交接时人工整备 |

**替换成自己的研究材料**：保留上述文件角色和字段语义，将文献池、证据卡、大纲和稿件替换为自己的真实材料；不要修改历史批准记录来“适配”新材料。若文件角色或结构变化，应重新建立阶段材料并重新走相应人工闸口。模板见 [README 环境配置](../../../docs/skill-environment.md)、`assets/chinese-course-paper.json` 和各 `references/` 文件。

## 11. 学术规范

- **禁止虚构文献、作者、年份、DOI、页码、数据、实验结果或用户裁决**；缺失字段写“未核实”，不补写。
- **禁止伪造引用**：正文只使用 `[[cite:完整题名]]`；题名必须属于 `source_registry` 白名单；白名单外引用必须导致编译失败，不能靠删除错误引用掩盖问题。
- **人工决定纳入**：AI 只能提出建议；G-纳入必须由真实用户作出。
- **证据分级**：A=已核对正文段落/官方规范，B=已核对摘要，C=只有元数据；A 不代表全书逐页读完；二手转述不能写成原文献自己的估计。
- **区分原文观点与研究者推断**：综合推论、教学例子和研究者假设必须明确标注，不能伪装成文献原话。
- **AI 生成内容需要研究者复核**：四准则自审不是独立同行评审；不能计算未经实验的“幻觉率”或“CQF1”等指标，也不以自评分自动通过。
- **格式检查不等于内容合格**：结构检查通过不代表 Word 视觉版式合格；Word 终审必须展示实际结构检查和人工逐页检查结果。

## 12. 方法来源

- 本 Skill 的四准则评审（完整性、透明性、清晰性、贡献）等来自已有综述写作与评审研究的改编；`SKILL.md` 中提到的 LiRA 等是原有研究来源与设计参考，**不是当前运行时的必需依赖**，不要求用户安装 LiRA，也不自动运行 LiRA、独立模型或独立同行评审。
- 检索与提取、概念中心大纲、写作、格式处理和审阅规则见 `references/`；请按原文献和用户研究范围核对，不把参考方法名当作事实来源。
- 本项目没有内置或保证任何第三方数据库/模型服务的访问权、配额或数据许可；使用外部材料时请遵守来源条款和学术规范。

## 13. 验证及测试方法

1. 在 OpenCode 会话中显式加载 `review-gen`，确认来源目录为 `.opencode/skills/review-gen`；本发布版的加载与结构检查见根 README。
2. 基础格式验证（需 [skill-creator](../skill-creator/README.md) 的 `quick_validate.py` 与 PyYAML）：

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\skill-creator\scripts\quick_validate.py .opencode\skills\review-gen
```

3. 离线回归测试（见第 9.5 节）：`test_workflow` 与 `test_format_docx`。项目已有验收记录中 11 项通过；本文档不重新运行。
4. 使用 `workflow.py check --stage final` 验证审批/哈希/格式约束；在真实材料上按四道闸口人工验收，而不是用脚本输出替代审批。
5. 统一环境与依赖检查见 [docs/skill-environment.md](../../../docs/skill-environment.md)。

## 14. 常见问题

| 问题 | 处理 |
|---|---|
| `State exists; use it to resume.` | `review/state.json` 已存在；不要删除正式状态，继续使用现有 `--root` 续跑 |
| `Missing or stale human gates` | 前序闸口未批准，或绑定产物已改变；重新核对产物并由真实用户决定，不要伪造 `user_text` |
| `Unknown citation title` / `Malformed citation anchor` | 正文存在白名单外题名或锚点格式错误；核对 `source_registry.json` 与 `[[cite:完整题名]]`，不要删错引掩盖问题 |
| `No module named 'docx'` | 在 `.venv` 安装 `review-gen/requirements.txt`（python-docx）；`workflow.py` 本身不需要它 |
| Word 结构检查通过但版式异常 | 仍需人工逐页检查；字体/页边距/图表/脚注等可能需要模板或手工调整 |
| 缺少 Zotero MCP | 纯 Skill 模式可使用本地 CSV/BIB/RIS 材料；Agent 模式可配置 Zotero 只读 MCP，失败时如实记录，不要伪造证据 |
| 没有自动生成 `90-final.md` / `30-notes/` / `10-pool.md` | 这些是交接给 gap-analysis 的上游材料，需要人工整备；见第 10 节和第 15 节 |

## 15. 已知限制

- 真实多 Agent 编排、Agent 运行时权限和 Zotero MCP 连接未在本项目完成完整运行验证；Agent 权限文件是静态核对结果。
- `review-gen` 脚本不自动生成所有供 `gap-analysis` 使用的文件（`review/90-final.md`、`review/30-notes/` 内容、`review/10-pool.md`）；从综述到缺口分析需要人工整理和交接。
- Word 最终质量依赖实际渲染与人工逐页检查；`format_docx.py` 不是排版万能的模板引擎，不能证明所有学校/期刊格式自动符合。
- 不自动运行真实模型、固定外部 API 或独立同行评审；用户需要自行提供研究材料、模型会话和审批。
- 其他平台与 Python 版本未完整验证；`python-docx` 版本按当前已测环境固定为 `1.2.0`。

## 16. 相关工具及工作流衔接

- 上游文献检索：[my-paper-search](../my-paper-search/README.md) 的导出结果可作为候选输入，但需要人工核对元数据/全文、建立语料登记与证据卡，并通过 G-纳入；不存在自动无缝转换。
- 下游缺口分析：[gap-analysis](../gap-analysis/README.md) 期望 `review/90-final.md`、`review/30-notes/`、`review/10-pool.md` 等上游材料；需要在人工整备后进入 gap-analysis，最终候选由用户逐条裁决。
- 方案生成：`gap-analysis` 的人工批准定稿可衔接 `.opencode/agents/proposal-gen/`（9 个 Agent，不属于发布版 Skill 清单的附带系统）；其自身也有必停闸口，不能自动越过。
- 统一环境说明：[docs/skill-environment.md](../../../docs/skill-environment.md)。

## 17. 最小案例入口

- **位置**：[examples/minimal-case/README.md](examples/minimal-case/README.md)。
- **所需输入**：`examples/minimal-case/input/research-topic.md`、`literature-pool.md` 和 5 篇合成笔记 `SYN-R01`–`SYN-R05`。
- **如何查看或运行**：按案例 README 的只读演示请求阅读；预期输出在 `expected-output/`：主题分类、大纲、综述片段和四道闸口检查清单。所有内容为静态示例，全部闸口未批准。
- **预期输出**：主题分类、概念大纲、只引用合成池的综述片段、待用户确认的审批清单。
- **联网/API Key/验证**：不需要联网和 API Key；未调用真实模型/Zotero/Agent。`workflow.py` 的初始化与未审批 `check` 失败路径已在项目外临时目录实际运行；正式 `review/` 未被触碰。
