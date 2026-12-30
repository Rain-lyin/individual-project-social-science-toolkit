# 社科研究AI工具箱最小使用案例与示例导航

本导航文档汇总发布版 5 个 Skill 的最小使用案例与离线演示入口。每个案例都提供中文说明、输入材料与预期输出，便于第一次接触本工具箱的社科研究者理解“工具解决什么问题、需要准备什么、怎样发起、会得到什么、哪些步骤要人工确认”。

科研类示例统一使用合成研究主题“**居民收入增长与家庭消费结构升级**”和同一套合成文献编号 `SYN-R01`–`SYN-R05`（另有前序无关记录 `SYN-R06`）。所有合成内容仅用于演示。

## 1. 示例使用说明

- 先读某个案例的 `README.md`，再看 `input/`、`expected-output/` 或离线演示脚本；不要直接对真实研究材料运行会写入/覆盖的命令。
- 本仓库科研类示例全部使用**合成数据或公开元数据演示**：没有真实论文全文、真实个人文献库、真实账号或受限制数据库内容；`SYN-*` 编号、`(fictional)` 刊名、`example.invalid` 链接和模拟结论只用于演示，不得用于正式论文、报告、审批或科研证据。
- 维护类示例的目标 Skill 存为 `skill-example.md`、`original-skill.md` 等文件名，**不会**被 OpenCode 注册为新的正式 Skill；不要在这些示例子目录中创建名为 `SKILL.md` 的文件。
- 所有命令默认以项目根目录为工作目录；示例只在“项目外临时目录”或明确指定的新输出目录中运行，不修改正式科研材料、`review/`、`gap-analysis/`、Agent 或配置。
- 先读统一环境说明：[skill-environment.md](skill-environment.md)。实际独立环境验收结果见根 [README](../README.md) 与 [verification.md](verification.md)。

## 2. 发布版 Skill 示例导航表

| Skill | 示例入口 | 输入样例 | 预期输出 | 验证状态 |
|---|---|---|---|---|
| my-paper-search | [examples/offline-demo/README.md](../.opencode/skills/my-paper-search/examples/offline-demo/README.md) | 合成研究主题、7 条合成记录（6 项唯一文献）、合成筛选标准 | 去重结果、规则预筛、CSV/Markdown/RIS/BibTeX、人工复核摘要 | **离线运行通过**：7→6，拟纳入 1、拟排除 1、待定 4，四种格式通过（无密钥、无联网） |
| review-gen | [examples/minimal-case/README.md](../.opencode/skills/review-gen/examples/minimal-case/README.md) | 合成主题、5 篇合成文献池与笔记 | 主题分类、大纲、综述片段、四道闸口清单（全部未批准） | **静态合成示例 + 脚本测试**：`workflow.py` 闸口/防覆盖与 `format_docx.py` 由测试覆盖；示例内容为静态演示 |
| gap-analysis | [examples/minimal-case/README.md](../.opencode/skills/gap-analysis/examples/minimal-case/README.md) | 与 review-gen 一致的合成纳入池、30-notes、90-final | 3 个候选缺口（全部待裁决）、证据表、裁决模板 | **静态合成示例 + 脚本测试**：`workflow.py` 缺失证据/裁决闸口由测试覆盖；候选内容为静态演示 |
| skill-creator | [examples/minimal-case/README.md](../.opencode/skills/skill-creator/examples/minimal-case/README.md) | 合成用户需求、合成中文摘要 | `skill-example.md`（不是 `SKILL.md`）、静态关键词结果 | **静态合成示例**；`quick_validate.py` 已用于发布版 5 个正式 Skill 的格式检查；未调用 Claude CLI |
| social-science-toolkit | [examples/minimal-case/README.md](../.opencode/skills/social-science-toolkit/examples/minimal-case/README.md) | 进度检查、跨阶段导航、交接检查、维护协调的合成场景 | 路由/进度/交接判断模板 | **静态教学示例**；统一入口本身不启动其他 Skill 或模型 |
| DSH 插件（非 Skill） | [ResearchRabbit 插件 README 与离线演示](../plugins/dsh-researchrabbit-assistant/README.md) | 4 条演示题录元数据、2 篇种子登记、6 条演示导入记录 | 2 篇种子回读；6 条中文件内重复 1、已有 2、疑似 1、新候选 2 | **离线运行通过**（Node.js，无 DSH 账号/密钥） |
| 未发布 Skill | [unpublished-skills.md](unpublished-skills.md) | — | `skill-quality-reviewer`、`skill-improver` 未随仓库提供源码 | 因许可/来源未确认不纳入；安装说明见链接 |

