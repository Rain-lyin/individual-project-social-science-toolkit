# 社科研究AI工具箱



**Social Science Research AI Toolkit**



一个面向社会科学研究的个人科研工具栈：把多源文献检索、人在环路的综述生成、研究缺口分析、开题假设 Agent 系统、两个 DeepSeek Harness（DSH）插件，以及一个基于 Mesa / networkx / Streamlit 的家庭消费结构升级多智能体仿真模块，整理到同一个可下载、可复现的仓库中。本仓库为课程 W8/W9 个人科研工具栈与 Lesson8 独立仿真项目的正式发布整理版本，面向老师与同学检查、下载和独立运行。



> 本仓库**没有为整个项目指定统一的开源许可证**；各组件来源、许可证与再分发状态见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。`skill-quality-reviewer` 与 `skill-improver` 因许可/来源未确认，**未收录源码**，见 [docs/unpublished-skills.md](docs/unpublished-skills.md)。



## 1. 项目简介



社科研究常常跨越多个阶段：提出研究问题 → 多源文献检索 → 去重与筛选 → 精读与综述 → 缺口识别与人工裁决 → 开题准备。每个阶段既需要可复现的脚本/提示词，也需要研究者本人保留审批权。



本工具箱把这一流程拆成职责清晰、可以独立使用的工具：



- **3 个科研执行类 Skill**：`my-paper-search`、`review-gen`、`gap-analysis`；

- **1 个统一导航入口 Skill**：`social-science-toolkit`（只做导航、进度和交接检查，不自动串联）；

- **1 个维护类 Skill**：`skill-creator`（创建/验证 Skill）；

- **3 套共 21 个 Agent**：`review-gen`（7）、`gap-analysis`（5）、`proposal-gen`（9，Agent 系统，不是 Skill）；

- **2 个自研/改进 DSH 插件**：`dsh-researchrabbit-assistant`、`composer-counter`；

- **1 个独立仿真项目**：`simulations/household-consumption-simulation/`，中文名称“居民收入与家庭消费结构升级多智能体仿真系统”（Household Consumption Structure Simulation）；使用 Mesa 3 + networkx 规则型家庭 Agent 与 Streamlit 配置台，采用**独立 `requirements.txt` 与独立虚拟环境**，不并入根依赖；其 100 个 Mesa 家庭 Agent 属于仿真世界，**不计入**上文 21 个 OpenCode 科研 Agent；

- **三个无需 API Key 的离线/独立演示**（两个工具箱离线演示 + 一个独立仿真项目）与配套测试、合成示例、模板和文档。



## 2. 项目解决的社科研究问题



| 研究痛点 | 本工具箱的应对 |

|---|---|

| 文献分散在 arXiv、OpenAlex、Crossref、Google Scholar、WoS、AMiner、知网等多个来源，检索过程难复现 | `my-paper-search` 统一检索入口、保存原始记录与来源状态、稳定 `paper_id` 去重、规则预筛与 CSV/Markdown/RIS/BibTeX 导出；规则建议不是最终纳入 |

| 综述写作容易“编引用”、跳过人工判断，或误覆盖已有稿件 | `review-gen` 以已有文献库为输入，强制四道人工闸口（纳入→大纲→引用→终审），引用白名单与哈希绑定，编译拒绝覆盖原稿/已有输出 |

| 从综述提炼“研究缺口”时容易把主观印象当证据，或让 AI 代替研究者裁决 | `gap-analysis` 区分池内抽取、池外核验、侦察与 MVR，候选缺口默认待裁决，要求真实用户逐条 `agree/overturn/revise` |

| 从缺口到研究问题/假设的流程复杂 | `proposal-gen` 提供 9 个协作 Agent，各闸口必须停下等待操作者，不自动冒充正式开题报告 |

| 多个工具之间缺少衔接规则，容易误把合成示例当正式材料 | `social-science-toolkit` 提供只读导航、进度诊断与材料交接检查；只给建议，不自动执行 |

| Skill 创建与格式检查繁琐 | `skill-creator` 提供基础创建指导、`quick_validate.py` 格式验证与打包/评测脚本文档（Claude CLI 专用评测分支未验证） |

| ResearchRabbit 导出文件与已有文献库合并麻烦，个人路径写死导致无法迁移 | `dsh-researchrabbit-assistant` 通过标准 BibTeX/RIS/CSV 文件交换实现导入、三层去重、候选标记与导出；默认使用插件内演示库，支持可迁移数据目录 |

| 缺少可直接向老师展示、无需 API Key 的最小运行示例 | 提供 `my-paper-search` 与 ResearchRabbit 插件两个离线演示，已在独立虚拟环境中实际验证 |

| 想用可复现的多智能体仿真演示收入增长/低收入补贴对家庭消费结构升级的模型内影响 | `simulations/household-consumption-simulation/` 提供 100 个家庭 Agent × 30 轮的 Mesa + networkx 规则模型、A/B 干预、同伴影响敏感性、固定 seed 复现、10 seed 配对与 Streamlit 配置台；全部为合成仿真数据，不调用真实 LLM/API |



## 3. 整体工作流程



```text

研究问题与检索策略（研究者确认）

        │

        ▼

my-paper-search：多源检索 / 原始留存 / 去重 / 规则预筛 / 导出

        │  ← 人工核对题名、版本、全文与纳排标准；G-纳入审批

        ▼

review-gen：提取 → 主题分类 → 大纲 → 写作 → 编辑 → 引用核验 → Word 排版

        │  ← 四道人工闸口：G-纳入 → G-大纲 → G-引用 → G-终审

        ▼

gap-analysis：池内四层抽取 → 池外核验 → 四维侦察 → MVR → 候选缺口

        │  ← 研究者逐条裁决（agree / overturn / revise）并给出理由

        ▼

proposal-gen（9 Agent，非 Skill）：问题凝练 → 假设生成 → 排序对辩 → 概述

        │  ← 闸口 0、1、2 与概述审定；由操作者主动选择主 Agent

        ▼

研究者撰写正式开题报告 / 论文（工具不替代研究者）

```



**这不是自动流水线。** 阶段之间没有自动转换程序，所有材料交接均需人工整理、核对与审批；`social-science-toolkit` 只帮助判断“缺什么、下一步该做什么”。



## 4. 工具清单及功能对照表



| 名称 | 类型 | 解决什么问题 | 主要入口 | 最小案例/演示 | 本次状态 |

|---|---|---|---|---|---|

| `social-science-toolkit` | Skill（自研统一入口） | 跨阶段导航、进度诊断、交接检查 | `.opencode/skills/social-science-toolkit/` | `examples/minimal-case/`（静态合成示例） | 已发布；结构与注册检查通过 |

| `my-paper-search` | Skill（二次开发/改进） | 七源检索、留存、去重、预筛、四格式导出 | `.opencode/skills/my-paper-search/` | `examples/offline-demo/` + `scripts/offline_demo.py` | 离线演示与 Python 测试通过 |

| `review-gen` | Skill（二次开发/改进） | 人在环路的主题综述与 Word 格式 | `.opencode/skills/review-gen/` | `examples/minimal-case/` | 工作流/格式测试通过 |

| `gap-analysis` | Skill（二次开发/改进） | 研究缺口识别、核验、侦察与裁决 | `.opencode/skills/gap-analysis/` | `examples/minimal-case/` | 工作流测试通过 |

| `proposal-gen` | Agent 系统（二次开发/改进，**不是 Skill**） | 问题凝练、假设生成与排序、研究概述 | `.opencode/agents/proposal-gen/`（主 Agent：`orchestrator`） | 无独立最小示例；由 `gap-analysis` 获批缺口衔接 | 21 Agent 静态配置/权限检查通过；真实多 Agent 未实测 |

