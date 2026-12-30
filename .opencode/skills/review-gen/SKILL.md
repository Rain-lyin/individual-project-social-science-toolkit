---
name: review-gen
description: 基于已有文献库生成或修订可追溯的主题文献综述，支持提取、大纲、写作、Word格式编排、引用核验与人工闸口；适用于整篇综述及其排版修订。
---

# 人在环路的综述生成

## 两种运行方式

本 Skill 支持两种使用方式，二者共享同一套科研流程、四道人工闸口与文献证据要求；均不要求申请模型密钥，也不把 AI 自审说成独立同行评审。

| 模式 | 使用入口 | 当前支持程度 | 适用场景 | 限制 |
|---|---|---|---|---|
| A. 纯 Skill 模式 | 当前会话按本 SKILL 与 `references/` 依次承担 Researcher、Outline Drafter、Writer、Editor、Reviewer 角色 | Skill 文件与引用资源已存在；脚本经离线测试；OpenCode 2.5.1 下 Skill 运行时加载未实测 | 单会话人工驱动、轻量修订或只需流程约束 | 角色由同一会话模拟，不启动独立 Agent 或后台代理，不代表独立同行评审 |
| B. Agent 协作模式 | 在 OpenCode 中选择 `review-gen/orchestrator` 主 Agent，由其调度 `.opencode/agents/review-gen/` 下六个子 Agent | 7 个 Agent 文件与 V2 权限已通过 CLI 发现与静态验证；真实多 Agent 模型编排与运行时权限未实测 | 需要角色隔离、独立子会话与留痕分工 | 全部 Agent 无 Shell 权限，脚本由操作者运行；编排稳定性未经真实模型试跑确认 |

纯 Skill 模式下，由当前会话承担相应职责；角色分工不代表已启动独立代理或独立同行评审。用户未要求时，不新开会话、调用后台代理、扩大检索数量或写入 Zotero。

## 开始与续跑

先读项目 `review/PROGRESS.md`、`review/state.json` 和 `review/memory/decisions.md`，保留已确认的主题、年份、文献量和暂停点。不存在时建立阶段目录，记录输入来源。使用项目 `.venv`。Zotero 默认只读；不可直改其 SQLite。

涉及Word时，同时读取 `review/format-profile.json`。先查用户、教师、学校或期刊已给的格式要求及模板；未提供且影响交付时，尽早询问，继续独立的内容工作。不能把导出器的默认样式当作课程要求。Word操作环境若提供文档skill和打包运行时，按其规程使用。

遵循用户当次要求。明确要求先给初稿时，可提供标明待审的预览稿，但不能把未通过闸口的稿件标成已接受终稿。用户明确授权与真实回复可以合并确认相邻闸口，记录其原话和覆盖范围，避免重复索要同一确认。

## 七个 Agent 职责与权限

Agent 协作模式使用 `.opencode/agents/review-gen/` 中的 7 个文件；权限为当前 OpenCode 2.5.1 解析的 V2 `permissions` 规则经静态核对的结果，运行时拦截未验证。

