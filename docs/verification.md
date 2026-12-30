# 独立环境验收记录

- 验收日期：2026-12-31
- 验收对象：本仓库正式发布目录 `individual-project-social-science-toolkit`（GitHub 正式发布目录，未上传、未创建远程仓库）
- 验收方式：在**原项目之外**的系统临时目录建立全新副本，使用系统 Python 重新创建独立虚拟环境，按根 README 安装公开依赖并执行离线测试；不读取原项目 `.env`，不复用原 `.venv`，不设置指向原项目的 `PYTHONPATH` 或符号链接。
- 验收路径（脱敏）：`C:\Users\<USER>\AppData\Local\Temp\社科研究AI工具箱 独立验收 20261231 终验`（含中文和空格）
- 证据目录（公开仓库之外，脱敏）：`<EVIDENCE_DIR>`（本次专用验收证据目录）
- 结论：**发布目录通过本次独立环境验收；无阻断独立运行的代码缺陷（P0）；已知限制与未验证项见第 8 节。**

> 说明：本次验收机未安装 Git，因此无法执行 `git init` 或使用 Git 索引生成交付清单；独立测试副本按发布目录人工清单（250 个文件、逐文件 SHA-256 核对）复制。发布目录的 `.gitignore` 已按规则人工检查，上传 GitHub 前仍需安装 Git 并复核忽略效果。

## 1. 独立环境与依赖安装

### 1.1 环境版本

| 项目 | 实际值 | 备注 |
|---|---|---|
| 操作系统 | Windows 11（Windows_NT 10.0.x，win32 x64） | 仅在 Windows 11 验证 |
| 系统 Python | 3.13.17（`C:\Users\<USER>\AppData\Local\Programs\Python\Python313\python.exe`） | 验收机 PATH 中原 `python` 指向原项目 `.venv`，本次显式使用系统 Python 路径创建新 venv |
| 独立虚拟环境 | `<TEST_DIR>\.venv` | 使用 `python -m venv .venv` 创建，未使用 `--system-site-packages` |
| Node.js | v26.13.0 | 两个插件无 npm 第三方依赖，未执行 `npm install` |
| OpenCode CLI | `opencode v2.5.1` | 仅用于只读发现与兼容性检查；未启动真实模型会话 |
| 系统浏览器 | Microsoft Edge（系统安装） | 仅用于 `my-paper-search` 的本地 CNKI mock 页面测试 |
| Git | 未安装（`git --version` 不可用） | 本次未执行 Git 索引/提交；见“限制” |

### 1.2 虚拟环境隔离核验

独立环境内执行检查（脱敏后）：

```text
sys.executable = <TEST_DIR>\.venv\Scripts\python.exe
sys.prefix     = <TEST_DIR>\.venv
sys.base_prefix= C:\Users\<USER>\AppData\Local\Programs\Python\Python313
site-packages  = [<TEST_DIR>\.venv, <TEST_DIR>\.venv\Lib\site-packages]
```

- 创建 venv 后初始仅安装 `pip 26.2.2`（无第三方包、无原项目包）。
- 测试子进程环境已移除 `VIRTUAL_ENV`、`PYTHONPATH`、`PYTHONHOME`；PATH 过滤掉原项目路径；设置 `PYTHONNOUSERSITE=1`、`PYTHONDONTWRITEBYTECODE=1`；未修改全局环境变量。
- 测试副本中不包含原项目 `AGENTS.md`、`.env`、`.venv`、正式成果目录或改进核对文件。

### 1.3 依赖安装记录

命令（在独立副本根目录执行）：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

- 安装退出码：**0**
- 下载来源：当前 pip 配置的清华 PyPI 镜像 `https://pypi.tuna.tsinghua.edu.cn/simple`（公开依赖）；未关闭 SSL 证书校验。
- 实际安装包（来自 `importlib.metadata`）：

| 包 | 版本 | 类型 |
|---|---|---|
| PyYAML | 6.0.4 | `requirements.txt` 直接依赖 |
| python-docx | 1.2.0 | `requirements.txt` 直接依赖 |
| python-dotenv | 1.2.4 | `requirements.txt` 直接依赖 |
| playwright | 1.65.2 | `requirements.txt` 直接依赖 |
| pypdf | 7.2.0 | `requirements.txt` 直接依赖 |
| lxml | 6.2.1 | 传递依赖 |
| greenlet | 3.5.6 | 传递依赖 |
| typing_extensions | 4.16.0 | 传递依赖 |
| pip | 26.2.2 | venv 自带 |

