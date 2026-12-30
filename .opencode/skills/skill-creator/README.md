# Skill Creator（Skill 创建与维护工具）

`skill-creator` 用于创建、设计、验证和迭代改进 AI Skill。它帮助你把一项可重复的工作整理成 `SKILL.md`、随附脚本与参考资源，并通过本地验证脚本检查基本格式；目录中也保留了更完整的评测与描述优化脚本，但这些 Claude 专用评测能力当前未在 OpenCode 环境中验证。

> 适用人群：需要把研究流程、数据整理规范或写作流程沉淀为 Skill 的研究者、助教和工具维护者。即使没有深厚编程基础，也可以先完成基础 `SKILL.md`，再逐步增加脚本与资源。

## 1. 适用场景

- 从零设计一个新 Skill 的目录、触发描述和工作步骤；
- 将已有提示词、操作流程或脚本整理成 `SKILL.md`；
- 检查本地 Skill 的基本格式与 frontmatter；
- 将 Skill 打包成 `.skill` 归档（代码和依赖已识别，本文档不执行打包验证）；
- 在具备 Claude CLI 的独立环境中做触发评测和描述优化（当前 OpenCode 环境不保证可用）。

## 2. 核心能力与能力边界

| 能力 | 所需条件 | 当前验证状态 |
|---|---|---|
| 基础 Skill 编写 | 会话模型与本地文件编辑；不依赖第三方 Python 包 | 已用合成示例验证基本创建流程 |
| 本地格式验证 | Python 虚拟环境 + `PyYAML`（`quick_validate.py`） | 已验证；当前可验证发布版五个正式 Skill |
| Skill 打包 | Python 标准库 + `PyYAML`（`package_skill.py` 导入验证器） | 已识别依赖与调用条件；**未实际执行打包验证** |
| Claude CLI 触发评测 | `claude` CLI、Claude 登录/模型服务；脚本还可能写入 `.claude/commands` | **未验证**；当前环境 PATH 未发现 `claude` |
| 描述优化 | `claude` CLI、模型服务、评测循环脚本 | **未验证**；本阶段未运行任何模型评测/优化 |
| 浏览器评测查看器 | Python 标准库 HTTP 服务、系统浏览器；可选 `lsof`，Unix 后台工具；外部 CDN 资源 | 静态依赖已识别；**未运行查看器**，CDN 离线可用性未验证 |

**OpenCode 环境与 Claude 专用环境的区别：**

- 在 OpenCode 中，基础 Skill 编写、`quick_validate.py` 本地验证和打包脚本的依赖识别是可用的；本项目只对前两项做过实际验证。
- `run_eval.py`、`improve_description.py`、`run_loop.py` 通过 `claude -p` 调用 Claude CLI；`run_eval.py` 还会创建 `.claude/commands` 辅助文件。这些属于 Claude Code 专用工作流，**不是 OpenCode 当前已实现或已验证的功能**。
- Claude CLI、浏览器、`lsof`、`nohup`、`/dev/null` 和外部 CDN 不是 pip 安装项；不要写入 `requirements.txt`。

## 3. SKILL.md 的基本结构

一个 Skill 至少需要 `SKILL.md`：

```text
my-skill/
├── SKILL.md          # 必需：YAML frontmatter + 使用说明
├── scripts/          # 可选：可执行的确定性步骤或验证器
├── references/       # 可选：按需加载的详细规则、模板和示例
├── assets/           # 可选：输出模板、图标、字体等静态资源
├── agents/           # 可选：需要子代理时的角色说明（本目录为 skill-creator 自身的评审/分析参考）
├── eval-viewer/      # 可选：评测结果查看器（本目录自带）
└── evals/            # 可选：评测用例（按需创建）
```

- `name`：Skill 标识，使用小写字母、数字和连字符（kebab-case），不以下划线或连续连字符命名；`quick_validate.py` 检查其长度不超过 64 个字符。
- `description`：说明“什么时候使用”和“能做什么”，是触发匹配的核心文本；应包含具体用户请求或场景，并说明适用边界。`quick_validate.py` 检查其不包含尖括号且长度不超过 1024 个字符。
- `SKILL.md` 负责工作流概述和资源导航，详细内容尽量放在 `references/`，不要把全部细节堆在一个文件中。

## 4. 目录结构

