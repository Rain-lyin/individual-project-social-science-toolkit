# 第三方来源、许可证与致谢说明

本文件说明本仓库各组件的来源分类、许可证状态和第三方依赖。**本仓库没有为整个项目指定统一的开源许可证**；是否以及采用何种整体许可证，应由作者在确认各组成部分权利状态后自行决定。已有许可证文件按原样保留。

## 1. 组件来源分类

| 组件 | 位置 | 分类 | 来源/说明 | 许可证状态 |
|---|---|---|---|---|
| 统一导航入口 `social-science-toolkit` | `.opencode/skills/social-science-toolkit/` | 自研 | 本项目新增的统一入口 Skill | 未单独声明许可证；由作者自行决定 |
| 多源文献检索 `my-paper-search` | `.opencode/skills/my-paper-search/` | 二次开发/改进 | 在课程 W2 文献检索工具基础上改进，包含七源检索、原始响应留存、稳定 paper_id 去重、规则预筛、四种格式导出与离线演示 | 原课程基线未附许可证文件；改进部分为本项目成果 |
| 综述系统 `review-gen` | `.opencode/skills/review-gen/` | 二次开发/改进 | 在课程 W3 综述流水线基础上改进，包含工作流脚本、编译防覆盖、Word 格式与人工闸口 | 原课程基线未附许可证文件；改进部分为本项目成果 |
| 缺口分析 `gap-analysis` | `.opencode/skills/gap-analysis/` | 二次开发/改进 | 在课程 W4 多智能体缺口分析基础上改进，包含工作流脚本与 Agent 权限/协议验证 | 原课程基线未附许可证文件；改进部分为本项目成果 |
| 开题 Agent 系统 `proposal-gen` | `.opencode/agents/proposal-gen/` | 二次开发/改进（Agent 系统，不是 Skill） | 课程 W5 问题凝练与假设生成多智能体系统的改进/发布副本，共 9 个 Agent | 原课程基线未附许可证文件；改进部分为本项目成果 |
| `review-gen` / `gap-analysis` 配套 Agent | `.opencode/agents/review-gen/`、`.opencode/agents/gap-analysis/` | 随对应系统改进 | 分别为 7 个与 5 个 Agent，采用 OpenCode V2 `permissions` 默认拒绝配置 | 同上 |
| ResearchRabbit 文献发现助手 | `plugins/dsh-researchrabbit-assistant/` | 自研改进插件 | README 自述为基于课程版本 1.0.0 的可迁移改进副本；不是 ResearchRabbit 官方插件，不调用未公开 API，不读取账号/凭据 | 由作者自行决定；第三方名称与接口权利归各自权利人 |
| 输入框字符计数器 | `plugins/composer-counter/` | 自研插件 | 最小 DSH 本地插件，仅注册界面槽位显示字符数 | 由作者自行决定 |
| `skill-creator` | `.opencode/skills/skill-creator/` | 第三方/课程工具（保留并小范围修改） | 目录内带 `LICENSE.txt`（Apache License 2.0 文本）；上游作者、版本与版权人未在目录内明确标注；发布副本包含 UTF-8 读取兼容性相关小修改 | 目录内保留 `LICENSE.txt`；使用与再分发时遵循该文件 |
| `skill-quality-reviewer` | **未收录源码** | 第三方/课程工具 | 无 LICENSE 文件，来源与再分发许可未确认 | 未确认；见 `docs/unpublished-skills.md` |
| `skill-improver` | **未收录源码** | 第三方/课程工具 | 无 LICENSE 文件，来源与再分发许可未确认 | 未确认；见 `docs/unpublished-skills.md` |
| 居民收入与家庭消费结构升级多智能体仿真系统 | `simulations/household-consumption-simulation/` | 自研（课程 Lesson8 独立仿真项目） | 使用 Mesa 3 + networkx 的规则型家庭 Agent 与 Streamlit 配置台；纯规则模型，运行时不调用 LLM/API；公开版反思文档未收录未确认的个人内容 | 由作者自行决定；第三方依赖（Mesa、networkx、numpy、pandas、matplotlib、Streamlit、pytest）遵循各自许可证 |

