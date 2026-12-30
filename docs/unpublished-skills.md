# 未纳入发布源码的维护类 Skill 说明

本仓库实际发布 **5 个 Skill** 与 **21 个 Agent**。原项目中的另外两个维护类 Skill 因再分发许可无法确认，本次没有将其源码复制到公开仓库。

## 1. 未纳入的 Skill

| Skill | 原目录 | 未纳入原因 | 功能影响 |
|---|---|---|---|
| `skill-quality-reviewer` | `.opencode/skills/skill-quality-reviewer/` | 目录内没有 LICENSE / 许可证文件；README 与 SKILL.md 未注明作者、上游来源、版权人或再分发许可 | 本仓库不直接提供“四维质量评分 + 改进计划”的自动化质量评审 Skill；可继续手工评审，或从有合法授权的来源自行安装 |
| `skill-improver` | `.opencode/skills/skill-improver/` | 目录内没有 LICENSE / 许可证文件；README 与 SKILL.md 未注明作者、上游来源、版权人或再分发许可 | 本仓库不直接提供“按 improvement-plan 核对并改进 Skill”的 Skill；可继续手工改进；其 Bash 辅助脚本在原项目中亦未完成 Windows 运行验证 |

> 说明：这两个 Skill 是原项目/课程环境中的工具，不应视为本仓库作者原创。本次按“来源与再分发权限不明确不公开源码”的原则处理，仓库中不包含它们的 `SKILL.md`、`references/`、`scripts/` 或示例源码。

## 2. 已纳入的维护类 Skill

- `skill-creator`：目录内带有 `LICENSE.txt`（Apache License 2.0 文本），因此保留完整目录及原许可证文件后纳入。其上游作者、版本与版权人未在目录内注明；发布副本包含对 UTF-8 读取兼容性的小范围修改（详见 `THIRD_PARTY_NOTICES.md`）。
- 其余四个发布的 Skill：`social-science-toolkit`（统一入口）、`my-paper-search`、`review-gen`、`gap-analysis`。

## 3. 如你已有合法授权，如何自行安装

以下步骤仅提供安装方法，**本仓库不提供这两个 Skill 的源码下载**。请先向课程提供方、原作者或原项目确认授权范围，再取得完整目录。

1. 确认你取得的目录包含 `SKILL.md` 及其 `references/`、`scripts/`、示例等完整资源，并保留原始许可证/作者说明（如有）。
2. 将完整目录分别放到项目的：
   - `.opencode/skills/skill-quality-reviewer/`
   - `.opencode/skills/skill-improver/`
3. 使用 `skill-creator` 的格式验证器检查（需先安装 Python 依赖，见 [环境配置指南](skill-environment.md)）：

   ```powershell
   .\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\skill-creator\scripts\quick_validate.py .opencode\skills\skill-quality-reviewer
   .\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\skill-creator\scripts\quick_validate.py .opencode\skills\skill-improver
   ```

4. 重新在 OpenCode 中确认技能清单（只读查询）：

   ```powershell
   $loc = [uri]::EscapeDataString((Get-Location).Path)
   opencode api get "/api/skill?location%5Bdirectory%5D=$loc"
   ```

5. 依赖与限制：
   - `skill-quality-reviewer` 没有 Python 第三方依赖；其 `scripts/extract-yaml.sh` 需要 Bash 与 `sed`。
   - `skill-improver` 没有 Python 第三方依赖；其 Shell 脚本依赖 Bash/Unix 命令，且原说明指出备份路径与文档示例存在不一致，在 Windows 默认 PowerShell 中未验证，使用前必须核对目标与备份位置。
   - 两者的质量评分/改进流程依赖会话模型；模型输出不替代人工确认、备份和实际验证。

## 4. 功能替代建议

- 需要检查/创建 Skill 结构与格式：使用本仓库的 `skill-creator`（`quick_validate.py`、`package_skill.py` 等；Claude CLI 专用评测分支未验证）。
- 需要质量评审：可参考公开发布的 Skill 写作规范，人工做描述、组织、风格、结构四维检查。
- 需要改进 Skill：先人工核对现状、确认范围、备份，再按清单修改；修改后重新运行格式验证。
- 统一入口 `social-science-toolkit` 仍会在路由说明中提到这两个工具名称；在本仓库中它们属于“可选外部安装”，不会自动存在。
