# OpenCode 版本与权限兼容说明

本文件说明 `gap-analysis` Skill 及其五个 Agent 当前适用的 OpenCode 环境、V2 权限结构、检查方法与已知限制。最后更新：2026-12-30（第 1.4-C 步文档整改）。历史版本记录单独列于第 8 节，不代表当前环境。

## 1. 当前适用环境

| 项目 | 当前实际情况 | 性质 |
|---|---|---|
| OpenCode CLI | `opencode --version` 输出 `opencode v2.5.1` | 本机实测版本 |
| 插件依赖 | `.opencode/package.json` 中 `@opencode-ai/plugin` 为 `1.19.5` | 插件依赖版本，不是 CLI 版本；本次未修改 |
| Python | `.venv` 中 Python 3.13.17 | 本机实测用于操作者离线脚本 |
| Python 依赖 | 标准库 + `PyYAML` 6.0.4；`verify_agents.py` 需要 PyYAML | 本机实测 |
| 五个 Agent | `.opencode/agents/gap-analysis/` 下 5 个 Markdown 文件 | 当前 V2 配置 |
| Skill | `.opencode/skills/gap-analysis/` 及 6 个 references、3 个 scripts | 当前文件 |
| 工作目录 | 项目根下 `gap-analysis/` | 科研产物目录 |

- 本机已按 OpenCode 2.5.1 的 V2 权限结构完成迁移；2.5.1 是本机已验证版本，不是唯一兼容版本，本项目也未另行声明最低版本要求。升级或更换 CLI 后须重新检查。
- 五个 Agent 的源声明均为 V2 `permissions` 有序数组，不含 V1 的 `permission`、`bash`、`task`。
- 本节及后续“通过/验证”均指 CLI 配置解析与静态规则模拟；真实模型、子Agent调用、运行时工具拦截和 Skill 运行时加载尚未验证（见第 7 节）。

## 2. OpenCode 2.5.1 兼容性说明

1. `opencode debug agents --standalone` 可正常返回 JSON 数组，当前共解析到 29 个 Agent，其中包含 `gap-analysis` 五个核心 Agent（1 个 primary、4 个 subagent），ID 无冲突。
2. 五个 Agent 的有效权限均由 `permissions` 数组表达，字段为字符串 `action`、`resource`、`effect`；有效规则中无 `bash`、`task` 动作，无 `execute` 或通配 Zotero 放行。
3. 首条规则 `{action: "*", resource: "*", effect: deny}` 覆盖内置默认允许；后续按职责逐项授权，最后匹配规则生效。静态模拟确认默认拒绝、通配与路径归一化行为符合预期。
4. 当前 `opencode debug` 子命令为 `agents`、`config`、`heap-dump`、`paths`；未发现独立的 Skill 检查子命令。CLI 顶层帮助中也没有旧的 `opencode agent list` 命令（见第 5 节）。
5. 当前迁移只改变权限结构，不改变五个 Agent 的职责、科研协议与正文纪律；原有 16 项离线科研工作流回归测试通过，但这不等于运行时权限验证。

## 3. V1 到 V2 主要变化

| 维度 | V1（历史，仅迁移对照） | V2（当前实际使用） |
|---|---|---|
| 顶层字段 | `permission` 映射 | `permissions` 有序规则数组 |
| 规则表达 | 工具/动作键下的模式映射（`permission` / `pattern` / `action` 层级，值可为 `allow`/`ask`/`deny`） | 每项为 `{ action, resource, effect }` 对象 |
| Shell 动作 | `bash` | `shell` |
| 子Agent动作 | `task` | `subagent` |
| 匹配语义 | 按工具键与模式匹配（旧版规则） | 有序数组，最后匹配规则生效；资源支持 `*`/`?` 通配与路径归一化（静态模拟已验证） |
| 默认策略 | 依赖默认配置或显式映射 | 首条 `*/* deny`，再按职责 allow；未匹配项保持拒绝 |