| Agent 名称 | 主要职责 | 输入材料 | 输出成果 | 文件写入范围 | 联网能力 | 子Agent调用权限 | 主要限制 |
|---|---|---|---|---|---|---|---|
| `review-gen/orchestrator` | 主流程编排、开工续跑、闸口停审与交接；只调度不写内容 | `review/` 资产与进度、格式配置、用户裁决 | 调度指令、闸口摘要、交接说明 | 无（edit 拒绝） | 拒绝 | 允许调用本组 6 个子Agent（`researcher`、`outline-drafter`、`writer`、`editor`、`reviewer`、`audit-scribe`）；禁止自身与跨系统 | 无 Shell、无联网；不写文件、不改稿、不代替用户裁决；真实编排未实测 |
| `review-gen/researcher` | 检索与提取，建立文献—主题—论断矩阵和证据卡 | `review/corpus/`、`review/evidence/`、项目内 CSV/BIB/RIS、Zotero 元数据与附件 | 检索留痕、候选清单、证据卡与矩阵（只在回复返回） | 无（edit 拒绝） | 拒绝 | 拒绝 | 不写文件、不联网、不启动子代理、不提问；`*.csv`/`*.bib`/`*.ris` 读取范围较宽；Zotero 仅 15 个只读工具 |
| `review-gen/outline-drafter` | 起草概念中心的大纲与各节核心问题 | 已裁决纳入口径、证据卡、文献—主题—论断矩阵 | 大纲、各节来源清单、覆盖边界（只在回复返回） | 无（edit 拒绝） | 拒绝 | 拒绝 | 不写文件、不新增证据卡外事实或题名、不代替用户裁决大纲 |
| `review-gen/writer` | 分节写作，使用完整题名锚点 | 已批准大纲、证据卡、相关文献证据与写作规程 | `review/drafts/**` 草稿、锚点清单、未决问题 | 仅 `review/drafts/**` | 拒绝 | 拒绝 | 不使用池外题名；不写 `manuscript.md`、`outline.md`、`state.json`、`memory/`、`corpus/`、`evidence/`；无 Shell |
| `review-gen/editor` | 调整表达、衔接与组织，保留原意与引用 | `review/drafts/**`、证据卡与写作规程 | 修改后的 `review/drafts/**` 与逐节修改清单 | 仅 `review/drafts/**` | 拒绝 | 拒绝 | 不新增事实、数字、题名或论断，不替换引用锚点；问题退回证据阶段；无 Shell |
| `review-gen/reviewer` | 节级评审（Snyder 四准则）、G3 检索相关性核查、G4 引用三查 | 草稿、证据卡、纳入清单、`review/state.json`、Zotero 只读材料 | 结构化评分、异常清单与审查意见（只在回复返回） | 无（edit 拒绝） | 拒绝 | 拒绝 | 只评不改、不运行 Shell、不执行 approve；自审不冒充独立同行评审；Zotero 仅 15 个只读工具 |
| `review-gen/audit-scribe` | 目录初始化、人工闸口原话与哈希留痕、进度维护 | orchestrator 转交的裁决、评审结果、检查报告与产物信息 | `review/` 下进度、状态、裁决记录、审计与归档文件 | 仅 `review/` 14 项白名单（`PROGRESS.md`、`state.json`、`memory/**`、`30-notes/**`、`corpus/**`、`evidence/**`、`drafts/**`、`audit/**`、`archive/**`、`10-pool.md`、`outline.md`、`manuscript.md`、`90-final.md`、`format-profile.json`）；拒绝 `*.py`、`*.docx`、`*.pdf`、`sources/**` 及其他系统/备份目录 | 拒绝 | 拒绝 | 无 Shell，脚本由操作者运行；可直接编辑 `state.json`、`decisions.md`、`audit/**` 等审批相关文件，属已知 P1 风险；对 `drafts/**`、`manuscript.md`、`90-final.md` 的写权限与“不改正文”正文纪律存在张力 |

- 权限说明：review-gen 7 个 Agent 均以默认拒绝起步，仅允许 `skill: review-gen`、`glob`/`grep`/`list` 与各自的职责读取范围，全部拒绝 Shell、联网、外部目录与敏感文件读取；Zotero 只读仅授予 `researcher` 与 `reviewer`。以上为静态配置验证结果，不代表运行时已实测。
- 提示词纪律（只评不改、不虚构、不改事实、不伪造裁决）不等于 CLI 权限强制；权限也不能替代人工闸口与证据审查。

## 写作与编排规程

1. **检索**：读已有 CSV、Zotero 元数据和附件。按 [retrieval.md](references/retrieval.md) 各做关键词、语义检索；记录工具、查询、返回 key、时间与失败。用户已有足量材料时只核验已有文献的原文，不擅自扩充候选池。
2. **筛选与提取**：按用户范围提议纳排，识别预印本、期刊版、在线年与卷期年的差异。同一研究多版本不重复计数。区分领域研究、统计规范、方法文献；仅有题名不能支撑论断。按 [extraction.md](references/extraction.md) 建文献—主题—论断矩阵和证据卡。
3. **G-纳入**：呈现拟纳入清单、版本、证据层级、待定或排除理由，等待用户裁决后进入正式大纲阶段。缺全文可保留为待定，不能写成已精读。
4. **组织与 G-大纲**：依 [outline.md](references/outline.md) 给出概念中心的大纲、各节问题及支持来源，等待裁决。不要把逐篇摘要拼成综述。材料不足时说明覆盖边界。
5. **生成与编辑**：按 [writing.md](references/writing.md) 每节单独取证后写作，草稿用完整题名锚点 `[[cite:完整题名]]`。Editor 只改表达；新增事实需返回证据阶段。摘要与结论在正文稳定后写。编译脚本拒绝池外题名，不用删除错误引用的方式掩盖问题。
6. **格式编排**：按 [formatting.md](references/formatting.md) 把要求写入可配置的 `format-profile.json`，应用纸张、字体字号、段落、标题、页码及参考文献版式。原生Word样式编排后，校验实际DOCX属性并渲染逐页检查。正文正确、文件成功导出、肉眼不溢出均不能单独证明格式符合要求。仅改格式时保留内容和引用，不重新检索或自动重写正文。
7. **G-引用、审查与 G-终审**：按 [review.md](references/review.md) 检查重要论断、引用与范围，并按完整性、透明性、清晰性、贡献给出自审意见。Word终审必须同时展示格式要求、结构检查和逐页检查结果。记录 AI 核验与人工核验的区别；等待用户决定接受或修改，最多提出三轮修订建议，不自动以分数过关。仅改格式不使正文引用核验失效，但格式方案或排版文件变化后需要重新排版验收和终审。