## 3. 科研工作流案例

```text
my-paper-search 离线示例
  （7 条合成记录 → 6 项唯一文献 → 规则建议 1 拟纳入 / 1 拟排除 / 4 待定）
        │
        │  人工：核对题名/年份/版本/全文；建立真实语料登记与证据卡；G-纳入审批
        ▼
review-gen 最小案例
  （5 篇合成文献笔记 → 主题分类 → 概念大纲 → 综述片段 → 四道闸口清单）
        │
        │  人工：整备 review/10-pool.md、review/30-notes/、review/90-final.md
        ▼
gap-analysis 最小案例
  （3 个待裁决候选 → 池内合成证据表 → 人类逐条裁决模板）
        │
        │  真实用户逐条同意/推翻/修正并给出理由；批准定稿 20-gaps.md
        ▼
后续可衔接 proposal-gen（9 个 Agent，生命周期中的 W5；有自身必停闸口）
```

### 3.1 my-paper-search → review-gen

- **传递的材料**：`examples/offline-demo/expected-output/deduplication/papers_unique.csv`、`screening/screening_rules.csv` 和 `literature/` 导出文件是候选来源，不是已纳入综述池。
- **人工需要补充**：核对元数据/版本/全文，建立真实文献池、语料登记与证据卡，确认纳入/排除标准，完成 `review-gen` 的 G-纳入批准。
- **合成示例对应**：`SYN-R01`–`SYN-R05` 的编号、题名和主题在 `my-paper-search` 输入与 `review-gen` 文献池中一致；`SYN-R06` 是前序无关记录，未进入综述池。
- **是否自动**：**否**。没有“检索导出自动变综述文献池”的实现；真实项目需人工整理和审批。

### 3.2 review-gen → gap-analysis

- **传递的材料**：`review-gen` 的综述终稿/证据材料需人工整备为 `gap-analysis` 的 `review/10-pool.md`、`review/30-notes/`、`review/90-final.md`。
- **人工需要补充**：把选题、纳入池、逐篇笔记和综述终稿整理为对应角色；真实全文/锚点/页码；语言确认；若使用 Zotero，需只读连接与全文索引可用性检查。
- **合成示例对应**：`gap-analysis/examples/minimal-case/input/review/30-notes/` 与 `review-gen` 的 5 篇合成笔记逐字一致；`10-pool.md` 与 `90-final.md` 沿用同一主题、编号和方法描述。
- **是否自动**：**否**。`review-gen` 脚本不会自动生成/整理所有这些上游材料；需要人工整备。

### 3.3 gap-analysis → proposal-gen

- **传递的材料**：经真实用户逐条裁决并批准的定稿 `20-gaps.md` 与幸存 gap 清单；不是本案例的 `expected-output/candidate-gaps.md`。
- **人工需要补充**：真实池外核验、全文核对、候选状态确认、用户原话与理由、哈希绑定；下游 `proposal-gen` 自身还有押 gap、押问题、筛假设等必停闸口。
- **是否自动**：**否**。本案例没有批准任何缺口，也没有调用 `proposal-gen`；不能把候选/待裁决文本直接交给它作为已成立前提。

## 4. Skill 维护工作流案例

发布版包含 `skill-creator` 的最小合成案例（`academic-keyword-extractor`）：