历史 V1 示例（**仅作历史迁移对照，不是当前推荐配置，不要写入当前 Agent**）：

```yaml
permission:
  "*": deny
  read:
    "*": allow
    "*.env": deny
  edit:
    "*": deny
  bash:
    "*": deny
  task:
    "*": deny
    "gap-analysis/gap-verifier": allow
```

当前 V2 示例（取自本机实际使用的语法，示例节选）：

```yaml
permissions:
  - action: "*"
    resource: "*"
    effect: deny
  - action: read
    resource: "review/**"
    effect: allow
  - action: subagent
    resource: "*"
    effect: deny
  - action: subagent
    resource: "gap-analysis/gap-verifier"
    effect: allow
  - action: shell
    resource: "*"
    effect: deny
```

- 当前 V2 配置不与 V1 字段混用；`permission`、`bash`、`task` 只出现在历史备份对照与本文件的迁移说明中。
- 全部五个 Agent 的规则基础结构一致，差异仅在职责授权（联网、Zotero、写入、子Agent等，见第 4 节）。

## 4. 当前 Agent 权限结构

以下为当前 Agent 源文件与 `opencode debug agents --standalone` 解析规则经静态核对后的结果；写权限与可调用关系为 CLI 权限机制约束，其余正文要求属于提示词纪律。

| Agent | 模式 | 主要读取 | 文件写入 | 联网 | Zotero | 子Agent调用 | 其他限制 |
|---|---|---|---|---|---|---|---|
| `gap-analysis/orchestrator` | primary | `review/**`、`gap-analysis/**`、`.opencode/skills/gap-analysis/**`、`AGENTS.md` | 拒绝 | 拒绝 | 拒绝 | 仅允许 `gap-analysis/gap-extractor`、`gap-verifier`、`gap-scout`、`audit-scribe`；拒绝通配与自身 | `glob`/`grep`/`question`/`skill: gap-analysis` 允许；无 `list`；Shell/外部目录/敏感路径拒绝 |
| `gap-analysis/gap-extractor` | subagent | 同上 | 拒绝 | 拒绝 | 10 个只读工具 | 拒绝 | `glob`/`grep`/`skill: gap-analysis` 允许；Shell/外部目录/敏感路径拒绝 |
| `gap-analysis/gap-verifier` | subagent | 同上 | 拒绝 | `websearch`、`webfetch` 允许 | 10 个只读工具 | 拒绝 | `glob`/`grep`/`skill: gap-analysis` 允许；Shell/外部目录/敏感路径拒绝 |
| `gap-analysis/gap-scout` | subagent | 同上 | 拒绝 | 拒绝 | 拒绝 | 拒绝 | `glob`/`grep`/`skill: gap-analysis` 允许；Shell/外部目录/敏感路径拒绝 |
| `gap-analysis/audit-scribe` | subagent | 同上 | 仅 `gap-analysis/**` | 拒绝 | 拒绝 | 拒绝 | `glob`/`grep`/`skill: gap-analysis` 允许；Shell/外部目录/敏感路径拒绝 |

- 所有角色均显式拒绝 `.env*`、凭据、密钥、`backups/**`、`.opencode/backup/**`、浏览器缓存与外部目录；未授权 MCP 工具由默认拒绝覆盖。
- 子Agent调用范围：orchestrator 可调用本组 4 个子Agent，且不能调用自身、其他系统 Agent 或内置 Agent；四个子Agent不能再调度任何 Agent。5×5 内部组合中仅 4 项允许，其余全部拒绝（静态模拟）。
- Zotero 只读白名单共 10 个工具：`zotero_zotero_search_items`、`zotero_zotero_advanced_search`、`zotero_zotero_semantic_search`、`zotero_zotero_get_item_metadata`、`zotero_zotero_get_item_fulltext`、`zotero_zotero_get_item_children`、`zotero_zotero_get_notes`、`zotero_zotero_get_annotations`、`zotero_zotero_get_collections`、`zotero_zotero_get_collection_items`；不存在写入、删除、附件、索引更新、切换库或 SQLite 直改授权。
- 提示词层面的“只编排不生成”“只返回结果不落盘”“不虚构文献/锚点”“不代替用户裁决”等要求是角色纪律，不等于 CLI 权限；工具权限也不能代替人工锚点审查与科研判断。

