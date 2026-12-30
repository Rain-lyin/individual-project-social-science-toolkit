# skill-creator 最小案例：创建学术关键词提取 Skill

本案例演示如何把一个合成用户需求整理成 `academic-keyword-extractor` 的 Skill 文档结构、触发 description、输入输出约定，并给出一个静态预期关键词结果。案例只使用虚构材料，不包含真实论文或个人数据。

> 注意：本案例把示例 Skill 存为 `expected-output/skill-example.md`，**没有**在项目 `.opencode/skills/` 扫描路径中创建嵌套的 `SKILL.md`，因此不会被 OpenCode 注册为新的正式 Skill。若要实际安装，请用户在项目外或自己的 Skill 目录中创建独立目录并保存为 `SKILL.md`。

## 1. 目录结构

```text
examples/minimal-case/
├── README.md                              # 本文件
├── input/
│   ├── user-requirement.md                # 合成用户需求
│   └── synthetic-abstract.md              # 合成的中文摘要与请求参数
└── expected-output/
    ├── skill-example.md                   # 示例 Skill（不是 SKILL.md，不被注册）
    └── keyword-result.md                  # 静态预期关键词结果
```

## 2. 输入

- `input/user-requirement.md`：用户要求创建一个“学术论文关键词提取” Skill，说明适用场景、触发条件、输入输出、边界和示例要求。
- `input/synthetic-abstract.md`：虚构的中文摘要，主题为“居民收入增长与家庭消费结构升级”，输出语言 `zh`、最多 5 个关键词、Markdown 格式。

## 3. 预期输出

- `expected-output/skill-example.md`：
  - 合法 `name`：`academic-keyword-extractor`；
  - description 包含具体触发请求（extract academic keywords、generate paper keywords、normalize keywords for literature screening 等）、能力和排除边界；
  - 包含 `Inputs`、`Outputs`、`Workflow`、`Boundaries` 和示例说明；
  - 强调不联网、不编造元数据、不声称官方主题词。
- `expected-output/keyword-result.md`：对合成摘要的静态预期结果（5 个中文关键词 + 原文证据短语），并说明输入不足时返回少量关键词。

## 4. 如何使用与验证

1. 阅读 `input/user-requirement.md` 和 `expected-output/skill-example.md`，理解 `name`、`description`、正文步骤和资源的关系。
2. 若要在**项目外临时目录**验证格式，可把示例另存为 `SKILL.md` 后运行 `quick_validate.py`；不要把示例直接复制到 `.opencode/skills/academic-keyword-extractor` 而误注册为正式 Skill（除非你确实要安装自己的 Skill）。

```powershell
# 仅写入项目外临时目录，不修改当前项目 Skill 目录
$demo = Join-Path $env:TEMP "ace-skill-validation"
New-Item -ItemType Directory -Force -Path (Join-Path $demo "academic-keyword-extractor") | Out-Null
Copy-Item .opencode\skills\skill-creator\examples\minimal-case\expected-output\skill-example.md `
  (Join-Path $demo "academic-keyword-extractor\SKILL.md")
.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\skill-creator\scripts\quick_validate.py `
  (Join-Path $demo "academic-keyword-extractor")
```

- 预期输出：`Skill is valid!`；该命令只读临时目录并打印验证结果。
- `-X utf8` 用于避免 Windows cp936 读取中文 UTF-8 文件时出现编码问题；`-B` 避免生成字节码缓存。
- 本案例的 `keyword-result.md` 是**静态预期示例**，没有调用真实模型生成，也不是自动评测结果。

## 5. 能力边界

| 能力 | 本案例覆盖情况 |
|---|---|
| 基础 Skill 编写 | 已展示需求、name/description、输入输出、步骤与边界 |
| 本地格式验证 | 可在项目外临时目录用 `quick_validate.py` 验证（本项目已实际运行通过） |
| Skill 打包 | 本案例未执行 `package_skill.py` |
| Claude CLI 评测 / 描述优化 | 本案例未调用；当前 OpenCode 环境未验证这些 Claude 专用能力 |
| 浏览器评测查看器 | 本案例未运行 |

统一环境说明见 [环境配置指南](../../../../../docs/skill-environment.md)；上接 [skill-creator README](../../README.md)；后续维护类工具 skill-quality-reviewer 与 skill-improver 因再分发许可未确认未收录源码，安装说明见 [docs/unpublished-skills.md](../../../../../docs/unpublished-skills.md)。