## 运行环境与脚本调用边界

- 优先使用项目根目录下的 `.venv` 虚拟环境，不把项目依赖安装到全局 Python。Windows 使用 `.venv\Scripts\python.exe`；Linux/macOS 使用 `.venv/bin/python`（仅跨平台使用示例，本次未在 Linux/macOS 实跑）。
- `scripts/workflow.py`：仅依赖 Python 标准库，用于初始化/检查 `review/` 状态、记录四道人工闸口批准与修订、绑定产物 SHA256、按题名白名单编译草稿。它不验证用户身份或原话真实性，不能代替人工判断。
- `scripts/format_docx.py`：依赖 `python-docx`（本机 `.venv` 已安装，实测 1.2.0），按 `review/format-profile.json` 对已有 DOCX 或 Markdown 排版并生成结构检查报告。可选中文课程格式起点为 `assets/chinese-course-paper.json`，教师/学校/期刊模板优先；脚本不替代逐页人工检查，默认拒绝覆盖已存在输出且禁止输入输出同路径，覆盖须显式 `--overwrite`。
- 当前 7 个 Agent 的 Shell 权限全部为拒绝（无 `shell` allow/ask、无 `execute`）。`workflow.py`、`format_docx.py`、检查脚本与测试脚本都必须由操作者在终端手动执行；文档说明不代表 Agent 获得 Shell 能力。
- 回归测试在对应 `scripts` 目录用项目虚拟环境 Python 运行，建议加 `-B` 避免生成字节码缓存：

```powershell
# Windows PowerShell（项目根目录示例）
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
Push-Location .opencode\skills\review-gen\scripts
& $python -B -m unittest -v test_workflow
& $python -B -m unittest -v test_format_docx
Pop-Location
```

```bash
# Linux/macOS 跨平台示例（本次未在该系统实跑）
PYTHON=$(pwd)/.venv/bin/python
(cd .opencode/skills/review-gen/scripts && "$PYTHON" -B -m unittest -v test_workflow)
(cd .opencode/skills/review-gen/scripts && "$PYTHON" -B -m unittest -v test_format_docx)
```

- 正式成果覆盖风险：`workflow.py compile --output` 仅写入新文件，目标已存在时拒绝覆盖，`decide` 会更新 `review/state.json` 并追加写入 `review/memory/decisions.md`；`format_docx.py` 默认不覆盖已有输出。操作前应确认当前版本并备份 `review/`，优先输出到新文件名，不覆盖历史版本或把“待终审”稿件写成终版。

## 闸口与产物

四道人工闸口的先后顺序为 **G-纳入（inclusion）→ G-大纲（outline）→ G-引用（citations）→ G-终审（final）**，与 `scripts/workflow.py` 的 `GATES` 顺序一致。前序闸口未批准时不能批准后续闸口；批准须有真实用户原话与适用范围，记录 `actor: user`、时间、原话、范围与绑定文件哈希并追加到 `review/memory/decisions.md`。任何绑定产物变化都会使已批准状态失效，并使后续依赖闸口回到待定；上游闸口改为修订请求时，后续闸口同样失效。只有实际用户决定才可记录为 `approved`；自审、代码测试通过和用户“继续”均不自动替代文献/大纲/引用/终审判断。`check --stage final` 在缺少有效人工批准时必须失败。

- `inclusion` 绑定 `corpus/source_registry.json`；`outline` 绑定 `outline.md`；`citations` 绑定 `manuscript.md` 与 `evidence/claims.json`；`final` 绑定 `manuscript.md`、`audit/reviewer.md`，若存在 Word 格式配置还必须绑定 `format-profile.json`、`audit/format-check.json`、`audit/format-layout-check.json` 与配置指定的 `output_docx`。
- 题名引用白名单：正文只使用 `[[cite:完整题名]]`，题名不在 `source_registry` 登记池内时编译必须失败；不得通过删除错误引用掩盖问题。最终 Word 须同时有结构检查与逐页检查记录（页数、已检查页、文件哈希一致），人工逐页检查不可省略。
- 产物放 `review/`：`corpus/` 文献池，`evidence/` 提取与论断，`outline.md`，`drafts/sections/`，`manuscript.md`，`format-profile.json`，格式与审阅报告 `audit/`，`memory/decisions.md` 与 `PROGRESS.md`。未通过终审时文件名和状态明确为“待终审”；评审最多三轮建议不构成自动通过理由。
- 学术诚信：严禁虚构文献、题名、页码、数据、实验结果或用户裁决；仅有题名不得支撑论断，缺全文/未核实处如实标注；AI 自审不得冒充独立同行评审。
- 历史来源说明：LiRA 等为原有研究来源与设计参考（如四准则与检索比例方案），不是当前运行时依赖；本 skill 不要求申请模型密钥，也不自动运行原版 LiRA、独立模型或独立同行评审，未运行时不得声称已运行。