```text
skill-creator 最小案例
  合成用户需求 → SKILL 结构（skill-example.md，不是 SKILL.md）→ 关键词结果
        │
        │  如需质量评审与按计划改进：对应 skill-quality-reviewer / skill-improver
        │  这两个 Skill 因许可与来源未确认未收录源码（见 unpublished-skills.md）
        ▼
由维护者人工核对、确认范围、完整备份、修改并重新验证
```

- `skill-creator` 案例展示的是合成目标设计与预期关键词结果；不注册到本项目，不调用 Claude CLI。
- 原项目中的 `skill-quality-reviewer` 与 `skill-improver` 合成案例**没有随本仓库发布**（源码未纳入）；不要期待在本仓库中找到对应目录。
- 质量评审与改进仍可由维护者人工完成；`skill-creator` 的格式验证器可用于验证修改后的 Skill 结构。

## 5. 各阶段输入输出对应关系

| 阶段/工具 | 主要输入 | 主要输出 | 人工补充或转换 |
|---|---|---|---|
| my-paper-search 离线示例 | 合成主题、CSV 记录、筛选标准 JSON | 去重表、规则预筛表/汇总、导出文件、人工复核摘要 | 真实检索结果需人工核对元数据、全文和标准；`拟纳入` 不是最终批准 |
| review-gen 最小案例 | 合成主题、文献池、逐篇笔记 | 主题分类、静态大纲、静态综述片段、闸口清单 | 真实使用需真实语料登记、证据卡、原文定位、四道闸口真实用户决定 |
| gap-analysis 最小案例 | 合成 `10-pool.md`、`30-notes/`、`90-final.md` | 候选缺口、证据表、裁决模板（全部待裁决） | 真实使用需池外核验、全文/索引、逐条用户裁决、哈希绑定 |
| skill-creator 最小案例 | 合成用户需求、合成中文摘要 | `skill-example.md`、静态关键词结果 | 安装时自行在独立目录创建 `SKILL.md`；不注册到本项目；不调用 Claude CLI |
| social-science-toolkit 最小案例 | 合成进度/交接/维护场景 | 路由、进度与交接判断模板 | 依赖真实状态、审批与产物；不自动执行其他 Skill |
| dsh-researchrabbit-assistant 离线演示 | 仓库内演示题录与种子 | 回读 2 篇种子；导入 6 条演示记录的分类结果 | 演示数据不代表真实 ResearchRabbit 推荐或全文入库 |

## 6. 人工审批及数据转换要求

- **my-paper-search**：筛选标准需由研究者确认真实；规则建议 `拟纳入` 只表示候选，必须人工核对全文和标准；示例中的 `confirmed_by_user: true` 是合成演示开关，不是真实批准。
- **review-gen**：四道闸口 `inclusion → outline → citations → final` 均须真实用户决定，原话/范围/时间/哈希绑定；任何绑定产物变化会使已批准状态失效；示例 `approval-checklist.md` 全部是待确认状态。
- **gap-analysis**：候选缺口默认待裁决，必须由真实用户逐条 `agree/overturn/revise` 并给理由；本案例没有池外检索、没有正式审批；下游 `proposal-gen` 不能越过人工闸口。
- **skill-creator**：示例修改前需用户确认范围并备份；质量报告和评分不是自动批准；改进计划不是执行指令。
- **数据转换**：my-paper-search 导出 → review-gen 语料/证据；review-gen 交付物 → gap-analysis 的 `10-pool.md`/`30-notes/`/`90-final.md`；gap-analysis 批准稿 → proposal-gen。这些**均未实现自动转换**，需人工整理文件并执行审批；不要假设有统一调度 Skill。

## 7. 示例验证方法

所有 Python 命令优先使用项目 `.venv` 解释器和 `-X utf8 -B`，避免 Windows cp936 编码问题和字节码缓存。