## 5. Agent 发现与配置检查方法

在项目根目录可执行以下已核实的本地 CLI 命令（不调用模型、不联网）：

| 目的 | 命令 | 说明 |
|---|---|---|
| 查看 CLI 版本 | `opencode --version` | 当前输出 `opencode v2.5.1` |
| 查看 Agent 有效配置 | `opencode debug agents --standalone` | 返回 JSON 数组，含各 Agent 的 `id`、`mode`、`description`、有效 `permissions` |
| 查看配置来源 | `opencode debug config --standalone` | 返回加载的全局/项目配置来源（用于检查是否存在额外配置或 MCP 声明） |

- `opencode debug agents --standalone` 使用私有服务器，不依赖后台服务；输出可保存为 JSON，供离线验证程序复用。
- **`opencode agent list` 在当前 2.5.1 中不可用**：顶层帮助没有 `agent` 子命令；不要再将其作为当前 Agent 检查命令。
- **Skill 检查方法**：当前 `opencode debug` 只有 `agents`、`config`、`heap-dump`、`paths`，没有独立 Skill 列表/检查子命令。当前可行的核查方式为：①检查 `.opencode/skills/<name>/SKILL.md` 及引用的 `references/`、`scripts/` 文件是否存在、frontmatter 是否可解析；②用 `opencode debug agents --standalone` 核对各 Agent 的 `skill` 权限是否仅允许目标 Skill；③检查 Agent 是否被允许读取目标 Skill 目录。Skill 运行时实际加载尚未验证。
- 不得虚构未在 `opencode --help` / `opencode debug --help` 中出现的子命令。

## 6. 权限验证方法（`scripts/verify_agents.py`）

### 6.1 用途与依赖

`verify_agents.py` 用于检查 `gap-analysis` 五个 Agent 的 V2 权限、角色模式、调度隔离、文件边界、Zotero 只读白名单、Shell/联网/敏感路径保护及科研协议文本一致性，并输出 JSON/Markdown 报告。程序只读取本地配置与 CLI JSON，不调用模型、不启动子Agent、不联网、不访问 Zotero 数据库、不修改 Agent 或科研材料。

- Python 依赖：Python 3（本机实测 3.13.17）与 `PyYAML`（本机 6.0.4），其余为标准库。
- 运行入口（项目根目录，使用项目虚拟环境 Python；Linux/macOS 将解释器替换为 `.venv/bin/python`，该命令仅为跨平台示例，未在 Linux/macOS 实跑）：

```bash
python .opencode/skills/gap-analysis/scripts/verify_agents.py --no-write
```

### 6.2 参数与模式

以下参数均已由 `--help` 与实际源码核实：

| 参数 | 作用 |
|---|---|
| 默认（不带模式参数） | 实时调用 `opencode debug agents --standalone` 获取有效配置，并用 `opencode --version` 读取版本 |
| `--static-only` | 只检查 Agent 源 frontmatter/YAML、角色模式、V2 声明与协议文本，不调用 CLI；报告中 CLI 发现标记为跳过 |
| `--agents-json <文件>` | 离线读取已保存的 `opencode debug agents --standalone` JSON，不调用 CLI；非法/空/缺字段配置按退出码 2 或 1 失败 |
| `--project-root <目录>` | 指定项目根目录；省略时按脚本位置自动定位 |
| `--output-dir <目录>` | 自定义报告输出目录；默认 `<project-root>/agent-verification-output/`；已有同名报告自动追加时间戳，不覆盖旧报告；与 `--no-write` 冲突 |
| `--no-write` | 只向终端输出完整 JSON 摘要，不写任何报告文件 |
| `--run-tests` | 显式请求时用 unittest discovery 动态运行同目录 `test_workflow.py`；未指定时报告 `not_run`，不计为通过；发现 0 项测试视为失败 |
| `--compare-backup <目录>` | 可选，只读对照历史备份目录的 manifest/哈希，兼容 V1 `permission` 与 V2 `permissions`；缺失不崩溃，记为跳过 |
| `--opencode-bin <路径>` | 可选，显式指定 OpenCode 可执行文件 |
| `--cli-timeout <秒>` | CLI 调用超时，默认 30 秒 |