| `skill-creator` | Skill（第三方/课程工具，保留 Apache-2.0 许可证文本） | 创建/验证/打包 Skill 与评测脚本文档 | `.opencode/skills/skill-creator/` | `examples/minimal-case/` | 格式验证通过；Claude CLI 评测分支未验证 |

| `skill-quality-reviewer` | 维护类 Skill（**未收录源码**） | Skill 质量评审与改进计划 | 不在仓库中 | 无 | 许可/来源未确认，见 `docs/unpublished-skills.md` |

| `skill-improver` | 维护类 Skill（**未收录源码**） | 按改进计划修改 Skill | 不在仓库中 | 无 | 许可/来源未确认，见 `docs/unpublished-skills.md` |

| `dsh-researchrabbit-assistant` | DSH 插件（自研改进，基于课程版本 1.0.0） | ResearchRabbit 文件交换、种子管理、去重与导出 | `plugins/dsh-researchrabbit-assistant/` | `demo/run.mjs` + `demo/` 题录 | 离线演示与 Node 测试通过；DSH 工作台 E2E 未运行 |

| `composer-counter` | DSH 插件（自研） | 输入框字符计数 | `plugins/composer-counter/` | `test.mjs`（模拟客户端） | Node 测试通过；DSH 界面未实测 |

| 居民收入与家庭消费结构升级多智能体仿真系统（Household Consumption Structure Simulation） | 独立仿真项目（Mesa + networkx + Streamlit；**不是** OpenCode Skill/Agent） | 收入增长与消费结构升级、低收入补贴 A/B、同伴影响敏感性、可复现留痕 | `simulations/household-consumption-simulation/` | `examples/minimal_run.py`（10 家庭 × 3 轮） | 已发布；29 项 pytest、7 张图、独立环境安装与运行验收通过 |



## 5. 自研工具、二次开发及第三方工具分类



| 分类 | 组件 | 说明 |

|---|---|---|

| 自主开发 | `social-science-toolkit` 统一入口 | 本发布版新增的导航/进度/交接规则；不执行科研任务 |

| 自主开发 | `composer-counter` | 最小 DSH 本地插件；仅注册界面槽位与字符计数 |

| 自主开发 | 家庭消费结构升级多智能体仿真系统（`simulations/household-consumption-simulation/`） | 课程 Lesson8 独立仿真模块（路线 A Mesa/networkx 规则世界 + 路线 B Streamlit）；纯规则型、运行时无 LLM 调用；使用独立依赖与虚拟环境，不属于 5 个 Skill / 21 个 OpenCode Agent |

| 自主开发/改进 | `dsh-researchrabbit-assistant` | README 自述为基于课程版本 1.0.0 的可迁移改进副本；发布前已消除固定研究目录依赖并提供离线 demo/测试 |

| 二次开发/改进（基于课堂 W2–W5 带练基线） | `my-paper-search`、`review-gen`、`gap-analysis`、`proposal-gen` Agents | 按课程作业规则，改进版计为“自研”，但**不声称原始基线为从零原创**；改进点与效果见第 6 节 |

| 第三方/课程工具（保留许可证后纳入） | `skill-creator` | 目录内带 Apache-2.0 `LICENSE.txt`；上游作者与版本未在目录内明确标注；发布副本含 UTF-8 兼容小修改 |

| 来源/许可未确认（不纳入源码） | `skill-quality-reviewer`、`skill-improver` | 无许可证文件、未注明作者/来源/再分发许可；只提供安装说明（`docs/unpublished-skills.md`） |

| 外部工具/服务（不打包） | OpenCode、DSH、Python、Node.js、Zotero MCP、StatsPAI、各文献 API/CNKI、ResearchRabbit 等 | 各自遵循其许可证与服务条款；本仓库不代表其官方 |



## 6. 自主开发贡献与改进效果



本发布版优先采用 Codex 完成的一轮改进版本，未用旧版覆盖。主要贡献与改进效果：



1. **消除 ResearchRabbit 插件的固定绝对路径依赖**：默认数据根改为插件内 `demo/`，支持 `dataRoot`/`RESEARCHRABBIT_DATA_ROOT` 显式指定资料目录；换到中文和空格路径仍可运行；提供可迁移性测试。

2. **增加独立的文献检索离线演示**：`my-paper-search/scripts/offline_demo.py` 用合成 7 条记录验证去重、预筛与四种导出格式，不需要 API Key、模型、联网或第三方包；改进效果是老师可一键复现核心流程，且不碰真实文献库。

3. **增加 ResearchRabbit 插件离线演示与示例题录**：`demo/run.mjs` 使用 4 条演示题录元数据与 2 篇种子登记，验证 2 篇种子回读与 6 条导入记录的分类；不复制个人文献库和论文全文。

4. **修复新目录下缺少结果目录导致的测试失败**：相关路径定位逻辑改为在缺少旧结果目录时使用可用默认目录/显式输出路径，使新环境与迁移目录可测试。

5. **修复 CSV 重复 `paper_id` 列**：预筛输出不再产生重复列名，离线演示中增加列名唯一性断言。

6. **增加 review-gen 编译防覆盖机制**：`workflow.py` 的 `compile` 拒绝输出到已存在文件（包括输入原稿），防止误覆盖；并增加回归测试。

7. **改善 UTF-8 编码兼容性**：`skill-creator` 验证脚本、检索/预筛脚本等在 Windows 中文环境下更稳健；文档统一建议 `-X utf8 -B`；不修改系统永久编码设置。

8. **增加插件可迁移性测试**：`tests/portable.test.mjs` 验证默认示例库、中文/空格临时路径、换库后状态不串用等；独立环境验收中再次复跑。

9. **发布整理与许可合规**：建立发布目录、精简合并依赖、完善 `.gitignore` 与脱敏模板、敏感信息检查、保留 `skill-creator/LICENSE.txt`、对许可未确认的两个维护类 Skill 不公开源码，并完成独立虚拟环境安装与离线验收（结果见第 16 节与 [docs/verification.md](docs/verification.md)）。



> 原项目历史环境记录的测试基准为 82 项通过；本次独立环境按实际发现数量执行，不把 82 写死为成功条件。实际结果见第 16 节。



## 7. 仓库目录结构



```text

individual-project-social-science-toolkit/

├── README.md                          # 本文件

├── requirements.txt                   # Python 直接依赖（固定版本）

├── .gitignore                         # 凭据/虚拟环境/缓存/输出/内部记录忽略规则

├── .env.example                       # 脱敏环境变量模板（无真实密钥）

├── THIRD_PARTY_NOTICES.md             # 来源、许可证与致谢

├── .opencode/

│   ├── skills/

│   │   ├── social-science-toolkit/    # 统一导航入口

│   │   ├── my-paper-search/           # 七源检索、离线演示、测试、示例

│   │   ├── review-gen/                # 综述工作流、Word 格式、测试、示例

│   │   ├── gap-analysis/              # 缺口工作流、Agent 验证脚本、示例

│   │   └── skill-creator/             # 创建/验证/打包脚本与 Apache-2.0 LICENSE.txt

│   └── agents/

│       ├── review-gen/                # 7 个 Agent

│       ├── gap-analysis/              # 5 个 Agent

│       └── proposal-gen/              # 9 个 Agent（Agent 系统，非 Skill）

├── plugins/

│   ├── dsh-researchrabbit-assistant/  # 文献发现助手插件 + demo + 测试

│   └── composer-counter/              # 输入框字符计数器插件 + 测试

├── simulations/

│   └── household-consumption-simulation/   # Lesson8 独立仿真项目（独立 requirements.txt 与 .venv；不是 Skill/Agent）

│       ├── README.md / DESIGN.md / requirements.txt

│       ├── run_simulation.py / run_experiments.py / app.py

│       ├── configs/ / src/ / tests/ / examples/ / docs/

│       └── outputs/                        # 公开参考结果（基准、干预、敏感性、复现、多 seed、7 张图）

├── docs/

│   ├── skill-environment.md           # 环境、依赖与 API Key 指南

│   ├── skill-examples.md              # 全部最小案例导航

│   ├── unpublished-skills.md          # 未收录源码的 Skill 说明与安装方法

│   └── verification.md                # 独立环境验收记录（摘要）

└── examples/

    ├── README.md                      # 两个离线演示与示例导航

    └── run-offline-demos.ps1          # 可选一键离线演示入口

```



