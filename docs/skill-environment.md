# 社科研究AI工具箱环境配置指南

本指南面向下载本仓库后自行配置环境的用户，说明发布版 Skill、Agent 与插件的依赖、外部服务、安装和验证方法。所有命令默认在**项目根目录**（包含 `README.md` 的目录）执行。

本指南只说明环境与依赖，不替代各 Skill 的 `SKILL.md`、人工审批闸口和 `scripts/` 中的实际程序。依赖声明通过检查不等于所有联网/模型功能已经实测；本次独立环境验收的范围与结果见 [验证记录](verification.md) 与根 [README](../README.md)。

## 1. 发布版概览

本仓库实际发布 **5 个 Skill** 与 **21 个 Agent**，另有 **2 个自研/改进 DSH 插件**：

| 类别 | 名称 | 目录 | 主要用途 |
|---|---|---|---|
| 统一入口 | `social-science-toolkit` | `.opencode/skills/social-science-toolkit/` | 科研阶段导航、进度诊断、材料交接检查；不自动执行其他 Skill |
| 科研类 | `my-paper-search` | `.opencode/skills/my-paper-search/` | 七源文献检索、原始响应留存、去重、确认标准后的预筛与 CSV/Markdown/RIS/BibTeX 导出 |
| 科研类 | `review-gen` | `.opencode/skills/review-gen/` | 基于已有文献库的主题综述：提取、大纲、写作、编辑、Word 格式、引用核验与四道人工闸口 |
| 科研类 | `gap-analysis` | `.opencode/skills/gap-analysis/` | 池内四层抽取、池外核验、四维侦察、最小可行研究（MVR）与候选缺口人工裁决 |
| Skill 维护类 | `skill-creator` | `.opencode/skills/skill-creator/` | 创建/改进 Skill、格式验证、打包、评测脚本与说明（Claude CLI 专用评测分支未验证） |
| 未收录源码 | `skill-quality-reviewer`、`skill-improver` | 不在仓库中 | 许可与来源未确认，安装说明见 [unpublished-skills.md](unpublished-skills.md) |
| 自研改进插件 | `dsh-researchrabbit-assistant` | `plugins/dsh-researchrabbit-assistant/` | DSH 文献发现工作台插件；含离线 demo 与测试，不访问未公开 API |
| 自研插件 | `composer-counter` | `plugins/composer-counter/` | DSH 输入框字符计数小插件；含本地模拟测试 |

配套 Agent 位于 `.opencode/agents/`：`review-gen` 7 个、`gap-analysis` 5 个、`proposal-gen` 9 个，共 21 个。`proposal-gen` 是下游 Agent 系统，**不是独立 Skill**。Agent 的文件名、`mode`、`permissions`（OpenCode V2 有序规则数组，默认拒绝）和协作关系详见各系统目录及 `README.md`。

## 2. 环境与版本

| 项目 | 本发布版独立验收环境 | 说明 |
|---|---|---|
| 操作系统 | Windows 11 | 本次在 Windows + PowerShell 验证；Linux/macOS 未完整实测 |
| Python | 3.13.17 | 独立 venv 使用系统 Python 创建，未使用 `--system-site-packages` |
| Node.js | 26.13.0 | 课程推荐 LTS 24.x；本仓库插件无 npm 第三方依赖，Node 内置模块即可运行 demo/test |
| OpenCode CLI | 2.5.1 | 仅用于 Skill/Agent 发现与只读兼容性检查；本次未启动真实模型会话 |
| Git | 本次验收机未安装 | 因此本次未执行 `git init`/Git 索引；不影响文件内容独立运行验收，但上传 GitHub 前需安装 Git（见根 README） |
| 系统浏览器 | Microsoft Edge | 用于 `my-paper-search` 的本地 CNKI mock 浏览器测试；真实 CNKI 需用户本人处理登录与验证码 |