- 参数冲突（如 `--static-only` 与 `--agents-json` 同时使用、`--no-write` 与 `--output-dir` 同时使用）输出 argparse 错误并以退出码 2 退出。
- 离线 JSON 示例：先保存 `opencode debug agents --standalone` 的输出为 JSON 文件，再执行 `verify_agents.py --agents-json <文件> --no-write`。
- 静态/回归示例：`verify_agents.py --static-only --run-tests --no-write`。

### 6.3 退出状态与结果解释

| 退出码 | 含义 |
|---:|---|
| 0 | 当前选定模式下全部必要检查通过；按设计跳过的项（如静态模式 CLI 发现、备份缺失、旧 QA 短语）不阻塞，但不计为通过 |
| 1 | 角色、模式、权限、协议或回归校验存在失败项 |
| 2 | 参数错误/冲突、项目根或输出目录错误、CLI 不可用/超时/非零退出、JSON 非法或有效配置结构/effect 解析错误、报告写入失败 |

- 报告中的权限结论均为**静态规则模拟**（最后匹配规则、通配、路径归一化、Windows 大小写不敏感等），不是运行时安全证明；`ask` 不等同于 allow，未匹配/缺失 Agent/非法规则与 deny 严格区分。
- 程序会在报告中记录 `known_risks`：audit-scribe 可直接编辑 `gap-analysis/state.json`、`gap-analysis/memory/decisions.md`、`gap-analysis/memory/gap-decisions.json`，属尚未消除的 P1 审批完整性风险。

## 7. 当前已知限制

1. **静态验证不能代替运行时验证**：当前所有权限结论来自 CLI 解析、源文件检查与规则模拟；真实模型、子Agent调用、edit/read/shell/联网/Zotero 工具的实际拦截尚未测试，E 级运行时验收未完成。
2. **审批记录直改风险（P1）**：audit-scribe 的写白名单覆盖 `gap-analysis/state.json`、`memory/decisions.md`、`memory/gap-decisions.json`、`audit/**` 与绑定产物；`workflow.py` 能发现绑定产物变化导致批准失效，但无法验证 `state.json` 自身是否由真实用户裁决生成。当前依赖提示词、操作者运行脚本与人工差异复核，本次未修改 Agent 权限。
3. **MCP 工具权限尚需运行时验证**：Zotero 只读白名单依据本机配置与工具名静态核对，未实际启动 MCP、未访问 Zotero 数据库；`allow` 不保证服务、索引、网络或模型额度可用。其他 MCP（如 `docs-langchain`、`reference-langchain`、`statspai`）配置存在但未被五个核心 Agent 授权。
4. **`glob`/`grep` 与 `read` 的实际边界未验证**：静态模拟不能确认运行时是否按 `read` 规则过滤 `grep`/`glob` 命中内容；`grep` 的 resource 是正则、`glob` 是模式而非路径，存在敏感内容被间接暴露的理论风险。`gap-analysis/orchestrator` 无 `list` 权限；`list` 动作虽未列入 V2 动作文档表，但在 2.5.1 中对 review-gen 仍可解析。
5. **audit-scribe 写范围较宽**：`gap-analysis/**` 会放行未来出现在工作目录的任意 Python 等文件（当前工作目录无脚本，脚本在 Skill 目录受保护）；后续可显式拒绝 `gap-analysis/**/*.py`。
6. **W4 新版真实配对实验未完成**：W4 权限实验程序的 V2 兼容整改与离线测试已完成，但真实配对实验当前暂缓，原始复现输入存在 `review/30-notes/R15.md` 缺失等问题；不得将暂缓的实验写成已完成或已验证运行时权限。
7. **Skill 运行时与多Agent编排未验证**：Skill 文件、引用资源与 Agent 的 `skill` 权限已静态核对，但 OpenCode 2.5.1 下 Skill 实际注入、真实多Agent会话协作与子Agent调用链尚未实测。
8. **离线测试边界**：原有 16 项科研工作流 unittest 覆盖人工闸口、哈希绑定、引用白名单与 Word 格式脚本逻辑，不覆盖 Agent 运行时权限、MCP/Skill 加载或真实模型行为。