未包含：真实 `.env`、`.venv`、`node_modules`、`__pycache__`、浏览器个人配置、真实论文全文/个人文献库、正式科研成果目录（`review/`、`gap-analysis/`、`proposal/`）、`backups/`、`migration-evidence/`、内部改进核对文件与交接记录。独立仿真项目目录不包含 `.venv`、缓存、用户复跑生成的 `runs/`；其公开参考结果保留在 `simulations/household-consumption-simulation/outputs/`。



## 8. Windows 环境安装步骤



以下命令均在**项目根目录**（包含本 README 的目录）的 PowerShell 中执行。验收机为 Windows 11 + Python 3.13.17 + Node.js 26.13.0；课程推荐 Python 3.13 与 Node.js LTS 24.x。



### 8.1 前置条件



1. **Python 3.13.x**（本次验证 3.13.17）：`python --version` 应为 3.13.x。若 `python` 不指向 3.13，请用完整路径或 `py -3.13`。

2. **Node.js**（本次验证 26.13.0；LTS 24.x 亦可）：`node --version` 可用。两个插件无 npm 第三方依赖，**不需要 `npm install`**。

3. **Git**（仅克隆/上传仓库需要）：本仓库已通过 Git 提交并发布到 GitHub；老师/同学下载 ZIP 不需要 Git，克隆或后续上传需先安装 Git（`git --version`）。

4. **OpenCode CLI 2.5.1**（可选，用于实际加载 Skill/Agent 与只读注册检查）：`opencode --version`。仅运行离线演示与测试不需要 OpenCode 会话。

5. **系统浏览器 Edge/Chrome**（可选，`my-paper-search` 的本地 CNKI mock 测试与真实 CNKI 流程需要）：本次验收机使用系统 Edge；也可另行执行 Playwright Chromium 安装。



### 8.2 创建独立虚拟环境并安装依赖



```powershell

# 在项目根目录

python --version

python -m venv .venv

.\.venv\Scripts\python.exe --version

.\.venv\Scripts\python.exe -m pip install -r requirements.txt

.\.venv\Scripts\python.exe -m pip check

```



- 以上命令不会使用 `--system-site-packages`，不会安装到全局 Python。

- `requirements.txt` 只列 5 个直接依赖（`PyYAML==6.0.4`、`python-docx==1.2.0`、`python-dotenv==1.2.4`、`playwright==1.65.2`、`pypdf==7.2.0`），不是完整环境 `pip freeze`；传递依赖由 pip 从包元数据解析。

- 预期 `pip check` 输出 `No broken requirements found.`。

- 若只需要离线演示，Python 标准库已足够；推荐仍按上面步骤完成，以便同时运行全部测试。

- **独立仿真项目不并入根 `requirements.txt`**：`simulations/household-consumption-simulation/` 有自身的 `requirements.txt`（mesa、networkx、numpy、pandas、matplotlib、streamlit、pytest），需在该子目录单独创建虚拟环境安装，见第 11 节演示三。



### 8.3 可选：安装 Playwright Chromium



若没有系统 Edge/Chrome，或 CNKI 流程找不到系统浏览器：



```powershell

.\.venv\Scripts\python.exe -m playwright install chromium

```



该步骤会下载浏览器组件；不是 pip 依赖。CNKI 登录/验证码/机构授权由用户本人在可见浏览器中处理，本工具箱不绕过任何限制。



## 9. Python、Node.js、OpenCode 版本及依赖



| 组件 | 本次独立验收版本 | 是否 pip/npm 依赖 | 说明 |

|---|---|---|---|

| 操作系统 | Windows 11 | — | Linux/macOS 未完整验证 |

| Python | 3.13.17（系统 Python，新建独立 `.venv`） | — | 课程口径 Python 3.13.x |

| PyYAML | 6.0.4 | pip | `skill-creator`、`gap-analysis` |

| python-docx | 1.2.0 | pip | `review-gen` |

| python-dotenv | 1.2.4 | pip | `my-paper-search`（真实 .env 读取） |

| playwright | 1.65.2 | pip | `my-paper-search` CNKI 浏览器流程与 mock 测试 |

| pypdf | 7.2.0 | pip | `my-paper-search` CNKI PDF 校验 |

| Node.js | 26.13.0 | — | 两个插件只用内置模块，无 npm 第三方依赖 |

| OpenCode CLI | 2.5.1 | — | Skill/Agent 宿主；本次只做只读发现检查 |

| DSH 宿主 | 未安装/未运行 | — | 完整插件工作台需要；离线 demo/test 不需要 |

| 浏览器 | Microsoft Edge（系统） | — | 仅用于本地 mock 页面测试 |

| Zotero MCP / StatsPAI MCP | 未连接 | — | 可选外部服务，不写入 `requirements.txt` |



## 10. 快速开始



创建虚拟环境并安装依赖后，在项目根目录依次运行两个离线演示：



```powershell

.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\my-paper-search\scripts\offline_demo.py

node plugins\dsh-researchrabbit-assistant\demo\run.mjs

```



也可以使用一键入口（等价调用上述两个原生命令）：



```powershell

powershell -ExecutionPolicy Bypass -File examples\run-offline-demos.ps1

```



两个演示都不访问真实 API/数据库、不调用模型、不使用个人账号或文献库。预期输出与验证结果见下一节。第三个无 API Key 的独立演示为 Lesson8 家庭消费结构升级多智能体仿真，见第 11 节演示三（使用仿真子目录自己的虚拟环境与依赖，不与根 `.venv` 混用）。



## 11. 老师快速体验：无需 API Key 的离线演示与独立仿真



### 演示一：my-paper-search 离线文献检索流程



**命令**（在项目根目录）：



```powershell

.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\my-paper-search\scripts\offline_demo.py

```



**读取的文件**：`.opencode/skills/my-paper-search/examples/offline-demo/input/` 下的合成主题、`synthetic-records.csv` 与 `screening-criteria.json`。脚本只读取合成配置（若 `synthetic` 不为真或含真实 `reference_pools`/`identity_registry` 会拒绝运行）。



**预期输出**：



- 原始 **7** 条合成输入记录 → 去重后 **6** 条唯一文献；

- 规则预筛建议：`拟纳入 1`、`拟排除 1`、`待定 4`（`human_decision` 全部为空，需人工决定）；

- 成功验证 **CSV、Markdown、RIS、BibTeX** 四种格式导出；

- 不依赖真实 API Key、模型账户或个人文献库；默认使用临时目录，不在仓库留下文件。



**保留输出（可选）**：



```powershell

.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\my-paper-search\scripts\offline_demo.py --output-dir demo-01

```



`demo-01` 必须是不存在的新目录（若已存在脚本会报错并退出，不覆盖）。生成结构包括去重表、筛选汇总与 `literature/` 四格式文件；可在 `examples/offline-demo/expected-output/` 查看期望结果。



**脚本核心断言**（输出异常会非零退出）：`raw_records == 7`；唯一 `paper_id` 数量为 6；建议计数为 `{"拟纳入": 1, "拟排除": 1, "待定": 4}`；导出 `literature` 6 条与 `included` 1 条均包含 CSV/Markdown/RIS/BibTeX 且非空。