- `requirements.txt` 固定声明：`PyYAML==6.0.4`、`python-docx==1.2.0`、`python-dotenv==1.2.4`、`playwright==1.65.2`、`pypdf==7.2.0`。
- 这些是**直接依赖声明**，不是完整环境 `pip freeze`；传递依赖由 pip 按包元数据解析。
- 不声明未经验证的最低 Python 版本；其他 Python 版本需自行验证。

## 3. 依赖分层

| 层次 | 内容 | 是否写入 `requirements.txt` |
|---|---|---|
| 离线演示必需 | Python 标准库；Node.js 内置模块；仓库内合成题录与示例配置 | 否（无需安装第三方包） |
| 完整 Python 功能 | `PyYAML`、`python-docx`、`python-dotenv`、`playwright`、`pypdf` | 是 |
| Playwright 浏览器 | CNKI 真实流程使用系统 Edge/Chrome，或另行安装 Playwright Chromium | 否（需单独安装浏览器组件） |
| Node.js | 两个插件均无 npm 第三方依赖；`package.json` 中的 `dsh` 字段是宿主兼容声明 | 否（无需 `npm install`） |
| OpenCode | 运行 Skill/Agent、`opencode api get` 只读发现 | 否（系统前置 CLI） |
| DSH 宿主 | 完整使用两个插件的工作台界面时需要 | 否（系统前置，本仓库不打包） |
| 可选 MCP/联网服务 | Zotero 只读 MCP、StatsPAI MCP、arXiv/OpenAlex/Crossref/SerpAPI/WoS/AMiner/CNKI | 否（外部服务，按需配置） |

## 4. Python 虚拟环境

建议为项目单独创建 `.venv`，不要把依赖安装到系统 Python，也不要复用他人的虚拟环境。Windows PowerShell 示例：

```powershell
# 确认系统 Python 为 3.13.x；若 python 不指向 3.13，请用完整路径或 py -3.13
python --version

python -m venv .venv
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -c "import sys; print(sys.executable); print(sys.prefix)"
.\.venv\Scripts\python.exe -m pip --version
```

- 上述 `python -m venv .venv` 默认不启用 `--system-site-packages`。
- 可选核对依赖来源：`.\.venv\Scripts\python.exe -m pip list`。
- 后续命令显式使用虚拟环境解释器（`.\.venv\Scripts\python.exe`），不依赖激活脚本；不要通过添加 `PYTHONPATH` 指向其他项目来“通过”运行。

### 按需启用 UTF-8 模式

Windows 默认代码页可能为 cp936。运行含中文的文件和脚本时，优先使用单次命令参数 `-X utf8`，不改系统设置：

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\skill-creator\scripts\quick_validate.py .opencode\skills\my-paper-search
```

`-B` 用于避免生成 `__pycache__` 字节码缓存。

## 5. 安装 Python 依赖

在项目根目录执行统一安装命令（与根 README 一致）：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

预期 `pip check` 输出 `No broken requirements found.`。

如果只需要某个 Skill，也可以单独安装其目录内的依赖文件（`skill-creator`、`gap-analysis` 均为 `PyYAML==6.0.4`，无版本冲突；`social-science-toolkit` 没有第三方 Python 依赖，因此不设 `requirements.txt`）：

```powershell
.\.venv\Scripts\python.exe -m pip install -r .opencode\skills\my-paper-search\requirements.txt
.\.venv\Scripts\python.exe -m pip install -r .opencode\skills\review-gen\requirements.txt
.\.venv\Scripts\python.exe -m pip install -r .opencode\skills\gap-analysis\requirements.txt
.\.venv\Scripts\python.exe -m pip install -r .opencode\skills\skill-creator\requirements.txt
```

### Playwright 浏览器（CNKI）

Python 包 `playwright` 不包含浏览器可执行文件。`my-paper-search` 的 CNKI 工作流在 Windows 上可优先使用系统 Edge/Chrome（`--browser auto`、`msedge` 或 `chrome`）；找不到系统浏览器时可另行安装 Chromium：

```powershell
.\.venv\Scripts\python.exe -m playwright install chromium
```

浏览器组件属于独立的系统/用户级下载，不是 pip 依赖。CNKI 默认使用可见浏览器；登录、验证码、机构授权或访问限制由用户本人处理，脚本不绕过任何限制。

## 6. Node.js 与 DSH 插件

两个插件均没有 npm 第三方包依赖，**离线 demo/test 不需要 `npm install`，也不需要 DSH 账号或模型密钥**。在项目根目录执行：

```powershell
# 演示（无需密钥）
node plugins\dsh-researchrabbit-assistant\demo\run.mjs