- `python -m pip check` 退出码 **0**，输出：`No broken requirements found.`
- 未安装全局 npm 包，未安装到系统 Python 或原项目 `.venv`；未运行 `playwright install chromium`（使用系统 Edge）。

## 2. 发布文件与独立副本

- 发布目录文件数：**250**（其中 `.opencode/skills/` 5 个 Skill，`.opencode/agents/` 21 个 Agent，`plugins/` 2 个插件）。
- 独立副本由发布目录逐文件复制，源/目标 SHA-256 逐一核对一致；记录见证据目录 `published-file-manifest.json`。
- 发布目录与测试副本均不含：`.env`、真实凭据、`.venv`、`node_modules`、`__pycache__`、浏览器个人配置、真实论文全文/个人文献库、`review/`、`gap-analysis/`、`proposal/` 正式成果、`backups/`、`migration-evidence/`、内部改进核对文件。
- 发布目录未初始化 Git（验收机无 Git 命令），也未创建远程仓库或执行上传。

## 3. 两个无密钥离线演示

均在独立副本根目录执行；两个演示各连续运行两次，退出码均为 **0**，两次输出完全一致。

### 3.1 my-paper-search 离线演示

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\my-paper-search\scripts\offline_demo.py
```

实际输出（退出码 0）：

```text
合成演示 | 原始 7 条 → 去重 6 条 | {'待定': 4, '拟纳入': 1, '拟排除': 1}
CSV、Markdown、RIS、BibTeX 导出通过。未执行实际检索或人工审批。
```

- 断言条件：原始 7 条、去重 6 条、拟纳入 1、拟排除 1、待定 4、四种格式导出通过 —— 全部满足。
- 默认使用临时目录：运行前后测试副本文件快照无新增/删除/修改。
- 附加运行 `--output-dir <证据目录>/demo-artifacts-final/my-paper-search-demo-output`（目录原先不存在）退出码 0，核验结果：
  - `papers_unique.csv`：6 行，无重复列名；
  - `screening_rules.csv`：6 行，无重复列名，`proposed_decision` 为 `拟纳入 1 / 拟排除 1 / 待定 4`，`human_decision` 全部为空，唯一 `paper_id` 6 个；
  - `literature/literature.{csv,md,ris,bib}` 与 `literature/included.{csv,md,ris,bib}` 共 8 个文件均存在且非空；`literature.csv` 6 行，`included.csv` 1 行。
- 不依赖 API Key、模型账户、个人文献库、真实检索服务或原项目。

### 3.2 ResearchRabbit 自研插件离线演示

```powershell
node plugins\dsh-researchrabbit-assistant\demo\run.mjs
```

实际结果（退出码 0）：

- 输出“离线示例 · 已回读两篇种子题录”；
- 表格 6 行分类：`existing` 2、`internal_duplicate` 1、`suspected` 1、`new` 2；
- 汇总行：`共 6 条，文件内重复 1，库中已有 2，疑似重复待核 1，新增候选 2。`
- 不依赖 DSH 账号、模型、npm 包、真实 ResearchRabbit 账号、个人文献库或网络。

### 3.3 路径、重复性与文件副作用

- 两个演示均在含**中文和空格**的 `<TEST_DIR>` 中运行通过。
- 重复运行输出完全一致（两个演示均为 `repeat_identical = true`）。
- 一键入口 `powershell -ExecutionPolicy Bypass -File examples\run-offline-demos.ps1` 在独立副本中退出码 0，依次输出 `[1/2]` 与 `[2/2]` 标记并完成两个演示；它只是调用原有两条独立命令，不替代各工具独立运行能力。
- 运行前后测试副本文件快照（排除 `.venv`）比较：`added=[]`、`removed=[]`、`modified=[]`。
- 演示与测试全程未产生意外文件；证据目录中的 `--output-dir` 产物为主动要求的保留输出。

## 4. 测试结果

### 4.1 Python 测试（unittest）

| 测试组 | 测试文件 | 原有基准 | 实际数量 | 通过 | 失败 | 错误 | 跳过 | 退出码 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| my-paper-search | `test_my_cnki_search.py`（本地 mock 浏览器/PDF） | — | 5 | 5 | 0 | 0 | 0 | 0 |
| my-paper-search | `test_research_workflow.py` | — | 6 | 6 | 0 | 0 | 0 | 0 |
| my-paper-search | `test_screening_181.py` | — | 13 | 13 | 0 | 0 | 0 | 0 |
| my-paper-search | `test_search_pipeline.py` | — | 20 | 20 | 0 | 0 | 0 | 0 |
| **my-paper-search 小计** | 4 个文件 | 44 | 44 | 44 | 0 | 0 | 0 | 0 |
| review-gen | `test_workflow.py` | — | 10 | 10 | 0 | 0 | 0 | 0 |
| review-gen | `test_format_docx.py` | — | 2 | 2 | 0 | 0 | 0 | 0 |
| **review-gen 小计** | 2 个文件 | 12 | 12 | 12 | 0 | 0 | 0 | 0 |
| gap-analysis | `test_workflow.py` | 5 | 5 | 5 | 0 | 0 | 0 | 0 |
| **Python 总计** | — | 61 | 61 | 61 | 0 | 0 | 0 | — |

说明：`test_my_cnki_search.py` 使用 Playwright 与系统 Edge 打开仓库内 `tests/fixtures/mock_cnki/` 的本地 HTML 页面，不访问真实知网；`test_format_docx.py` 使用 `python-docx` 在临时目录生成/回读 DOCX；所有测试使用合成数据或临时夹具。

### 4.2 Node.js 测试

| 测试组 | 命令摘要 | 原有基准 | 实际数量 | 通过 | 失败 | 跳过 | 退出码 |
|---|---|---:|---:|---:|---:|---:|---:|
| dsh-researchrabbit-assistant | `node --test plugins\dsh-researchrabbit-assistant\tests\core.test.mjs plugins\dsh-researchrabbit-assistant\tests\portable.test.mjs` | 20 | 20 | 20 | 0 | 0 | 0 |
| composer-counter | `node --test plugins\composer-counter\test.mjs` | 1 | 1 | 1 | 0 | 0 | 0 |
| **Node 总计** | — | 21 | 21 | 21 | 0 | 0 | — |

### 4.3 合计（原有基准 82）

| 指标 | 数量 |
|---|---:|
| 实际测试总数 | 82 |
| 通过 | 82 |
| 失败 | 0 |
| 错误 | 0 |
| 跳过 | 0 |
| 退出码 | 全部为 0 |

> 82（及任何历史基准数字）未写死为程序成功条件；以上按本次实际发现与执行数量统计。实际数量与原有基准一致（44 + 12 + 5 + 20 + 1 = 82）。

### 4.4 其他验证

| 检查 | 实际结果 | 退出码 |
|---|---|---|
| `quick_validate.py` × 5 个发布 Skill | 5/5 输出 `Skill is valid!` | 0 |
| `verify_agents.py --static-only --no-write` | 710 项检查：通过 708、失败 0、错误 0、跳过 2；状态 `passed`；`all_required_passed=true` | 0 |
| 补充静态兼容检查（全部 21 Agent） | 21 个 Agent（7/5/9）；21/21 首条规则 `*/* deny`；0 个 legacy `permission`；0 个 Shell allow；18 条 `subagent` 调度引用均存在且同系统；5 个 Skill `name` 与目录名一致；SKILL.md 资源引用无缺失 | 0 |
| Markdown 相对链接检查（排除 `.venv`） | 0 条失效链接 | 0 |
| JavaScript 语法 `node --check` | 17/17 通过（`plugins/**/*.js, *.mjs`） | 0 |
| 文件副作用快照（排除 `.venv`） | 演示后与测试后均无新增/删除/修改文件 | — |

`verify_agents.py` 的 2 项跳过为静态模式下未调用 OpenCode CLI 的 `cli_discovery` 项和 1 项协议文本项；其报告同时记录 3 条既有 P1 风险（`audit-scribe` 可直接编辑审批/裁决记录文件，权限层无法验证人工真实性），属于既有设计限制，不是本次发布引入的 P0 问题。

## 5. OpenCode 只读兼容性检查

- 版本：`opencode v2.5.1`（`opencode --version` 退出码 0）。
- 在独立副本目录执行 `opencode debug agents --standalone`：发现项目全部 21 个 Agent：`review-gen` 7、`gap-analysis` 5、`proposal-gen` 9。
- 通过 `opencode api get "/api/skill?location%5Bdirectory%5D=<项目目录>"` 只读查询：
  - 项目 Skill 恰好 5 个：`social-science-toolkit`、`my-paper-search`、`review-gen`、`gap-analysis`、`skill-creator`，返回路径均位于当前独立副本 `.opencode/skills/`；
  - 另有 3 个内置 Skill（`browser`、`opencode`、`report`）和 27 个来自当前用户环境/全局配置的 Skill；这两类与 5 个项目 Skill 的 ID **无重叠**，不存在“用全局 Skill 掩盖项目 Skill 缺失”的情况；
  - 未使用原项目 `.opencode` 中的 Skill（原项目路径未出现在项目 Skill 结果中）。
- 观察：若 OpenCode 后台服务尚未加载目标位置，首次 API 查询可能返回空 `data`；本次最终记录中，即使先执行了 `opencode debug agents --standalone`，第 1 次 Skill API 查询仍返回 0 条，约 1 秒后第 2 次查询返回 35 条（5 个项目 + 3 个内置 + 27 个全局）。因此首次为空时应稍后重查，或在 OpenCode 中打开目标项目后再确认。
- 本次仅做只读发现与配置检查，**未启动真实模型会话、未发送对话、未调用付费 API 或 MCP 工具**。

## 6. 隐私、敏感信息与版权检查

- 发布目录（250 个文件）全量文本扫描：
  - 未发现私钥、AWS/GitHub/OpenAI 风格密钥、Google API Key、Slack Token、通用长密钥赋值；
  - 未发现非示例真实邮箱、个人用户名路径或原项目绝对路径；
  - 未发现 `.env`、`.venv`、`node_modules`、`__pycache__`、`backups`、`migration-evidence`、内部改进核对文件/交接记录等禁止文件；
  - `.gitignore` 使用通配规则忽略内部改进核对文件（属保护性规则，非发布文件；扫描命中 0 处敏感路径/密钥）。
- 未读取原始 `.env` 或认证文件内容。
- 发布版本未给整个项目指定统一许可证；已保留 `skill-creator/LICENSE.txt`（Apache-2.0 文本）；未确认再分发许可的 `skill-quality-reviewer`、`skill-improver` 源码未纳入，并在 `docs/unpublished-skills.md` 说明安装方法与功能影响。课程衍生基线的来源与版权说明见 `THIRD_PARTY_NOTICES.md`。

## 7. 证据目录清单（公开仓库之外，已脱敏）

本次专用验收证据目录包含：

- `published-file-manifest.json`：发布文件清单（250 个文件，大小与 SHA-256）；
- `install-log.txt`：独立环境 `pip install -r requirements.txt` 日志；
- `test-summary-final.json`：最终独立验收的结构化结果（含全部命令退出码）；
- `logs-final/`：各命令脱敏 stdout/stderr 日志；
- `demo-artifacts-final/`：`offline_demo.py --output-dir` 生成的合成示例输出；
- `opencode-discovery-final.json`、`static-compat-final.json`、`link-check-final.json`：只读发现与结构检查结果；
- `sensitive-scan.json`：发布目录敏感信息扫描结果；
- `release-edit-log.json` / 修复记录：发布副本相对改进版的修复清单；
- `test-summary-pass1.json`、`logs-pass1/`：第一轮独立验收记录（用于回填文档前的预验）。

> 证据目录中的绝对路径（用户名、临时目录）已用占位符替换；日志中不包含密钥或真实模型会话内容。

## 8. 尚未验证或受限项

1. **Git 操作**：验收机未安装 Git，未执行 `git init`、`git status`/`git ls-files` 实际忽略验证或提交；仅在发布目录 `.gitignore` 与文件清单层面人工检查。上传 GitHub 前需安装 Git（见根 README）。
2. **真实外部文献服务**：未联网检索 arXiv/OpenAlex/Crossref/SerpAPI/WoS/AMiner，未访问真实 CNKI；只验证离线演示、本地 mock 页面与公开元数据示例。
3. **真实模型与多 Agent**：未启动真实模型会话、未调用付费 API；21 个 Agent 仅做 YAML/权限/协作引用静态检查与 OpenCode 发现，未验证真实运行时编排、权限拦截或 Zotero/StatsPAI MCP。
4. **DSH 工作台**：未安装/运行 DeepSeek Harness；两个插件只验证 Node.js 离线 demo、测试与语法，未验证 DSH 界面加载、浏览器 E2E 或真实 ResearchRabbit 导出文件联动。
5. **skill-creator 高级分支**：Claude CLI 评测/描述优化、浏览器查看器、完整打包脚本未运行；仅验证 `quick_validate.py` 对发布版 5 个 Skill 的格式检查。
6. **跨平台**：仅 Windows 11 + PowerShell；Linux/macOS 未完整运行。
7. **未发布维护类 Skill**：`skill-quality-reviewer`、`skill-improver` 源码未纳入，相关质量评审/按计划改进流程不在本次验收范围。