### 演示二：ResearchRabbit 自研插件离线演示



**命令**（在项目根目录）：



```powershell

node plugins\dsh-researchrabbit-assistant\demo\run.mjs

```



**读取的文件**：`plugins/dsh-researchrabbit-assistant/demo/` 下的 `papers_unique.csv`（4 条演示题录）、`registry.json`（2 篇演示登记）与 `seeds.bib`（2 篇种子）。



**预期输出**：



- **2 篇种子题录回读成功**（DOI 断言：`10.1007/s10644-023-09571-z`、`10.3390/su15108041`）；

- **6 条演示导入记录**；

- 分类计数：文件内部重复 **1**、库中已有 **2**、疑似重复待核 **1**、新增候选 **2**；

- 不依赖真实 API Key、模型账户、个人文献库或真实 ResearchRabbit 账号；不需要 DSH 登录或 `npm install`。



> 两个演示均已在独立于原项目的中文+空格路径临时副本中实际运行并通过（退出码、重复运行、无意外文件等详见 [docs/verification.md](docs/verification.md)）。



### 演示三：居民收入与家庭消费结构升级多智能体仿真（无需 API Key）



**项目中文名称**：居民收入与家庭消费结构升级多智能体仿真系统

**英文名称**：Household Consumption Structure Simulation

**位置**：[simulations/household-consumption-simulation/](simulations/household-consumption-simulation/)（独立模块，不是 OpenCode Skill/Agent）



**功能概述**：使用 **Mesa 3** 构建 100 个异质性家庭 Agent、**networkx** 构建 Watts–Strogatz 小世界网络，以纯规则型 Agent 模拟收入增长、预算约束下的生存型/发展型/享受型消费分配与同步同伴影响；提供 **Streamlit 交互配置台**、完整 `run.json`/CSV 留痕与 7 张 300dpi 图表。主要实验包括：



- **基准**：100 个家庭 Agent × 30 轮（seed=42）；

- **A/B 政策干预**：低收入组（30 户）自第 5 轮起按初始收入 10% 补贴，其余 70 户补贴为 0；两组共享同一初始家庭、网络、seed 与外生冲击序列；

- **参数敏感性**：同伴影响强度 0 / 0.2 / 0.4 / 0.6，仅改变该参数；

- **固定随机种子复现**：同配置同 seed 两次运行 3131 条模型记录哈希完全一致（最大绝对差 0.0）；

- **多随机种子配对验证**：seed 42–51 共 10 个 seed 的 A/B 配对差异；

- **Streamlit 界面**：配置参数 → 开始仿真 → 查看指标卡/网络/趋势/A-B 对照图 → 下载 CSV；全部实时调用模型计算。



**从仓库根目录执行的完整可复制命令**（PowerShell；仿真项目使用自己独立的 `.venv` 与 `requirements.txt`，不复用、也不修改根 `.venv`）：



```powershell

# 0) 从仓库根目录进入仿真子目录

Set-Location simulations\household-consumption-simulation



# 1) 创建独立虚拟环境并安装仿真项目自己的依赖

python --version

python -m venv .venv

.\.venv\Scripts\python.exe -m pip install -r requirements.txt

.\.venv\Scripts\python.exe -m pip check



# 2) 最小示例：10 个家庭 × 3 轮，纯内存运行，不写文件

.\.venv\Scripts\python.exe -X utf8 -B examples\minimal_run.py



# 3) 单次基准仿真：写入新的 runs\ 目录，不覆盖公开参考结果 outputs\

.\.venv\Scripts\python.exe -X utf8 -B run_simulation.py --config configs\baseline.json --output-dir runs\demo-baseline



# 4) 全部实验（基准、A/B、同伴强度敏感性、固定 seed 复现、10 seed 配对、7 张图）

#    输出到新的 runs\ 目录；若该目录已存在，请换一个新目录名或显式加 --overwrite

.\.venv\Scripts\python.exe -X utf8 -B run_experiments.py --output-root runs\demo-experiments



# 5) 自动化测试（独立仿真项目 29 项）

.\.venv\Scripts\python.exe -m pytest -q



# 6) 启动 Streamlit 配置台（本地浏览器打开 http://localhost:8501；本仓库未部署在线版）

#    此命令会占用当前终端，按 Ctrl+C 停止；如需免自动打开浏览器可加 --server.headless true

.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8501



# 7) 返回仓库根目录

Set-Location ..\..

```



**输出与已有结果说明**：



- 仓库已提交的 [outputs/](simulations/household-consumption-simulation/outputs/) 是本次公开的**参考实验结果**（52 个文件：基准、干预、4 组敏感性、复现检查、10 seed 配对、7 张图与汇总）；仿真程序默认**拒绝覆盖非空输出目录**，因此上面复跑命令都写入独立的 `runs\...` 目录，`runs/` 已被 `.gitignore` 忽略；如需重复使用同一目录名，请先换一个新目录名，或显式使用 `--overwrite`（会清空该目录）。

- 最小示例预期成功运行 3 轮并打印三类消费占比之和为 1；全部实验预期生成 52 个输出文件（含 7 张 PNG）；测试预期 `29 passed`。

- 仿真运行时 `llm_calls=0`、`api_calls=0`、`tokens=0`、`cost_usd=0`，**不需要任何 API Key**；仅首次 `pip install` 需要访问公开 PyPI/镜像。



**代表性图表（仿真数据；由 `outputs/` 真实结果生成，GitHub 可直接预览）**：



![图1 家庭社会关系网络（仿真数据）](simulations/household-consumption-simulation/outputs/figures/fig1_network.png)



![图4 基准与低收入补贴干预升级指数对比（仿真数据，模型内结果）](simulations/household-consumption-simulation/outputs/figures/fig4_policy_comparison.png)



![图7 10 个随机种子下政策干预差异分布（仿真数据）](simulations/household-consumption-simulation/outputs/figures/fig7_multi_seed_distribution.png)



> 以上全部为**合成家庭 Agent 与仿真数据**，仅代表模型内结果，不是真实政策实施产生的因果效应，不能替代 CFPS/CHFS/省级面板实证。补贴口径示例：第 30 轮全样本 100 户户均补贴 123.3114 元/期（补贴总额 12331.1431 元/期 ÷ 100），30 户受补贴低收入组户均补贴 411.0381 元/期（÷ 30），非目标组补贴为 0；详见实验报告。

>

> 详细文档：[项目 README](simulations/household-consumption-simulation/README.md) · [DESIGN.md](simulations/household-consumption-simulation/DESIGN.md) · [实验报告](simulations/household-consumption-simulation/docs/experiment-report.md) · [公开反思题技术性回答](simulations/household-consumption-simulation/docs/reflection.md)



## 12. 各 Skill 使用方法



所有 Skill 位于 `.opencode/skills/<name>/`。在 OpenCode 项目中，可以通过会话明确请求加载对应 Skill，或按各 Skill 的 `README.md` 运行其脚本/最小案例。使用前请先阅读对应 `SKILL.md` 中的人工闸口和限制。



### 12.1 `social-science-toolkit`（统一入口）



- **用途**：判断当前研究阶段、缺什么材料、下一步用哪个工具、上下游能否交接；只读导航，不自动加载其他 Skill、不运行 Shell、不启动子 Agent。

- **适用请求**：“请使用社科研究AI工具箱，检查我当前的研究进度，并告诉我下一步应该做什么。”或“请检查现有文献综述材料是否满足研究缺口分析的前置条件。”

- **不适用**：单一明确的检索/综述/缺口任务直接使用对应 Skill；普通知识问答或安装排障不进入科研工作流。

- **示例**：`.opencode/skills/social-science-toolkit/examples/minimal-case/README.md`。



### 12.2 `my-paper-search`（多源文献检索）