# 测试
node --test plugins\dsh-researchrabbit-assistant\tests\core.test.mjs plugins\dsh-researchrabbit-assistant\tests\portable.test.mjs
node --test plugins\composer-counter\test.mjs
```

或者进入对应插件目录执行 `package.json` 中的脚本（`node --test tests\core.test.mjs tests\portable.test.mjs` 等）。

**完整使用插件工作台**还需要 DeepSeek Harness (DSH) 宿主，兼容声明见各插件 `package.json`：

- `dsh-researchrabbit-assistant`：`engines.dsh >= 0.2.2-rc.3`；默认资料库位于插件内 `demo/`，可用插件配置 `dataRoot` 或环境变量 `RESEARCHRABBIT_DATA_ROOT` 指定自己的同结构资料目录；切换资料库时应同时设置新的 `RESEARCHRABBIT_STATE_DIR`，避免混用状态。
- `composer-counter`：`engines.dsh ^0.3.0-rc.4`（声明兼容 0.3.0-rc.4 及以上，以实际 DSH 版本为准）。

在已安装 DSH 的终端中，可在插件目录执行 `dsh plugin --profile web add "$PWD"` 等命令加载；本次独立验收**未运行 DSH 工作台、浏览器 E2E 或真实模型调用**，只验证离线 demo、Node 测试与语法检查。

## 7. 各检索来源的认证要求

| 来源 | 互联网 | API Key/账号 | 人工登录 | 说明 |
|---|---|---|---|---|
| arXiv | 需要 | 不需要 | 不需要 | 预印本与快速主题检索 |
| OpenAlex | 需要 | 可选 `OPENALEX_API_KEY` | 不需要 | 匿名可用，配额较低；设置 Key 可提高额度 |
| Crossref | 需要 | 不需要；可选 `CROSSREF_MAILTO` | 不需要 | 礼貌池邮箱不是密钥 |
| Google Scholar via SerpAPI | 需要 | 需要 `Serp_API_KEY` 或 `SERPAPI_API_KEY` | 不需要 | 依 SerpAPI 账户计划与配额；可能产生费用 |
| Web of Science | 需要 | 需要 `WOS_API_KEY` | 不需要 | 依订阅/API 计划；免费试用配额有限 |
| AMiner | 需要 | 需要 `AMINER_API_KEY` | 不需要 | 使用免费搜索端点；付费 Pro 端点不在脚本范围内 |
| 知网 CNKI | 需要 | 不需要 API Key | 可能需要登录/验证码/机构授权 | 通过可见浏览器访问；不保证始终可用 |

- 离线演示只读取仓库内合成/演示数据，**不访问以上任何真实来源**。
- 网络不可达、配额耗尽或认证失败时，脚本应按状态如实记录，不能把跳过来源当作成功检索，也不能补造缺失结果。

## 8. API、环境变量与外部服务配置

### 环境变量

`my-paper-search` 的联网脚本会先读取进程环境变量，再读取项目根目录的 `.env` 作为回退（由 `python-dotenv` 解析）。仓库只保留脱敏模板 `.env.example`；**不要提交真实 `.env`**。

| 环境变量 | 用途 | 要求 |
|---|---|---|
| `Serp_API_KEY` / `SERPAPI_API_KEY` | Google Scholar via SerpAPI | scholar 来源二选一 |
| `WOS_API_KEY` | Web of Science | wos 来源需要 |
| `AMINER_API_KEY` | AMiner | aminer 来源需要 |
| `OPENALEX_API_KEY` | OpenAlex | 可选 |
| `CROSSREF_MAILTO` | Crossref 礼貌池邮箱 | 可选 |
| `PAPER_SEARCH_ROOT` | 指定项目根路径 | 可选，不是认证信息 |
| `RESEARCHRABBIT_DATA_ROOT` | 指定 ResearchRabbit 插件只读资料目录 | 可选；不设置则用插件内 `demo/` |
| `RESEARCHRABBIT_STATE_DIR` | 指定插件独立状态目录 | 可选；切换资料库时建议同时设置 |

本地配置 `.env` 的占位变量名见根目录 `.env.example`；不要将真实密钥写入脚本、Markdown、requirements 或提交记录。

### 模型与外部服务

- 在 OpenCode 会话中使用 Skill/Agent 需要用户自行配置 OpenCode 的模型 Provider 和登录/额度；模型认证不属于 Python 依赖，本仓库不给任何具体凭据。
- `skill-creator` 的 `run_eval.py`、`improve_description.py`、`run_loop.py` 通过 `claude -p` 调用 Claude CLI，属于 Claude 专用分支，本机未验证；基础 Skill 编写、格式验证和打包脚本不依赖 Claude CLI 才能使用（打包脚本未实际执行验证）。
- 可选 Zotero 只读 MCP：`review-gen` 的 `researcher`/`reviewer` 与 `gap-analysis` 的 `gap-extractor`/`gap-verifier` 在 Agent 模式中配置了只读工具授权；MCP 服务、Zotero 数据与全文索引需自行准备，连接失败时应如实记录，不能用假数据替代 Zotero 证据。
- `gap-analysis` 的 `gap-verifier` 在 Agent 模式中可选使用 `websearch`/`webfetch`；可用性取决于 OpenCode 搜索 Provider 配置与额度，不要假定任何搜索服务永久免费。
- StatsPAI MCP 等其他服务不在本仓库依赖内，本次未调用。

## 9. Agent 与权限

- 三套 Agent：`review-gen`（7）、`gap-analysis`（5）、`proposal-gen`（9），全部位于 `.opencode/agents/` 下，共 21 个。
- 所有 Agent 使用 OpenCode V2 `permissions` 有序规则数组：首条为 `action: "*"`, `resource: "*"`, `effect: deny` 的默认拒绝，再按职责显式授权。
- 研究类 Agent 不授予 Shell；`workflow.py`、`format_docx.py`、`verify_agents.py` 等由操作者在终端手动运行，而不是由 Agent 自动执行。
- 权限配置通过静态检查不等于运行时已经完整验证；真实多 Agent 编排、工具拦截和权限边界未在本次独立验收中以真实模型实测。

## 10. 安装后验证命令

以下命令在项目根目录执行，均为离线或只读检查（除已安装依赖与联网下载依赖本身），不会发起真实模型任务或真实文献检索。实际结果见 [验证记录](verification.md)。

### 10.1 Python 版本、依赖与 pip check

```powershell
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -X utf8 -c "import yaml, docx, dotenv, playwright, pypdf; print('imports ok')"
.\.venv\Scripts\python.exe -X utf8 -c "from importlib.metadata import version; print({n: version(n) for n in ('PyYAML','python-docx','python-dotenv','playwright','pypdf')})"
.\.venv\Scripts\python.exe -m pip check
```

### 10.2 无密钥离线演示

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\my-paper-search\scripts\offline_demo.py
node plugins\dsh-researchrabbit-assistant\demo\run.mjs
```

