# 社科研究AI工具箱（social-science-toolkit）

面向社会科学研究的统一任务导航入口。它帮助研究者判断当前处于哪个科研阶段、缺什么材料、下一步该用哪个 Skill，以及两个工具之间能否安全交接。它不替代研究者作审批，不自动串联各 Skill，也不是新的论文生成器。

## 1. 工具箱简介

本仓库发布五个独立 Skill（social-science-toolkit、my-paper-search、review-gen、gap-analysis、skill-creator）和三套 Agent 系统；另有 skill-quality-reviewer、skill-improver 两个维护类 Skill 因再分发许可未确认而未收录源码，安装说明见 [docs/unpublished-skills.md](../../../docs/unpublished-skills.md)。它们各有输入输出和人工闸口，直接使用完全有效。本入口解决的是另一个问题：当任务跨多个阶段、研究进度不明，或需要检查材料能否交给下游时，如何在不绕过审批的前提下选择下一步。

本入口的成果是**导航、进度报告和交接判断**，不是检索结果、综述正文、缺口结论或开题报告。

## 2. 适用人群

- 刚开始使用本项目，不知道文献检索、综述、缺口分析、开题和 Skill 维护工具如何衔接的研究者。
- 已完成一部分工作，需要核对“做到哪一步、还缺什么”的用户。
- 需要检查检索产物能否进入综述、综述能否进入缺口分析、缺口能否进入方案系统的人。
- 需要协调 Skill 评价与改进，但不想让工具自行修改文件的人。
- 需要教学演示的教师或使用者；演示必须使用明确标注的合成材料。

## 3. 核心功能

- 识别研究需求和当前阶段，推荐一个主目标工具。
- 检查必要输入和阶段前置条件，区分缺失、不可读和未核实。
- 依据真实状态、审批记录和产物提供只读进度报告。
- 检查四类上下游材料交接。
- 提醒人工闸口、审批失效和学术诚信边界。
- 协调“创建/评价/确认/备份/改进/验证/复评”的 Skill 维护顺序。
- 在权限允许且任务明确时，引导当前会话按需加载一个目标 Skill。

## 4. 工具箱架构

```text
用户请求
   ↓
统一入口（本 Skill，只导航和检查）
   ├── my-paper-search      检索、去重、规则预筛
   ├── review-gen           综述、引用核验、Word 排版
   ├── gap-analysis         缺口分析、核验、侦察、裁决
   ├── skill-creator        创建或结构性调整 Skill
   ├── skill-quality-reviewer 质量评估、改进计划（可选，本仓库未收录源码）
   ├── skill-improver       按计划改进（可选，本仓库未收录源码）
   └── proposal-gen         9 Agent 研究方案系统（由操作者切换）
```

统一入口不直接调用上述工具。当前会话可以在权限允许、任务明确时通过 OpenCode 原生 `skill` 工具加载一个 Skill；加载后由该 Skill 主导。`proposal-gen` 不是 Skill，只能由操作者选择相应主 Agent。

## 5. 发布版 Skill 清单