## 2. 课程基线与原创贡献说明

- 课程作业规则允许在课堂介绍的工具基础上开发改进版，并将其作为“自研”工具提交，但要求写清改进点与改进效果。本仓库按此规则公开改进版本，并在 `README.md` 中区分“自主开发”“二次开发/改进”“第三方/课程工具”。
- `my-paper-search`、`review-gen`、`gap-analysis`、`proposal-gen` 的原始课程材料版权归课程/原作者所有；其目录内没有附带许可证文本，本仓库不将这些基线声称为从零原创，也不擅自为基线指定许可证。
- 如原作者或课程方对基线材料的再分发有进一步要求，请按其要求处理；本仓库保留原目录中的来源说明和作者标注（如有）。

## 3. 外部工具、服务与 Python/Node 依赖

以下内容**不随本仓库打包**，由使用者自行安装或配置，其许可证与服务条款由各自权利人决定。本仓库不宣称与它们存在隶属、授权或官方合作关系：

- 运行宿主与开发工具：OpenCode、DeepSeek Harness (DSH)、Node.js、Python、Git、Cursor。
- 文献与数据服务：arXiv、Google Scholar（通过 SerpAPI）、Web of Science、OpenAlex、Crossref、AMiner、CNKI（知网）、ResearchRabbit。
- 可选科研服务/协议：Zotero 及 Zotero MCP、StatsPAI 及 StatsPAI MCP；`gap-analysis` 的可选联网检索取决于 OpenCode 所配置的搜索 Provider。
- Python 包（详见 `requirements.txt`）：PyYAML、python-docx、python-dotenv、playwright、pypdf，以及它们的传递依赖；通过 PyPI 安装时遵循各包自身许可证。
- 独立仿真项目的 Python 包（详见 `simulations/household-consumption-simulation/requirements.txt`，独立安装）：Mesa 3.5.5、networkx 3.7、numpy 2.6.0、pandas 3.1.2、matplotlib 3.11.2、Streamlit 1.69.0、pytest 9.2.0，以及它们的传递依赖；通过 PyPI 安装时遵循各包自身许可证。Mesa 参考：ter Hoeven et al. (2025), Journal of Open Source Software, DOI: 10.21105/joss.07668。
- 浏览器：Microsoft Edge / Google Chrome（系统浏览器）或 Playwright Chromium（另行安装）。

## 4. 数据与合成材料声明

- `.opencode/skills/my-paper-search/examples/offline-demo/`、`plugins/dsh-researchrabbit-assistant/demo/` 与 `tests/fixtures/LOCAL_TEST_ONLY_*` 使用**合成或演示题录元数据**，不代表真实检索推荐、真实研究结论或论文全文；不包含个人文献库、真实账号或受限制数据库内容。
- `review-gen`、`gap-analysis`、`social-science-toolkit` 的最小案例使用合成材料（`SYN-R01`–`SYN-R05`、虚构刊名、`example.invalid` 链接等），不得用于正式论文、报告、审批或科研证据。
- `my-paper-search/examples/minimal-case/` 保留了一次公开 API 检索流程的示例输出（arXiv/OpenAlex/Crossref 等公开题录元数据），仅用于演示字段与结构，不是论文全文，也不构成纳入综述的证据。
- `simulations/household-consumption-simulation/` 的全部 100 个家庭 Agent、网络、轨迹、指标、A/B 实验、敏感性与 10 seed 配对结果均为**合成/仿真数据**，图表均标注“仿真数据”；不代表真实家庭、CFPS/CHFS/CSS 等调查数据或省级面板，不构成真实政策因果结论，也不替代实证研究。

## 5. 致谢

感谢课程提供的社科研究 AI 工具框架与教学材料（包括 OpenCode、skill-creator、review-gen、gap-analysis、proposal-gen 及 DeepSeek Harness 插件实验背景），以及 OpenAlex、Crossref、arXiv 等开放学术基础设施。课程基线的具体作者与版本以原课程材料为准；本仓库仅在文件已有信息范围内署名，不对未注明的上游作者作推测。