- **用途**：arXiv、Google Scholar（SerpAPI）、Web of Science、OpenAlex、Crossref、AMiner、CNKI 七源检索；保存原始记录与来源状态；去重与稳定 paper_id；按研究者确认的标准做规则预筛；导出 CSV/Markdown/RIS/BibTeX。

- **最小离线运行**：第 11 节演示一。完整使用见 `.opencode/skills/my-paper-search/README.md` 与 `SKILL.md`。

- **真实检索**：部分来源（arXiv、OpenAlex 匿名、Crossref 匿名）无需 Key 但需要网络；SerpAPI、WoS、AMiner 需要各自 Key（费用/配额见第 17 节）；CNKI 需要可见浏览器与人工登录授权。没有 Key 时对应来源会跳过/报缺失，不能当作成功检索。

- **人工边界**：规则预筛只给建议，`拟纳入` 不是最终纳入；不绕过付费墙/验证码，不伪造未返回结果。



### 12.3 `review-gen`（综述生成与 Word 格式）



- **用途**：基于已有文献库/笔记生成可追溯综述；支持纯 Skill 模式或 7 Agent 协作模式；四道人工闸口 `inclusion → outline → citations → final` 不可绕过。

- **脚本**：`scripts/workflow.py`（流程闸口、编译防覆盖、哈希绑定）、`scripts/format_docx.py`（按格式配置生成 Word）。测试与示例见 `.opencode/skills/review-gen/`。

- **最小案例**：`.opencode/skills/review-gen/examples/minimal-case/README.md`（合成材料，全部闸口未批准）。

- **人工边界**：不能把合成示例当作真实文献证据；引用必须来自登记池白名单，未知/畸形引用被拒绝；Word/PDF 人工逐页检查不能省略。



### 12.4 `gap-analysis`（研究缺口分析）



- **用途**：基于获批综述终稿与证据材料进行池内抽取、池外三档核验、四维侦察、MVR 与贡献高度评估；候选缺口由真实用户逐条裁决。支持纯提示词/脚本流程或 5 Agent 协作模式。

- **脚本**：`scripts/workflow.py`（阶段、缺失证据与裁决账本）、`scripts/verify_agents.py`（Agent 配置/权限检查，支持 `--static-only --no-write`）。

- **最小案例**：`.opencode/skills/gap-analysis/examples/minimal-case/README.md`（合成材料，3 个待裁决候选）。

- **人工边界**：缺少 W3 资产时不得继续正式识别；不能把候选 CSV/示例当正式纳入池；未批准缺口不得交给 `proposal-gen`。



### 12.5 `skill-creator`（Skill 创建、验证与打包）



- **用途**：创建/改进 Skill；`scripts/quick_validate.py` 检查 `SKILL.md` frontmatter/格式；`package_skill.py` 打包；另有 Claude CLI 评测/描述优化脚本（未在 OpenCode/此次验收中验证）。

- **格式验证命令**：



  ```powershell

  .\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\skill-creator\scripts\quick_validate.py .opencode\skills\my-paper-search

  ```



- **最小案例**：`.opencode/skills/skill-creator/examples/minimal-case/README.md`。

- **许可证**：目录内保留 `LICENSE.txt`（Apache-2.0 文本）；使用/再分发遵循该文件，详见 `THIRD_PARTY_NOTICES.md`。



### 12.6 未收录的两个维护类 Skill



- `skill-quality-reviewer` 与 `skill-improver` 因目录内没有许可证、未注明来源与再分发权限，本次不公开源码；仓库中**不存在**它们的 `SKILL.md` 或脚本。功能影响与自行安装方法见 [docs/unpublished-skills.md](docs/unpublished-skills.md)。



## 13. 21 个 Agent 的分组与使用入口



Agent 位于 `.opencode/agents/<system>/`，由 OpenCode 从项目目录发现。它们采用 OpenCode V2 `permissions` 有序规则数组，首条默认拒绝 `*/*`，再按职责显式授权；研究类 Agent 没有 Shell 权限，脚本由操作者手动运行。



### 13.1 `review-gen`：7 个 Agent



| Agent | 角色 |

|---|---|

| `orchestrator` | 主 Agent：综述工作流编排、交接与停闸；不写正文、不改稿、不写日志 |

| `researcher` | 检索与证据/笔记整理（可配置 Zotero 只读工具） |

| `outline-drafter` | 起草主题分类与概念大纲 |

| `writer` | 分节写作（使用完整题名引用锚点） |

| `editor` | 表达与组织修订，不改事实 |

| `reviewer` | 质量审查与引用三查（可配置 Zotero 只读工具） |

| `audit-scribe` | 唯一写权限用于流程留痕与目录管理 |



**使用入口**：在 OpenCode 中切换到 `review-gen/orchestrator` 主 Agent，或使用纯 `review-gen` Skill 模式。



### 13.2 `gap-analysis`：5 个 Agent



| Agent | 角色 |

|---|---|

| `orchestrator` | 主 Agent：编排 gap 识别链、控制闸口与角色交接 |

| `gap-extractor` | 池内语料抽取与候选缺口生成（可配置 Zotero 只读工具） |

| `gap-verifier` | 核验锚点、池外反证/最近邻与三档判定（可配置 Zotero 只读工具、可选联网检索） |

| `gap-scout` | 贡献高度三档评估与 MVR 收窄建议 |

| `audit-scribe` | 唯一写权限：流程留痕与目录管理 |



**使用入口**：在 OpenCode 中切换到 `gap-analysis/orchestrator` 主 Agent；其获批定稿可人工衔接下游 `proposal-gen`。



### 13.3 `proposal-gen`：9 个 Agent（Agent 系统，不是 Skill）



| Agent | 角色 |

|---|---|

| `orchestrator` | 主 Agent：编排问题凝练、假设生成、排序与概述流程 |

| `prober` | 研究问题凝练（主 gap → 开放问句） |

| `generator` | 假设候选生成（三件套 + 反方批评，检索接地须标注） |

| `ranker` | 近重复检测、Elo 锦标赛对辩计分与排位 |

| `reflection` | 假设独立评审（novelty/correctness/quality 等） |

| `evolution` | 对排位前列假设生成改进版（只生成新版本，不改旧版本） |

| `meta-review` | 元评审与轮间反馈，综合评审模式 |

| `overview` | 研究概述综合：最终假设 → 研究路线图候选 |

| `audit-scribe` | 流程留痕与目录管理 |



**使用入口**：由操作者主动选择 `proposal-gen/orchestrator` 主 Agent；`social-science-toolkit` 不会自动启动它。其上游前提是 `gap-analysis` 经真实用户逐条批准的定稿；`proposal-gen` 自身还有闸口 0、1、2 与概述审定。



> 本次独立验收**只做了 21 个 Agent 的 YAML/permissions/协作引用静态检查**（`verify_agents.py --static-only --no-write`）和 OpenCode 只读发现；未启动真实模型会话，未验证真实多 Agent 运行时编排与权限拦截。



## 14. 自研插件安装方法



两个插件都位于 `plugins/` 下，均为本地 DSH 插件，不需要 npm 第三方包，也不读取 ResearchRabbit/DSH 账号凭据。



### 14.1 离线运行（无需 DSH）



```powershell

# ResearchRabbit 助手离线演示与测试

node plugins\dsh-researchrabbit-assistant\demo\run.mjs

node --test plugins\dsh-researchrabbit-assistant\tests\core.test.mjs plugins\dsh-researchrabbit-assistant\tests\portable.test.mjs



# 输入框字符计数器模拟测试

node --test plugins\composer-counter\test.mjs

```



### 14.2 安装到 DSH 工作台



在已安装 DeepSeek Harness 的终端中，进入对应插件目录后执行（或通过 DSH 插件管理器的“本地目录”入口添加）：