- **my-paper-search 离线演示**：在项目根目录执行 `.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\my-paper-search\scripts\offline_demo.py`。脚本使用临时目录，不留下输出文件；若需保留，可追加 `--output-dir <新目录>`（目录必须不存在）。可检查 `papers_unique.csv` 数据为 6 项唯一文献、规则建议为 1 拟纳入 / 1 拟排除 / 4 待定、`literature/` 有 CSV/Markdown/RIS/BibTeX 四种格式；输出中 `human_decision` 应为空。
- **ResearchRabbit 插件离线演示**：在项目根目录执行 `node plugins\dsh-researchrabbit-assistant\demo\run.mjs`；脚本会断言 2 篇种子回读与 `[6, 1, 2, 1, 2]` 的分类计数。无需 DSH 登录或密钥。
- **skill-creator**：格式验证器已用于发布版 5 个正式 Skill 的 `Skill is valid!` 检查；最小案例的 `skill-example.md` 是静态合成示例，不要在正式 `.opencode/skills/` 中创建示例 `SKILL.md`。如需验证示例副本，请复制到项目外临时目录并自行改名/补充 frontmatter 后运行 `quick_validate.py`。
- **review-gen**：`scripts/test_workflow.py` 与 `scripts/test_format_docx.py` 在独立临时目录/夹具中测试闸口、编译防覆盖与 Word 格式；不触碰正式 `review/`。
- **gap-analysis**：`scripts/test_workflow.py` 在独立临时目录测试缺失证据、未裁决闸口与撤回失效；不写入正式 `gap-analysis/`。
- **social-science-toolkit**：静态教学示例，用于阅读预期输出形态；真实进度/交接判断依赖实际项目和审批记录。

## 8. 已知限制及未验证功能

- **合成材料不是真实研究证据**：任何合成摘要、模拟结论、示例关键词、主题分类、综述片段或候选缺口都不得用于正式论文、报告或政策建议。
- **外部服务未在本次独立验收中调用**：真实文献 API/CNKI、arXiv、OpenAlex、Crossref、SerpAPI、WoS、AMiner、Zotero 只读 MCP 与全文索引、StatsPAI MCP、Word/LibreOffice/PDF 渲染环境均未在本次验收中真实调用。
- **模型与多 Agent 未验证**：真实模型会话、`review-gen` 7 Agent、`gap-analysis` 5 Agent、`proposal-gen` 9 Agent 的运行时编排、角色隔离和权限拦截未完成真实模型试跑；本次仅做静态配置/权限/协议检查。
- **skill-creator 高级能力未验证**：Claude CLI 评测/描述优化、`run_eval.py`/`run_loop.py`、浏览器查看器、完整打包未在本次独立验收中运行；示例关键词结果与报告是静态演示。
- **未发布维护类 Skill**：`skill-quality-reviewer` 与 `skill-improver` 源码未收录，其示例与脚本不在本仓库；如自行安装，需先确认授权并按 `docs/unpublished-skills.md` 核对路径与限制。
- **没有自动流水线**：阶段之间的衔接都包含人工转换、确认和审批；没有创建自动调度六个/五个 Skill 的执行器。

## 9. 合成数据与学术诚信声明

> **本仓库示例中标注为合成/演示的数据仅用于演示工具操作、数据结构和科研工作流，不构成真实研究证据，不得用于正式学术引用。**

- 科研类合成标识：`SYN-R01`–`SYN-R05` 为合成文献编号；题名以 `Synthetic study` 开头；作者为 `SYN-Rxx Synthetic Research Team`；刊名含 `(fictional)`；DOI 为空；URL 使用保留域名 `example.invalid`；模拟结论不报告真实系数、显著性、样本量或政策结论。
- ResearchRabbit 插件 demo 与测试夹具使用 4 条演示题录元数据、2 条演示种子登记与合成测试记录；未复制个人文献库、真实账号或论文全文，也不代表 ResearchRabbit 平台真实推荐。
- `my-paper-search/examples/minimal-case/` 保留公开 API 返回的公开题录元数据示例，用于展示字段与输出结构；不是论文全文，也不代表纳入综述的证据。
- 没有虚构真实作者、期刊卷期、页码或 DOI；没有把预期输出冒充实际模型/检索运行结果；没有把合成审批模板当作真实用户批准。
- 真实使用时，研究者仍需完成全文阅读、证据核验、人工审批和学术写作责任；AI 或规则输出不能替代研究者的判断。