预期输出要点：

- `my-paper-search`：原始 7 条 → 去重 6 条；`拟纳入 1`、`拟排除 1`、`待定 4`；CSV、Markdown、RIS、BibTeX 四种导出通过。
- `dsh-researchrabbit-assistant`：2 篇种子题录回读；共 6 条演示记录，文件内重复 1、库中已有 2、疑似重复待核 1、新增候选 2。

### 10.3 Skill 结构与名称检查

```powershell
foreach ($skill in 'social-science-toolkit','my-paper-search','review-gen','gap-analysis','skill-creator') {
  .\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\skill-creator\scripts\quick_validate.py ".opencode\skills\$skill"
}
```

预期每个 Skill 输出 `Skill is valid!`。本仓库发布 5 个 Skill；未发布的 2 个维护类 Skill 不要用此命令检查（源码不存在）。

### 10.4 Agent 静态验证

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .opencode\skills\gap-analysis\scripts\verify_agents.py --static-only --no-write
```

预期退出码为 0，静态检查无失败；`--no-write` 不生成报告文件。若需调用 OpenCode CLI 检查有效权限，可去掉 `--static-only`（仍需本机 `opencode`，本次不作为离线必需步骤）。

### 10.5 OpenCode 只读注册发现（可选）

```powershell
opencode --version
$loc = [uri]::EscapeDataString((Get-Location).Path)
opencode api get "/api/skill?location%5Bdirectory%5D=$loc"
```

在返回 JSON 中确认本仓库的五个 Skill 的 `id` 存在，且路径指向当前项目 `.opencode/skills/`，不是作者机器的旧目录或其他全局目录。仅使用默认 standalone 上下文可能只返回内置 Skill，因此必须显式传入 `location[directory]`；若首次查询返回空 `data`（位置尚未加载），可稍等约 1 秒重查，或先执行 `opencode debug agents --standalone`/在 OpenCode 中打开项目后再确认。本次未启动真实模型会话。

### 10.6 Python 测试

```powershell
# my-paper-search：4 个测试文件（含本地 mock 浏览器测试，只访问本地 HTML fixtures）
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
foreach ($name in 'test_my_cnki_search.py','test_research_workflow.py','test_screening_181.py','test_search_pipeline.py') {
  & $python -X utf8 -B -m unittest discover -s .opencode\skills\my-paper-search\scripts -p $name -v
}