```powershell

# ResearchRabbit 文献发现助手（插件目录：plugins\dsh-researchrabbit-assistant）

dsh plugin --profile web add "$PWD"

dsh --profile web --dump-config | Select-String "researchrabbit"

dsh web

```



- **兼容声明**：`dsh-researchrabbit-assistant` 声明 `engines.dsh >= 0.2.2-rc.3`；`composer-counter` 声明 `engines.dsh ^0.3.0-rc.4`（以实际安装的 DSH 版本为准）。

- **ResearchRabbit 助手配置**：默认读取插件内 `demo/` 题录；可使用插件配置 `dataRoot` 或环境变量 `RESEARCHRABBIT_DATA_ROOT` 指向自己的同结构资料目录（包含 `papers_unique.csv`、`registry.json`、可选 `seeds.bib`）；切换资料库时应同时设置新的 `RESEARCHRABBIT_STATE_DIR`，避免混用旧状态。旧课程目录结构仅作兼容选项，非运行必需。

- **composer-counter**：在 DSH 插件管理器中添加本地目录 `plugins/composer-counter/`；它在消息输入框下方显示当前草稿字符数，不修改草稿、不发送草稿、不发起网络请求。

- **本次验证范围**：仅离线 demo、Node 测试与 JS 语法检查；未运行 DSH 工作台浏览器 E2E、真实 ResearchRabbit 导出文件或真实模型调用。

- **安全边界**：ResearchRabbit 助手不是 ResearchRabbit 官方插件，不调用未公开 API，不读取 Cookie/账号/密码；只读题录与独立状态；AI 分析由 DSH 已配置的对话模型发起，未连接模型时基础功能仍可用。



## 15. 最小输入输出案例



| 工具 | 输入 | 预期输出 | 位置/运行方式 |

|---|---|---|---|

| my-paper-search | 7 条合成记录、合成主题、筛选标准 JSON | 去重 6 项；拟纳入 1、拟排除 1、待定 4；CSV/Markdown/RIS/BibTeX | `scripts/offline_demo.py`（见第 11 节）；说明见 `examples/offline-demo/README.md` |

| dsh-researchrabbit-assistant | `demo/papers_unique.csv`、`registry.json`、`seeds.bib` | 种子 2 篇回读；6 条中内部重复 1、已有 2、疑似 1、新候选 2 | `demo/run.mjs`（见第 11 节） |

| review-gen | 合成主题、5 篇文献笔记、文献池 | 主题分类、大纲、综述片段、四闸口清单（全未批准） | `examples/minimal-case/README.md`（静态） |

| gap-analysis | 合成 `10-pool.md`、`30-notes/`、`90-final.md` | 3 个候选缺口（待裁决）、证据表、裁决模板 | `examples/minimal-case/README.md`（静态） |

| skill-creator | 合成用户需求、合成摘要 | `skill-example.md`、静态关键词结果 | `examples/minimal-case/README.md`（静态） |

| social-science-toolkit | 合成进度/交接/维护场景 | 路由、进度诊断、交接判断模板 | `examples/minimal-case/README.md`（静态） |

| composer-counter | 模拟草稿文本（空串、中文、组合字符、表情、换行） | 字素计数断言通过 | `plugins/composer-counter/test.mjs` |

| 家庭消费结构升级多智能体仿真系统 | `configs/baseline.json`（100 家庭、30 轮、seed=42） | 基准/干预 `run.json`、3100 行家庭轨迹、31 行逐轮指标、A/B 对照、敏感性、复现、10 seed、7 张图 | `simulations/household-consumption-simulation/examples/minimal_run.py` 或 `run_experiments.py`（见第 11 节演示三） |



全部示例导航与合成数据声明见 [examples/README.md](examples/README.md) 与 [docs/skill-examples.md](docs/skill-examples.md)。



## 16. 测试命令及实际验证结果



以下命令均在项目根目录（或命令中明确 `Push-Location` 的目录）执行。测试使用合成数据、mock 或本地临时目录，**不调用真实 API Key、不联网检索真实文献、不调用真实模型/Zotero/StatsPAI、不写入正式科研成果**。



```powershell

$python = (Resolve-Path .\.venv\Scripts\python.exe).Path



# 1) my-paper-search：4 个测试文件（含 5 项本地浏览器 mock 测试）

foreach ($name in 'test_my_cnki_search.py','test_research_workflow.py','test_screening_181.py','test_search_pipeline.py') {

  & $python -X utf8 -B -m unittest discover -s .opencode\skills\my-paper-search\scripts -p $name -v

}



# 2) review-gen：工作流与 Word 格式

Push-Location .opencode\skills\review-gen\scripts

& $python -X utf8 -B -m unittest -v test_workflow

& $python -X utf8 -B -m unittest -v test_format_docx

Pop-Location



# 3) gap-analysis：工作流

Push-Location .opencode\skills\gap-analysis\scripts

& $python -X utf8 -B -m unittest -v test_workflow

Pop-Location



# 4) Agent 静态配置/权限检查（不写报告）

& $python -X utf8 -B .opencode\skills\gap-analysis\scripts\verify_agents.py --static-only --no-write



# 5) Skill 格式验证（发布版 5 个 Skill）

foreach ($skill in 'social-science-toolkit','my-paper-search','review-gen','gap-analysis','skill-creator') {

  & $python -X utf8 -B .opencode\skills\skill-creator\scripts\quick_validate.py ".opencode\skills\$skill"

}



# 6) Node.js 插件测试

node --test plugins\dsh-researchrabbit-assistant\tests\core.test.mjs plugins\dsh-researchrabbit-assistant\tests\portable.test.mjs

node --test plugins\composer-counter\test.mjs



# 7) JavaScript 语法检查

Get-ChildItem plugins -Recurse -File | Where-Object { $_.Extension -in '.js','.mjs' } | ForEach-Object { node --check $_.FullName }

```



### 实际验证结果



第 2.4 步独立环境验收（2026-12-31，Windows 11，原项目之外的中文+空格临时路径，全新独立 `.venv`，Python 3.13.17，Node.js 26.13.0，OpenCode 2.5.1，系统 Microsoft Edge）的实际结果如下。**以下为实际运行结果，不沿用历史记录，也不把 82 写死为成功条件。**



| 测试组 | 原有基准数量 | 实际数量 | 通过 | 失败 | 错误 | 跳过 | 退出码 |

|---|---:|---:|---:|---:|---:|---:|---|

| my-paper-search（4 个测试文件，含本地 CNKI mock） | 44 | 44 | 44 | 0 | 0 | 0 | 0 |

| review-gen（test_workflow 10 + test_format_docx 2） | 12 | 12 | 12 | 0 | 0 | 0 | 0 |

| gap-analysis（test_workflow） | 5 | 5 | 5 | 0 | 0 | 0 | 0 |

| dsh-researchrabbit-assistant（core 18 + portable 2） | 20 | 20 | 20 | 0 | 0 | 0 | 0 |

| composer-counter（test.mjs） | 1 | 1 | 1 | 0 | 0 | 0 | 0 |

| **合计** | **82** | **82** | **82** | **0** | **0** | **0** | — |



其他实际检查结果：



- **离线演示（两个均通过）**：`offline_demo.py` 退出码 0，原始 7 条 → 去重 6 条，`拟纳入 1 / 拟排除 1 / 待定 4`，四种格式通过；`demo/run.mjs` 退出码 0，2 篇种子回读、6 条中内部重复 1 / 已有 2 / 疑似 1 / 新增候选 2。两个演示各连续运行两次，输出完全一致，测试副本中无新增、删除或修改的文件（排除 `.venv`）。带 `--output-dir` 的输出核验：`papers_unique.csv` 6 行、`screening_rules.csv` 6 行且无重复列、`human_decision` 全空、唯一 `paper_id` 6 个、`literature.csv` 6 行、`included.csv` 1 行、8 个导出文件均非空。