## 8. 历史版本核查记录

### 2026-12-08：OpenCode 1.19.5 / V1 环境核查（历史）

- 当时本机 `opencode --version` 为 `1.19.5`；五个角色使用 V1 frontmatter：`permission` 映射、`bash` 命令、`task` 子代理，Markdown 正文为 system prompt，角色 ID 来自嵌套路径。
- 当时的结论是：V1 语法可被当时的本机解析，不能直接粘贴 V2 `permissions` 数组。该结论**仅适用于当时的 1.19.5/V1 环境**，不适用于当前 2.5.1/V2 环境。
- 该阶段的历史收紧内容保留为迁移背景：orchestrator 默认 deny 并只调用本组子Agent；extractor 无联网、仅只读 Zotero；verifier 显式允许 `websearch`/`webfetch` 与只读 Zotero；scout 不联网；scribe 仅写 `gap-analysis/**`，取消宽泛 shell 例外。
- 历史文件中“scribe 包括本工作区绝对路径写例外”的说明已不再作为当前配置依据；当前 Agent 已迁移为项目相对路径 `gap-analysis/**`，本文件不再写死个人或本机绝对路径。
- 历史上的 `opencode agent list` 等旧检查方式不再作为当前操作说明；当前命令见第 5 节。历史阶段测试结果未被改写为 2.5.1 的新测试结果。

### 2026-12-30：OpenCode 2.5.1 / V2 迁移与验证（当前）

- CLI `opencode v2.5.1`；`@opencode-ai/plugin` 依赖仍为 `1.19.5`（未修改，与 CLI 版本分开记录）。
- 21 个核心 Agent 完成 V2 权限迁移；gap-analysis 五个 Agent 在 1.4-A 阶段经 `verify_agents.py` 的实时 CLI、静态源与离线 JSON 模式验证通过（静态规则模拟），历史备份只读对照可识别 V1 结构。
- 第 1.4-B 阶段完成 W4 程序 V2 兼容整改与离线测试；真实配对实验暂缓。第 1.4-C 阶段仅更新文档，不重新运行真实模型实验。

## 9. 后续维护注意事项

1. 升级 OpenCode CLI 或变更插件依赖后，重新执行 `opencode --version`、`opencode debug agents --standalone`、`opencode debug config --standalone` 与 `verify_agents.py --no-write`，并复核 V2 动作名（尤其是 `list` 等未在文档动作表列出的动作）。
2. 不将 V1 `permission`/`bash`/`task` 与 V2 `permissions` 混用；历史示例只用于迁移对照，不复制到当前 Agent。
3. 修改 Agent 或权限配置不应随文档整改一并进行；如后续加固 audit-scribe 审批记录直改风险，须单独授权、备份并重新做静态与运行时验证。
4. 公开文档与 Skill 使用项目相对路径，不写入个人姓名、学号、私人目录、API Key 或真实认证信息；本机路径差异应在部署时说明。
5. 证据与历史记录按阶段放入独立目录，不覆盖已有备份与历史证据；不得修改历史测试结果、日期或版本号。
6. 任何“已验证”表述须区分：已实现、静态配置验证、实际运行验证、尚未验证、历史版本功能与后续计划；运行时权限未验证前不得将静态通过写成运行时安全保证。