# review-gen：工作流与 Word 格式化
Push-Location .opencode\skills\review-gen\scripts
& $python -X utf8 -B -m unittest -v test_workflow
& $python -X utf8 -B -m unittest -v test_format_docx
Pop-Location

# gap-analysis：工作流
Push-Location .opencode\skills\gap-analysis\scripts
& $python -X utf8 -B -m unittest -v test_workflow
Pop-Location
```

`test_my_cnki_search.py` 使用 Playwright + 本机 Edge 或 Chromium 打开仓库内 `tests/fixtures/mock_cnki/` 的本地页面；不会访问真实知网。若本机没有可用浏览器，该文件可能失败；可先安装系统 Edge/Chrome 或执行 `playwright install chromium`。

### 10.7 Node.js 测试与语法检查

```powershell
node --test plugins\dsh-researchrabbit-assistant\tests\core.test.mjs plugins\dsh-researchrabbit-assistant\tests\portable.test.mjs
node --test plugins\composer-counter\test.mjs

Get-ChildItem plugins -Recurse -File | Where-Object { $_.Extension -in '.js','.mjs' } | ForEach-Object { node --check $_.FullName }
```

## 11. 跨平台兼容性与已知限制

| 主题 | 事实与限制 |
|---|---|
| 操作系统 | 本次仅在 Windows 11 + PowerShell 独立环境验证；Linux/macOS 未完整实测 |
| 编码 | Windows cp936 下读取中文 UTF-8 文件可能报 `UnicodeDecodeError`；使用 `-X utf8` 或当前会话临时设置 `PYTHONUTF8=1`（不要改永久环境变量） |
| 未发布 Skill | `skill-quality-reviewer`、`skill-improver` 源码不在本仓库；其质量评审/按计划改进能力默认不可用，见 [unpublished-skills.md](unpublished-skills.md) |
| skill-creator 高级分支 | Claude CLI 评测、描述优化、子代理循环、浏览器查看器、完整打包未在本次独立验收中实测；查看器依赖外部 CDN |
| 真实检索 | 本次未联网检索真实文献、未调用真实 CNKI；只验证离线演示、本地 mock 与公开元数据示例 |
| 真实模型/多 Agent | 未启动真实模型会话、未调用付费 API、未运行完整多 Agent 协作；Agent 权限与协议只做静态检查 |
| 外部 MCP | 未连接真实 Zotero 或 StatsPAI 服务；可选 MCP 配置按用户实际环境为准 |
| 插件工作台 | 未运行 DSH 工作台浏览器 E2E；离线 demo/test 与 Host 工具模块测试已覆盖纯 Node 部分 |
| 浏览器 | 仅本地测试页面；未访问真实站点；CNKI 真实流程需人工登录/授权 |
| 数据 | 示例全部为合成/演示或公开元数据；不得作为正式研究证据 |

## 12. 常见问题

**ModuleNotFoundError: yaml / docx / dotenv / playwright / pypdf**

- 当前解释器未安装依赖，或没有使用项目 `.venv` 的 Python。执行 `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`，并显式用 `.\.venv\Scripts\python.exe` 运行。

**Playwright 浏览器未安装 / 找不到 Edge**

- 安装系统 Edge/Chrome，或执行 `.\.venv\Scripts\python.exe -m playwright install chromium`；CNKI 登录和验证码仍需人工处理。

**中文 UnicodeDecodeError**

- 使用 `-X utf8 -B` 参数，或仅在当前会话临时设置 `$env:PYTHONUTF8='1'` 并在结束后移除。

**Claude CLI 未安装**

- `skill-creator` 的基础 Skill 编写、`quick_validate.py`、`package_skill.py` 不依赖 Claude CLI；触发评测/描述优化脚本依赖 `claude -p`，本机未验证，不能把未运行写成已通过。

**Zotero MCP 不可用**

- 未启用时，`review-gen` 仍可使用本地 CSV/BIB/RIS 材料，`gap-analysis` 的离线 `workflow.py` 仍可运行；但正式池内抽取/核验不能用假数据替代 Zotero 证据。

**Skill 找不到或加载失败**

- 检查目录是否为 `.opencode/skills/<name>/SKILL.md`（复数 `skills`），frontmatter 是否有 `name` 与 `description`；使用 `opencode api get` 显式传入当前项目目录路径，确认返回的是本项目 Skill 而不是全局/内置清单。

**API 额度或认证失败**

- 核对环境变量名和值（不要把 Key 发到聊天或日志），查看脚本状态与错误输出，区分“未配置”“失败”与“真实零结果”；不要绕过配额或访问限制。

## 13. 验证范围摘要

- 本次独立环境验收：全新 venv 安装 `requirements.txt`、`pip check`、两个无密钥离线演示、Python 离线测试（含本地浏览器 mock）、Node 插件测试与语法检查、5 个 Skill 结构与引用检查、21 个 Agent 的静态权限/协议检查、OpenCode 只读注册发现（若 CLI 可用）。
- 本次未验证：真实 API/CNKI 检索、真实 Zotero/StatsPAI MCP、真实模型会话与多 Agent 协作、DSH 工作台浏览器 E2E、Claude CLI 评测/描述优化、Linux/macOS 完整运行、Git 索引/提交（验收机无 Git）。
- 详细命令、退出码、实际数量与脱敏结果见根 [README](../README.md) 的“测试命令及验证结果”和 [验证记录](verification.md)。