- **依赖安装**：`pip install -r requirements.txt` 退出码 0（通过环境配置的清华 PyPI 镜像下载公开依赖，未关闭 SSL 校验）；实际安装直接依赖 PyYAML 6.0.4、python-docx 1.2.0、python-dotenv 1.2.4、playwright 1.65.2、pypdf 7.2.0（及传递依赖 greenlet 3.5.6、lxml 6.2.1、typing_extensions 4.16.0；pip 26.2.2）。`python -m pip check` 退出码 0，输出 `No broken requirements found.`。

- **独立环境**：`sys.executable`、`sys.prefix` 均指向独立副本的 `.venv`；未使用 `--system-site-packages`；测试进程的 `PYTHONPATH`、`VIRTUAL_ENV` 已移除，PATH 已移除原项目路径；未引用原项目成果目录、`.env` 或原项目改进副本文件。

- **Skill 结构**：`quick_validate.py` 对发布版 5 个 Skill 全部输出 `Skill is valid!`（退出码 0）；发布目录（排除 `.venv`）的本地 Markdown 相对链接检查 0 条失效；5 个 `SKILL.md` 的 `name` 均与目录名一致；`SKILL.md` 中 `scripts/`、`references/`、`assets/`、`examples/` 引用检查无缺失。

- **Agent 配置**：`verify_agents.py --static-only --no-write` 退出码 0，710 项检查中通过 708、失败 0、错误 0、跳过 2（静态模式未调用 CLI 的 2 项）；补充脚本检查全部 21 个 Agent：review-gen 7、gap-analysis 5、proposal-gen 9，21/21 首条权限为 `*/* deny`，0 个 legacy `permission`，0 个 Agent 获 Shell allow，18 条 `subagent` 调度引用均指向存在的同系统 Agent。

- **OpenCode 只读发现**：`opencode --version` 为 `opencode v2.5.1`；在独立副本目录执行 `opencode debug agents --standalone` 发现全部 21 个项目的 Agent；`/api/skill`（传入当前项目目录）返回 5 个项目 Skill 且路径均位于当前副本 `.opencode/skills/`。另有 3 个内置 Skill 与 27 个来自当前用户环境/全局配置的 Skill，二者与项目 Skill ID 无重叠，未掩盖项目 Skill 缺失。（OpenCode 的位置加载为异步：本次最终验收中第 1 次 API 查询返回空 `data`，约 1 秒后第 2 次查询返回 35 个 Skill（含 5 个项目 Skill、3 个内置、27 个全局）；首次为空时请稍后重查或在 OpenCode 中打开项目后再确认。）

- **JavaScript 语法**：`node --check` 检查插件内 17 个 `.js/.mjs` 文件，17/17 通过。

- **隐私/敏感信息**：发布目录敏感扫描未发现密钥、真实邮箱、个人用户名路径或原项目绝对路径；未包含 `.env`、`.venv`、`node_modules`、`__pycache__`、备份/历史证据/内部核对文件。`.gitignore` 使用通配规则忽略内部改进核对文件（属防护规则，非发布文件）。

- **限制**：本验收机未安装 Git，因此未执行 `git init` 与 Git 索引清单（使用人工发布清单复制）；未联网检索真实文献、未调用真实模型/付费 API/Zotero/StatsPAI，未运行 DSH 工作台 E2E。详见 [docs/verification.md](docs/verification.md)。



完整命令、退出码、环境信息与脱敏日志见 [docs/verification.md](docs/verification.md)。



### 第 2.5-B 步回归与独立仿真项目验证（2026-12-31）



- **原有工具箱回归**：将含独立仿真模块的仓库副本复制到原项目之外的中文+空格临时目录，创建全新 `.venv` 并按根 `requirements.txt` 安装后，重新运行原有 82 项自动化测试：**82 passed**（Python 61 项 + Node.js 21 项；0 failed / 0 errors），两个离线演示与 `examples/run-offline-demos.ps1` 退出码均为 0；原有 5 个 Skill、21 个 Agent、2 个插件源码与上一已验收 Commit 相比未修改。

- **独立仿真项目**：`simulations/household-consumption-simulation/` 使用自身 `requirements.txt` 在独立 `.venv` 中安装；运行最小示例、基准、A/B、同伴强度敏感性、固定 seed 复现、10 seed 配对并重新生成 7 张图；**29 passed**（`test_model.py` 16、`test_experiments.py` 8、`test_visualization.py` 4、`test_app.py` 1）；Streamlit 无头启动健康检查 `/_stcore/health` 返回 `ok`、首页 HTTP 200；重新生成的输出与公开 `outputs/` 参考结果除时间/路径等非模型信息外一致。

- **补贴口径回归**：`test_model.py` 新增测试核对全样本 100 户户均补贴 123.3114 元/期、低收入组 30 户受补贴户均 411.0381 元/期、补贴总额 12331.1431 元/期、非目标组补贴为 0，且 A/B 市场收入逐轮相同、收入差等于相应补贴口径。

- **说明**：以上结果来自第 2.5-B 步独立环境实际运行；仿真运行时无 LLM/API 调用（`llm_calls=0`、`cost_usd=0`），与开发期 AI 编程助手辅助不同。



## 17. 外部服务、API Key 和费用说明



| 服务/来源 | 是否需要 Key | 可能费用/条件 | 本仓库是否包含凭据 |

|---|---|---|---|

| 两个离线演示（my-paper-search、ResearchRabbit 插件） | 不需要 | 免费、离线 | 不需要，且不联网 |

| 独立仿真项目（Mesa + networkx + Streamlit） | 不需要 | 免费、离线（仅首次 pip 安装公开依赖需要网络/公开镜像） | 无；运行时 `llm_calls=0`、`api_calls=0`、`cost_usd=0`，不调用真实 LLM/API/Zotero/StatsPAI |

| arXiv | 不需要 | 免费公开接口，需网络 | 无 |

| OpenAlex | 匿名可用；可选 `OPENALEX_API_KEY` | 匿名配额较低；Key 可提高额度；免费注册 | 无 |

| Crossref | 不需要；可选 `CROSSREF_MAILTO`（礼貌池邮箱） | 免费公开接口，需网络 | 无 |

| Google Scholar via SerpAPI | 需要 `Serp_API_KEY` 或 `SERPAPI_API_KEY` | 按 SerpAPI 套餐收费/配额，**可能产生费用** | 无 |

| Web of Science | 需要 `WOS_API_KEY` | 依订阅/API 计划，可能有试用配额 | 无 |

| AMiner | 需要 `AMINER_API_KEY` | 使用免费搜索端点；付费 Pro 端点不在脚本内 | 无 |

| 知网 CNKI | 不需要 API Key | 需网络、可见浏览器；登录/验证码/机构权限由用户处理；不保证始终可用 | 无 |

| ResearchRabbit 平台 | 本插件不调用未公开 API | 网页探索由用户本人登录 ResearchRabbit 完成；本插件仅交换标准文献文件 | 无 |

| OpenCode 模型服务 | 由用户配置模型 Provider | 可能免费/付费，取决于所选模型与额度；**本次未调用真实模型或付费 API** | 无 |

| Zotero MCP / StatsPAI MCP | 由用户本地配置 | 可选外部服务；未在本次验收连接 | 无 |

| Claude CLI（skill-creator 高级分支） | Claude 登录/模型服务 | 可选；本项目未验证 | 无 |



- 仓库只提供根目录 `.env.example` 与各 Skill 内必要模板，**不包含任何真实 API Key、Cookie、账号或登录配置**；`.gitignore` 已忽略 `.env`、`.env.*`（但保留 `.env.example`）、虚拟环境、浏览器个人配置等。