| Skill | 主要用途 | 说明 |
|---|---|---|
| [my-paper-search](../my-paper-search/README.md) | 七源检索、去重、规则预筛、导出 | 规则预筛不是人工纳入 |
| [review-gen](../review-gen/README.md) | 综述、证据、引用、Word 格式与人工闸口 | 四闸口不可绕过 |
| [gap-analysis](../gap-analysis/README.md) | 池内分析、池外核验、侦察和缺口裁决 | 候选不等于获批缺口 |
| [skill-creator](../skill-creator/README.md) | 创建 Skill、验证和评测 | 部分评测依赖外部 CLI，未在项目中验证 |
| [skill-quality-reviewer](../../../docs/unpublished-skills.md#skill-quality-reviewer) | 质量报告、改进计划 | 可选；本仓库未收录源码，安装说明见链接 |
| [skill-improver](../../../docs/unpublished-skills.md#skill-improver) | 按已有计划改进 Skill | 可选；本仓库未收录源码；计划、确认、备份和系统环境需先核实 |

上述 Skill 都有各自 README、最小示例或安装说明及人工边界。总入口不替代它们，也不修改它们。

## 6. 三套 Agent 系统

- `review-gen`：7 个 Agent，用于综述的多角色协作模式。
- `gap-analysis`：5 个 Agent，用于缺口识别、核验、侦察和留痕。
- `proposal-gen`：9 个 Agent，用于问题凝练、假设生成、排序和研究概述；它不是 Skill 清单之一。

Agent 的详细权限、子 Agent 范围和 Zotero 只读工具以 `.opencode/agents/` 当前配置为准。统一入口不新增、不修改、不启动这些系统。专项 Agent 会话若不允许多个 Skill，统一入口不能在其中强行加载，应回到普通主会话导航或由操作者切换。

## 7. 安装及加载方式

1. 将整个 `social-science-toolkit/` 目录放在项目的 `.opencode/skills/` 下。
2. 保留 `SKILL.md`、`README.md`、`references/` 和 `examples/` 的相对结构。
3. 不需为本入口新增 Python 依赖、`requirements.txt` 或脚本。
4. 在支持项目 Skill 的 OpenCode 会话中使用；当前会话应具备相应 Skill 加载权限。
5. 通过明确请求使用本工具箱，或在工具选择中加载 `social-science-toolkit`。

单独安装本入口只会得到导航规则和检查清单。实际检索、综述、缺口分析和格式处理仍需要对应 Skill 及其依赖环境。自行复制本目录时，不会自动带走其他 Skill、Agent 配置或研究材料。

## 8. 快速开始

可直接复制以下请求：

> 示例1：“请使用社科研究AI工具箱，检查我当前的研究进度，并告诉我下一步应该做什么。”

> 示例2：“我希望从文献检索开始完成一份研究开题报告，请先给我分阶段的工作计划，不要直接执行。”

> 示例3：“请检查现有文献综述材料是否满足研究缺口分析的前置条件。”

> 示例4：“请检查我的研究缺口分析结果是否可以交给开题报告系统。”

> 示例5：“请帮我规划现有Skill的质量评估及优化步骤。”

> 示例6：“我不知道现在应该使用哪个工具，请根据我的任务推荐合适的Skill。”

如果只想检索文献，直接对 `my-paper-search` 提出检索要求即可，不必先经过本入口。

## 9. 科研工作流

统一入口按九个阶段说明路线：研究问题及检索策略、文献检索、去重与规则预筛、人工复核及全文准备、综述及证据、综述终审、缺口分析、缺口人工裁决、开题准备与研究方案形成。

关键停点包括综述的 G-纳入、G-大纲、G-引用、G-终审，缺口的逐条裁决，以及 proposal-gen 的闸口 0、1、2 和概述审定。详见 [references/research-workflow.md](references/research-workflow.md)。

这不是自动流水线：阶段之间没有统一的自动转换程序；检索记录不会自动变成综述语料，综述定稿不会自动生成全部缺口输入，研究概述也不是正式开题报告。

## 10. 研究进度诊断

进度检查只读现有记录，不创建新的数据库、`state.json` 或 `PROGRESS.md`。它使用九种状态：未开始、材料不足、进行中、等待人工审批、已完成、产物已变更需要重新验证、暂缓、存在异常、无法核实。

文件存在不等于完成，草稿不等于定稿，旧审批不等于对新版本有效。没有权限或没有真实检查结果时要标“无法核实”。完整规则见 [references/progress-check.md](references/progress-check.md)。

## 11. 上下游交接检查

检查范围包括：

- `my-paper-search` → `review-gen`：检索和规则候选不能代替人工纳入。
- `review-gen` → `gap-analysis`：`10-pool.md`、`30-notes/`、`90-final.md` 需单独核对版本和覆盖；终审哈希不自动覆盖全部交接件。
- `gap-analysis` → `proposal-gen`：只接纳有效的获批缺口，不承认未裁决候选或虚构的“独立幸存清单”。
- `skill-quality-reviewer` → `skill-improver`：计划、当前文件、用户确认、备份和验证必须匹配。

结论只有“可以进入”“暂不能进入”“无法核实”。完整清单见 [references/handoff-checklist.md](references/handoff-checklist.md)。

## 12. Skill 维护流程

标准顺序是：需求分析 → 创建或评价 → 计划 → 用户确认 → 完整备份 → 按计划改进 → 格式与功能验证 → 重新评估 → 必要时恢复。

评审不是修改授权，计划中的预计提分不是复评结果，行号也可能因修改而漂移。`skill-improver` 若按说明单独安装，仍存在 Bash、备份路径和 Windows 兼容性限制，不能把它描述为已经可以安全自动修改。详见 [references/skill-maintenance.md](references/skill-maintenance.md)。

## 13. 权限及人工审批

- 人工审批属于研究者；总入口不记录批准、不补写原话、不解释普通“继续”为全面批准。
- 不运行 Shell、不启动子 Agent、不联网、不读取密钥、不修改正式成果。
- 不增加 Agent 权限；权限不足时说明限制并建议合规下一步。
- Skill 文本是行为规则，不是操作系统级权限隔离。真正拦截由 OpenCode 和当前 Agent 配置执行。

详见 [references/safety-boundaries.md](references/safety-boundaries.md)。

## 14. 使用限制

- 原项目六个 Skill 的原生加载已有历史验证；本发布版实际收录五个 Skill，并在独立验收中完成结构与注册检查（见根 README）。**本统一入口在真实模型对话中的自然语言自动触发尚待实际使用验证**。
- 完整跨系统自动流水线尚未实现；本入口不会自动开始或恢复研究任务。
- 进度判断依赖可读的真实材料；`proposal-gen` 没有统一机器哈希门禁，不能报告为完整防篡改核验。
- 没有权限、材料不在可读范围或检查未运行时，应接受“无法核实”的结论，而不是要求工具猜测。
- 示例全部是合成教学材料，不能用于论文、报告、审批或真实科研进度。

## 15. 示例入口

[最小使用案例](examples/minimal-case/README.md) 包含进度检查、多阶段导航、交接阻断和 Skill 维护四类合成示例。它们展示预期输出形态，不是真实触发或科研运行记录。

发布版各 Skill 的合成示例与输入输出导航见 [社科研究AI工具箱最小使用案例](../../../docs/skill-examples.md)。

## 16. 相关文档

- [环境配置指南](../../../docs/skill-environment.md)
- [各 Skill 最小使用案例](../../../docs/skill-examples.md)
- [任务识别与路由规则](references/routing-rules.md)
- [九阶段科研工作流](references/research-workflow.md)
- [进度诊断规则](references/progress-check.md)
- [材料交接清单](references/handoff-checklist.md)
- [安全与审批边界](references/safety-boundaries.md)
- [Skill 维护协调](references/skill-maintenance.md)
- [最小教学案例](examples/minimal-case/README.md)