```text
skill-creator/
├── SKILL.md
├── README.md                     # 本文件
├── requirements.txt              # PyYAML
├── LICENSE.txt                   # 目录内现有许可证文本
├── scripts/
│   ├── quick_validate.py         # 基础 frontmatter/格式验证
│   ├── package_skill.py          # 打包为 .skill 归档
│   ├── aggregate_benchmark.py    # 评测结果汇总（标准库）
│   ├── generate_report.py        # HTML 报告生成（标准库）
│   ├── improve_description.py    # Claude CLI 描述优化
│   ├── run_eval.py               # Claude CLI 触发评测
│   ├── run_loop.py               # 评测/优化循环
│   └── utils.py                  # 本地辅助函数
├── references/schemas.md         # 评测与结果 JSON schema
├── assets/eval_review.html       # 描述评测查询审阅模板
├── agents/                       # grader/comparator/analyzer 等参考角色说明
└── eval-viewer/                  # 浏览器查看器与生成脚本
```

## 5. 环境及依赖要求

- 已验证环境：Windows 11、Python **3.13.17**（项目 `.venv`）、OpenCode CLI **2.5.1**。其他平台为参考，未完整实测。
- Python 依赖文件：[requirements.txt](requirements.txt)，声明 `PyYAML==6.0.4`，供 `scripts/quick_validate.py` 与 `scripts/package_skill.py` 使用。
- 其余脚本仅使用 Python 标准库。
- Claude CLI、Claude 登录/模型服务、系统浏览器、`lsof`、`nohup`、`/dev/null`、外部 CDN 均不属于 Python requirements；其可用性取决于平台和用户环境。
- 统一依赖矩阵、Linux/macOS 参考命令和常见问题见 [环境配置指南](../../../docs/skill-environment.md)。

## 6. 安装步骤

所有命令默认从**项目根目录**执行，除非另注。

### 6.1 放置 Skill

将完整的 `skill-creator/` 目录放到项目的 `.opencode/skills/skill-creator/`。原项目六个 Skill 的 OpenCode 2.5.1 原生加载记录仅作历史背景；本发布版在独立验收中检查了实际收录的五个 Skill。安装后可在 OpenCode 会话中确认技能清单，或使用：

```powershell
$loc = [uri]::EscapeDataString((Get-Location).Path)
opencode api get "/api/skill?location%5Bdirectory%5D=$loc"
```

**保留完整目录**：`scripts/`、`references/`、`assets/`、`agents/`、`eval-viewer/`、`LICENSE.txt` 和 `requirements.txt` 都是该 Skill 的一部分；只复制 `SKILL.md` 会丢失验证、打包和查看器能力。

### 6.2 安装 Python 依赖

```powershell
.\.venv\Scripts\python.exe -m pip install -r .opencode\skills\skill-creator\requirements.txt
```

Linux/macOS 参考：

```bash
./.venv/bin/python -m pip install -r .opencode/skills/skill-creator/requirements.txt
```

如果只使用本 Skill 的提示词编写能力而不运行 Python 验证脚本，可以不安装 PyYAML；但推荐安装以使用本地格式验证。

## 7. 快速开始：学术关键词提取 Skill 示例

下面是一个**只写在 README 中的最小示例**，用于说明目录、`description` 和正文结构；本阶段不创建新 Skill 文件。

```text
academic-keyword-extractor/
└── SKILL.md
```

```markdown
---
name: academic-keyword-extractor
description: This skill should be used when users ask to "extract academic keywords", "generate paper keywords", or "normalize keywords for literature screening". It extracts and ranks candidate keywords from supplied titles, abstracts, or author keywords and states its evidence for each term; it does not retrieve literature, verify citations, or invent metadata.
---

# Academic Keyword Extractor

## Inputs

- A title, abstract, or author keyword list supplied by the user.
- Optional: language, maximum number of keywords (default 8), output format (`markdown` or `json`).

## Outputs

- Ranked keywords with a short evidence phrase from the supplied text.
- For JSON: `{"keywords": [{"term": "...", "rank": 1, "evidence": "..."}]}`.

## Workflow

1. Check that the supplied text is sufficient; ask for a title or abstract when both are missing.
2. Identify concepts, methods, data, population, and setting in the supplied text.
3. Normalize capitalization and duplicates while preserving the author's terminology.
4. Rank candidates by centrality to the text and respect the requested maximum.
5. Return only terms supported by the supplied text, with evidence phrases.

## Boundaries

- Do not search the web, call literature APIs, invent references, or claim a candidate keyword is an official database term.
- If the text is too short to support the requested number, return fewer keywords and state the limitation.
```

实际创建时，再在目标项目 `.opencode/skills/academic-keyword-extractor/SKILL.md` 写入文件；这份 README 示例本身不会修改你的项目。

