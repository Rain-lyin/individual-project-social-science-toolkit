# 示例与离线演示

本目录是发布版示例的总入口。所有示例均使用**合成/演示材料或公开元数据**，仅用于演示工具操作、数据结构和科研工作流，不得当作真实研究证据、真实检索推荐或论文全文。

## 1. 老师快速体验：三个无需 API Key 的独立演示

在项目根目录执行（先按根 README 创建并安装 `.venv` 依赖；ResearchRabbit 演示只需要 Node.js）：

```powershell
# 演示一：my-paper-search（合成 7 条记录）
.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\my-paper-search\scripts\offline_demo.py

# 演示二：ResearchRabbit 自研插件（演示题录）
node plugins\dsh-researchrabbit-assistant\demo\run.mjs
```

预期结果：

- 演示一：原始 7 条合成记录 → 去重后 6 条；规则建议 `拟纳入 1`、`拟排除 1`、`待定 4`；CSV、Markdown、RIS、BibTeX 四种格式导出通过。脚本使用临时目录，不会在仓库中留下输出文件。若需保留输出，可追加 `--output-dir <不存在的新目录>`。
- 演示二：2 篇种子题录回读成功；6 条演示记录中，文件内部重复 1、已有文献 2、疑似重复待核 1、新增候选 2。只使用仓库内演示题录与登记，不需要 DSH 账号、模型或 npm 安装。

也可以运行一键脚本（同样调用上述两个原生命令，不替代各工具独立运行能力）：

```powershell
powershell -ExecutionPolicy Bypass -File examples\run-offline-demos.ps1
```

> 说明：脚本优先使用项目 `.venv\Scripts\python.exe`，不存在时回退到 PATH 中的 `python`；仅执行离线演示，不联网、不调用模型。

**演示三（独立仿真项目）**：`simulations/household-consumption-simulation/` 使用自己的 `requirements.txt` 与独立 `.venv`，不需要任何 API Key。从仓库根目录执行：

```powershell
Set-Location simulations\household-consumption-simulation
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -X utf8 -B examples\minimal_run.py
.\.venv\Scripts\python.exe -X utf8 -B run_experiments.py --output-root runs\demo-experiments
.\.venv\Scripts\python.exe -m streamlit run app.py
Set-Location ..\..
```

该演示生成 100 个家庭 Agent × 30 轮的基准、A/B 干预、参数敏感性、固定 seed 复现、10 seed 配对与 7 张图；公开参考结果已保存在 `simulations/household-consumption-simulation/outputs/`，复跑请写入新的 `runs\...` 目录，不要覆盖公开结果。完整说明见 [simulations/household-consumption-simulation/README.md](../simulations/household-consumption-simulation/README.md)。全部为合成/仿真数据，不调用真实 LLM/API。

## 2. 各工具最小案例位置

| 工具 | 最小案例/演示入口 | 输入 | 预期输出 |
|---|---|---|---|
| my-paper-search | `.opencode/skills/my-paper-search/examples/offline-demo/` | 合成主题、7 条合成记录、筛选标准 JSON | 去重、规则预筛、四种格式导出与摘要 |
| my-paper-search（较大示例） | `.opencode/skills/my-paper-search/examples/minimal-case/` | 公开 API 检索配置与历史输出 | 来源对比、去重、预筛与导出示例 |
| review-gen | `.opencode/skills/review-gen/examples/minimal-case/` | 5 篇合成文献池与笔记 | 主题分类、大纲、综述片段、四道闸口清单（全未批准） |
| gap-analysis | `.opencode/skills/gap-analysis/examples/minimal-case/` | 合成纳入池、30-notes、90-final | 3 个待裁决候选缺口、证据表、裁决模板 |
| skill-creator | `.opencode/skills/skill-creator/examples/minimal-case/` | 合成用户需求、合成中文摘要 | `skill-example.md`、静态关键词结果 |
| social-science-toolkit | `.opencode/skills/social-science-toolkit/examples/minimal-case/` | 合成进度/交接/维护场景 | 导航、进度与交接判断模板 |
| dsh-researchrabbit-assistant | `plugins/dsh-researchrabbit-assistant/demo/` | 4 条演示题录、2 篇种子登记、6 条演示导入 | 种子回读 + 去重分类结果 |
| composer-counter | `plugins/composer-counter/test.mjs` | 模拟客户端草稿文本 | 字素计数断言（无界面截图） |
| 家庭消费结构升级多智能体仿真系统 | `simulations/household-consumption-simulation/examples/minimal_run.py` | 10 个合成家庭、3 轮 | 运行成功并打印升级指数/消费占比（纯内存）；完整实验入口 `run_experiments.py` |

更详细的示例说明、数据转换与人工审批要求见 [docs/skill-examples.md](../docs/skill-examples.md)。

## 3. 合成数据声明

- `my-paper-search` 离线演示与 `dsh-researchrabbit-assistant` 演示使用明确标注的合成/演示题录元数据，不含个人文献库、真实账号或论文全文。
- `review-gen`、`gap-analysis`、`social-science-toolkit`、`skill-creator` 的最小案例使用合成材料（`SYN-R01`–`SYN-R05`、`(fictional)` 刊名、`example.invalid` 链接、虚构 Skill 名称等）。
- `my-paper-search/examples/minimal-case/` 含公开 API 返回的公开题录元数据示例，用于展示输出结构，不是论文全文，也不构成正式纳入证据。
- 所有示例输出不代表真实模型运行结果，也不构成真实科研结论；真实研究必须由研究者完成全文阅读、证据核验和人工审批。
- 独立仿真项目的全部家庭 Agent、网络与实验结果均为合成/仿真数据，仅用于模型内机制演示，不是真实调查数据或真实政策因果效应。

## 4. 相关文档

- 根目录 [README.md](../README.md)：项目介绍、安装、快速开始、测试结果与全部工具清单。
- [docs/skill-environment.md](../docs/skill-environment.md)：环境、依赖、API Key 与已知限制。
- [docs/skill-examples.md](../docs/skill-examples.md)：全部示例导航与合成数据声明。
- [docs/unpublished-skills.md](../docs/unpublished-skills.md)：未收录源码的两个维护类 Skill 说明。
- [docs/verification.md](../docs/verification.md)：独立环境验收记录。