- 请勿把真实密钥发给聊天、日志或提交到 Git；没有 Key 时联网来源应显示未配置/跳过，而不是伪造结果。



## 18. 科研诚信、人工审批及数据安全边界



- **合成数据不是真实证据**：示例中的 `SYN-R*`、`(fictional)` 刊名、演示题录、模拟结论仅用于演示与测试，不得写入正式论文、综述池、审批记录或政策建议。

- **人工审批不可绕过**：`review-gen` 四道闸口、`gap-analysis` 逐条缺口裁决、`proposal-gen` 的闸口 0/1/2 与概述审定必须由真实用户完成；普通“继续”不等于批准；脚本与 Agent 不得补写理由、伪造原话或跳过哈希/状态检查。

- **引用与证据**：不伪造文献、作者、DOI、页码、检索结果或统计结果；未知引用被拒绝；无证据须标“无法核实/缺失”。

- **权限边界**：Agent 默认拒绝，按职责最小授权；研究类 Agent 无 Shell；Agent 权限通过静态检查不等于运行时已完整验证。实际拦截由 OpenCode 与当前配置执行。

- **数据安全**：不提交 `.env`、真实凭据、个人浏览器配置、真实论文全文/受限制数据库内容、个人学号或隐私材料；CNKI 浏览器资料目录不应进入版本库；Zotero 仅按只读权限配置使用；ResearchRabbit 插件不保存登录凭据、不读取或输出真实 API Key。

- **文件操作安全**：`review-gen` 编译拒绝覆盖已存在输出；`my-paper-search` 离线演示 `--output-dir` 要求目录不存在；不自动修改正式科研目录（`review/`、`gap-analysis/`、`proposal/`、`backups/`）。

- **独立仿真项目的数据性质**：`simulations/household-consumption-simulation/` 中的 100 个家庭 Agent、小世界网络与全部实验输出均为**合成/仿真数据**；低收入补贴 A/B、敏感性、固定 seed 复现与 10 seed 配对均为**模型内**结果，不是真实政策因果效应，不能替代 CFPS/CHFS/省级面板实证或真实统计口径。

- **仿真运行时无 LLM 与开发期 AI 辅助的区分**：仿真程序运行时不调用任何 LLM、API、Zotero 或 StatsPAI（`run.json` 中 `llm_used=false`、`llm_calls=0`、`api_calls=0`、`tokens=0`、`cost_usd=0.0`）；项目开发、代码调试、测试、图表与文档整理过程中使用了 AI 编程助手辅助，详见仿真项目实验报告第 17 节。二者不得混淆。

- **Streamlit 仅本地运行**：仓库只提供 `app.py` 源码与本地启动命令，**未部署在线 Streamlit 应用**；GitHub 上的 `app.py` 源码链接不是可直接在线使用的交互网页。

- **发布边界**：本仓库不包含原项目 `review/`、`gap-analysis/`、`proposal/` 正式成果，也不包含 `migration-evidence/`、`backups/`、内部改进核对文件与真实 `.env`；仿真项目公开版不包含未由本人确认的个人反思内容，完整反思材料保留在课程正式项目中。



## 19. 已知限制



1. **仅 Windows 验证**：本次独立验收在 Windows 11 + PowerShell；Linux/macOS 未完整实测。

2. **两个维护类 Skill 未发布**：`skill-quality-reviewer`、`skill-improver` 因许可/来源未确认未收录源码，质量评审/按计划改进功能默认不提供（见 `docs/unpublished-skills.md`）。

3. **真实外部服务未验证**：本次未联网检索真实文献、未调用真实 CNKI、未连接 Zotero MCP/StatsPAI MCP；真实 API 的可用性、字段与配额需用户自负验证。

4. **真实模型/多 Agent 未验证**：未启动真实模型会话或付费 API；21 个 Agent 仅做静态 YAML/权限/协作引用检查与 OpenCode 只读发现；完整多 Agent 协作、运行时权限拦截未实测。

5. **Claude CLI 专用能力未验证**：`skill-creator` 的 `run_eval.py`、`improve_description.py`、`run_loop.py` 依赖 Claude CLI；浏览器评测查看器依赖 CDN；完整打包未在本次运行。

6. **DSH 工作台插件 E2E 未验证**：两个插件仅验证离线 demo/测试与语法；真实 DSH 界面加载、浏览器交互、真实 ResearchRabbit 导出文件联动未在本次执行。

7. **无自动流水线**：阶段之间需要人工转换与审批；没有统一自动调度器。

8. **Git 发布记录**：第 2.4 步验收机未安装 Git，当时使用人工文件清单生成独立测试副本；第 2.5-B 步已通过 Git 提交并推送到 GitHub，原工具箱源码未改动，仿真项目新增于 `simulations/household-consumption-simulation/`。

9. **Skill/Agent 名称兼容性**：发布版为 5 个 Skill（原项目为 6 个执行/维护类 + 新增统一入口共 7 个目录）；原文档中的历史“六个 Skill”验证记录仅代表原项目阶段，本发布版以独立验收结果为准。

10. **独立仿真项目为规则型合成模型**：不包含真实家庭调查数据、真实 LLM 或真实政策因果识别；参数为教学设定，未用真实数据校准；仅在 Windows 11 + Python 3.13.17 完整验证。

11. **路线 C 未实现**：仿真项目选择教师要求的路线 A（Mesa + networkx）与路线 B（Streamlit）；路线 C（LangGraph 心智图 + 真实 LLM）需真实模型/API Key 与成本管理，本项目不调用真实模型或收费 API。

12. **Streamlit 未在线部署**：仅本地启动与无头健康检查/AppTest 验收；未部署 Streamlit Cloud 等外部平台，不提供在线交互 URL。



## 20. 第三方来源及致谢



- 完整来源、许可证状态与致谢：见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

- `skill-creator` 保留 Apache-2.0 `LICENSE.txt`；本仓库未给整个项目指定统一开源许可证，未确认许可的源码（`skill-quality-reviewer`、`skill-improver`）未公开。

- 感谢课程提供的社科研究 AI 工具框架与教学材料（OpenCode、skill-creator、review-gen、gap-analysis、proposal-gen、DeepSeek Harness 插件实验背景），以及 arXiv、OpenAlex、Crossref 等开放学术基础设施。课程基线的具体作者与版本以原课程材料为准。



## 21. 验收与复现文档



- [docs/verification.md](docs/verification.md)：本次独立环境安装、离线演示、全部测试命令/退出码/实际数量与未验证项摘要。

- [docs/skill-environment.md](docs/skill-environment.md)：依赖分层、API Key、浏览器与插件环境。

- [docs/skill-examples.md](docs/skill-examples.md)：全部最小案例与合成数据声明。

- [docs/unpublished-skills.md](docs/unpublished-skills.md)：未收录源码的 Skill 说明与安装方法。

- [examples/README.md](examples/README.md)：两个无密钥离线演示与示例导航。

- [simulations/household-consumption-simulation/README.md](simulations/household-consumption-simulation/README.md)：Lesson8 独立仿真项目的安装、运行、参数、输出、复现与限制。

- [simulations/household-consumption-simulation/DESIGN.md](simulations/household-consumption-simulation/DESIGN.md)：仿真系统设计文档（研究问题、Agent、网络、规则、A/B、指标、复现与教师八要素核对）。

- [simulations/household-consumption-simulation/docs/experiment-report.md](simulations/household-consumption-simulation/docs/experiment-report.md)：仿真实验报告（真实运行数据、补贴口径、图表与局限）。

- [simulations/household-consumption-simulation/outputs/](simulations/household-consumption-simulation/outputs/)：公开参考实验结果与 7 张 300dpi 图表。