## 8. 本地格式验证：quick_validate.py

`scripts/quick_validate.py` 接受一个参数：Skill 目录路径。它检查 `SKILL.md` 是否存在、YAML frontmatter 是否可解析、允许的顶层字段（`name`、`description`、`license`、`allowed-tools`、`metadata`、`compatibility`）、`name`/`description` 基本规则，以及 `compatibility` 长度限制。

```powershell
# 从项目根目录执行；验证本项目的一个现有 Skill 作为示例
.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\skill-creator\scripts\quick_validate.py .opencode\skills\my-paper-search
```

预期输出：`Skill is valid!`。

### Windows 中文编码注意事项

当前 `quick_validate.py` 使用 `Path.read_text()` 的默认编码；在 Windows 中文系统默认 cp936 环境下，读取含中文的 UTF-8 `SKILL.md` 可能抛出 `UnicodeDecodeError`。推荐使用优先的单次参数：

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\skill-creator\scripts\quick_validate.py .opencode\skills\skill-creator
```

也可只在当前 PowerShell 会话临时设置环境变量，随后移除：

```powershell
$env:PYTHONUTF8 = '1'
try {
  .\.venv\Scripts\python.exe -B .opencode\skills\skill-creator\scripts\quick_validate.py .opencode\skills\skill-creator
} finally {
  Remove-Item Env:PYTHONUTF8 -ErrorAction SilentlyContinue
}
```

不要修改系统永久环境变量，也不要为此修改验证脚本源码；此问题属于现有平台兼容性限制，不是 Skill 格式本身无效。

## 9. 打包：package_skill.py

`scripts/package_skill.py` 在打包前调用 `quick_validate.py`，将 Skill 目录压缩为 `.skill` 归档（ZIP 格式），并排除 `__pycache__`、`node_modules`、`*.pyc`、`.DS_Store`、根目录 `evals/` 等构建/测试产物。它依赖 Python 标准库和 `PyYAML`。

脚本使用 `from scripts.quick_validate import validate_skill`，因此**应从 `skill-creator` 目录以模块方式调用**，而不是从项目根直接执行脚本路径。按源码，调用形态如下（本阶段只验证了无参数时的模块加载/用法提示，**没有执行实际打包**）：

```powershell
# 在项目根目录切换至 skill-creator 目录；指定输出目录，避免把 .skill 写到意外位置
Push-Location .opencode\skills\skill-creator
try {
  & ..\..\..\.venv\Scripts\python.exe -B -m scripts.package_skill `
    ..\my-paper-search ..\..\..\dist
} finally {
  Pop-Location
}
```

运行前请确认目标 Skill 目录和输出目录；打包成功后会生成 `<skill-name>.skill` 文件。不同平台的相对路径写法可能不同；如果未指定输出目录，脚本会将归档写入当前目录。

## 10. Claude CLI 评测与描述优化（未验证）

以下脚本在当前 OpenCode 项目中**没有完成实际运行验证**，仅保留为目录内原有工具代码：

- `scripts/run_eval.py`：为评测查询调用 `claude -p`，检测 Skill 是否被触发，输出结果 JSON；会在项目根附近创建或写入 `.claude/commands/` 下的临时命令文件。
- `scripts/improve_description.py`：根据评测结果调用 `claude -p` 改进 `description`。
- `scripts/run_loop.py`：组合触发评测与描述优化，进行多轮迭代，并可生成 HTML 报告、打开系统浏览器。
- `scripts/aggregate_benchmark.py`、`scripts/generate_report.py`：仅标准库的评测汇总/报告辅助脚本，但依赖既有评测结果目录结构。

要使用这些功能，需要本机存在可执行的 `claude` 命令，并完成 Claude 登录/模型配置；当前环境未发现 `claude`，因此不能把它们写成 OpenCode 当前已具备的能力。它们涉及额外模型调用、网络与文件写入，首次使用前应先检查脚本、输入输出路径和费用/权限。

## 11. 浏览器查看器与外部 CDN

- `eval-viewer/generate_review.py` 本身使用 Python 标准库（HTTP 服务、JSON、浏览器打开），用于展示评测结果并收集 `feedback.json`；它可能调用 `lsof` 清理端口（缺失时给出提示）。
- 查看器页面模板 `eval-viewer/viewer.html` 引用 SheetJS CDN，部分 HTML 模板引用 Google Fonts；因此完全离线或 CDN 不可用时，页面可能缺少字体或导出能力。
- 在 Unix 上常配合 `nohup`、`/dev/null` 后台运行；Windows 默认 PowerShell 不一定具备这些命令，需按本机环境调整或以前台方式运行。本项目未实际运行该查看器。

## 12. 验证及测试方法

1. 依赖导入检查：

```powershell
.\.venv\Scripts\python.exe -X utf8 -c "import yaml; print('imports ok')"
```

2. 本地格式验证（见第 8 节）：

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\skill-creator\scripts\quick_validate.py .opencode\skills\skill-creator
```

3. OpenCode 注册表检查（见第 6 节）；在 OpenCode 会话中显式加载 `skill-creator`。

4. 本发布版在独立验收中完成 Skill 结构与注册检查（见根 README）；本目录没有独立的单元测试套件。`run_eval.py`、`run_loop.py` 等脚本未在本项目验证。统一环境检查命令见 [环境配置指南](../../../docs/skill-environment.md)。

## 13. 常见问题

| 问题 | 处理 |
|---|---|
| `ModuleNotFoundError: No module named 'yaml'` | 在 `.venv` 中安装 `requirements.txt`（PyYAML） |
| `UnicodeDecodeError: 'gbk' codec can't decode ...` | 使用 `python -X utf8 -B ...`，或按第 8 节在当前会话临时设置 `PYTHONUTF8=1` |
| `No module named 'scripts.quick_validate'` | 从 `skill-creator` 目录以 `-m scripts.package_skill` 调用，而不是直接执行脚本路径 |
| 找不到 `claude` / 评测无法运行 | 这属于 Claude CLI 专用能力；当前 OpenCode 环境未验证。不要将其视为基础创建/格式验证失败 |
| 中文 `SKILL.md` 验证失败 | 先确认 frontmatter 是合法 YAML；若报编码错误，按第 8 节启用 UTF-8 模式 |
| 查看器字体或表格导出缺失 | 查看器依赖外部 CDN；离线时可能缺少资源，本阶段未验证完整查看器 |

## 14. 已知限制

- 本目录的 `quick_validate.py` 只做基础格式与字段检查，不评价 Skill 内容质量；质量评价可使用 skill-quality-reviewer（本仓库未收录源码，见 [docs/unpublished-skills.md](../../../docs/unpublished-skills.md#skill-quality-reviewer)）。
- Claude 专用评测、描述优化和子代理循环未在当前 OpenCode 环境验证；它们不是 OpenCode 2.5.1 的内置功能。
- 打包脚本本次未实际执行；归档内容、排除规则和平台路径用法只做了静态核对。
- 查看器依赖系统浏览器、可选 `lsof`、Unix 后台工具和外部 CDN；离线可用性未验证。
- 其他平台（Linux/macOS）与 Python 版本未完整实测；只确认当前 Windows 11 + Python 3.13.17 环境下的已记录验证结果。

## 15. 许可证、来源与相关工具

- 目录内保留的许可证文件为 [LICENSE.txt](LICENSE.txt)（Apache License 2.0 文本）；使用、修改或再分发本项目中的该目录时，请遵循该文件。此处不重新认定作者、上游版本或原创归属。
- 目录中的 `agents/`、`references/schemas.md`、`eval-viewer/` 等是随目录保留的参考与辅助资源；其用途见本文件第 4 节。
- 相关工具：skill-quality-reviewer 用于质量评审；skill-improver 用于按改进计划修改 Skill。两者因再分发许可未确认未收录源码，安装说明见 [docs/unpublished-skills.md](../../../docs/unpublished-skills.md)。
- 统一环境与依赖说明：[docs/skill-environment.md](../../../docs/skill-environment.md)。

## 16. 最小案例入口

- **位置**：[examples/minimal-case/README.md](examples/minimal-case/README.md)。
- **所需输入**：合成用户需求 `examples/minimal-case/input/user-requirement.md` 与合成中文摘要 `examples/minimal-case/input/synthetic-abstract.md`。
- **如何查看或运行**：阅读 `expected-output/skill-example.md` 和 `keyword-result.md`；如需格式验证，可按案例 README 在**项目外临时目录**把 `skill-example.md` 另存为 `SKILL.md` 后运行 `quick_validate.py`。示例文件不叫 `SKILL.md`，不会被项目注册为新的正式 Skill。
- **预期输出**：合法的 `academic-keyword-extractor` 示例 Skill 文档（name/description、输入输出、流程、边界）与静态关键词结果。
- **联网/API Key/验证**：不需要联网和 API Key；未调用 Claude CLI 或真实模型。`quick_validate.py` 已在项目外临时目录实际运行通过（`Skill is valid!`）。
