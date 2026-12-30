# ResearchRabbit 文献发现助手（dsh-researchrabbit-assistant）

> 个人开发的 ResearchRabbit 辅助工具，通过标准文献文件进行数据交换。
> 不是 ResearchRabbit 官方插件；不调用未公开 API，不读取 Cookie、账号、密码或 API Key，不绕过登录/会员限制。

- 中文名称：ResearchRabbit 文献发现助手
- 英文名称：ResearchRabbit Assistant
- 插件包名：`dsh-researchrabbit-assistant`
- 基于课程版本 1.0.0 的可迁移改进副本。

## 离线快速验证

在本插件目录运行以下命令。无需 DSH 账号、密钥或 npm 安装，已在 Node.js 26 测试。

~~~sh
node demo/run.mjs
node --test tests/core.test.mjs tests/portable.test.mjs
~~~

演示会生成本地测试记录，执行种子 BibTeX 回读和去重。6 条记录中有 1 条内部重复、2 条已有、1 条疑似重复和 2 条新候选。4 条示例题录中 2 条附带演示登记，未提供全文。规模测试另补 450 条合成记录，以保留原有 454 条规模的回归检查。所有演示均不代表平台真实推荐。

## 功能概述

在 dsh 侧边栏新增「文献发现」入口，打开中文科研工作台：

1. **01 种子文献**：从已有 候选、RAG 注册表、自定义录入中选种子；年份/语言/研究方向筛选、全选当前结果、清空选择、保存/载入种子组合、恢复 R12/R13 示例种子、复制 DOI、导出标准 BibTeX。
2. **02 文献发现**：ResearchRabbit 五步工作流（选择种子 → 导出 BibTeX → 新标签页打开官网 → 官网探索 → 导回推荐文献），含 9 步中文提示、中英文术语解释、4 个研究探索问题。
3. **03 去重与筛选**：支持 CSV / BibTeX / RIS 文件选择与拖拽导入；UTF-8/BOM、逗号、双引号、多行摘要、CSV 字段映射与导入前预览；三层去重（文件内部 → 已有候选 → RAG 注册表，并与此前插件导入候选比较）；独立标记文件内部重复/已有文献/疑似重复/全新候选与 RAG 状态；独立 RR001、RR002… 临时编号；详情、人工精读/RAG 候选标记、证据等级、AI 分析对象勾选。
4. **AI 辅助分析**：基于真实已选记录生成并尝试复制提示词，粘贴到 dsh 对话框后由现有对话模型调用 `rr_*` Host 工具读取真实元数据；严格区分证据等级，不把未选论文发送给模型。
5. **04 导出结果**：全部新导入（唯一记录）、新增候选、疑似重复、推荐精读、RAG 候选清单、Zotero 可用 BibTeX/RIS、发现与去重统计 Markdown、状态备份、本地课堂测试 CSV。CSV 防公式注入，RAG 仅生成候选清单不写向量库。
6. **05 使用说明**：使用流程、工具说明、安全边界、联网/本地两种演示模式、数据管理与重置按钮。

## Host 工具（模型可调用）

- `rr_get_seeds`
- `rr_get_library_stats`
- `rr_get_candidates`
- `rr_get_paper_details`
- `rr_get_dedup_results`
- `rr_get_research_context`

所有工具只读插件独立状态与固定白名单研究资料，不接受任意本地路径。默认资料库位于插件内 `demo/`（`papers_unique.csv`、`registry.json`、`seeds.bib`）；可通过插件配置 `dataRoot` 或环境变量 `RESEARCHRABBIT_DATA_ROOT` 指向自己的同结构资料目录。旧课程目录结构（`lesson2/`、`lesson3/` 等）仅作为兼容选项，不是运行必需。

## 目录结构

```
dsh-researchrabbit-assistant/
├─ package.json / cordis.patch.yml / icon.svg / locale/
├─ lib/
│  ├─ index.js              Host 插件入口：注册 6 个工具 + 4 条同源 HTTP 路由
│  ├─ service.js            Host 服务编排 + 工具查询 + 渲染
│  ├─ library.js            固定白名单只读资料加载
│  ├─ store.js              独立状态持久化（$DSH_HOME/data/dsh-researchrabbit-assistant/state.json）
│  ├─ dedup.js              CSV/BibTeX/RIS 解析、规范化、去重匹配
│  ├─ export.js             导出与 AI 提示词生成
│  ├─ tools.js              6 个 rr_* Host 工具定义
│  ├─ research-context.js   课题上下文（Q1/Q2、Y1–Y3、方向 A/B、证据规则）
│  └─ client.js             Client-UI 完整工作台（React 由 dsh 运行时注入）
└─ tests/                   自动化与真实浏览器 E2E 脚本、明确标识的本地测试夹具
```

## 可选的 DSH 工作台

使用已装好 DSH 的终端，在本插件目录中执行。先为演示选择独立的 DSH 配置目录，避免与日常配置混用。

~~~powershell
dsh plugin --profile web add "$PWD"
dsh --profile web --dump-config | Select-String "researchrabbit"
dsh web
~~~

打开终端打印的本机地址，进入「文献发现」。默认从插件内 demo 目录读取题录。可通过插件配置 dataRoot 或进程环境变量 RESEARCHRABBIT_DATA_ROOT 指定资料库目录，文件名和格式参照 demo 中的 papers_unique.csv、registry.json 和可选的 seeds.bib。仍支持原课程目录结构。指定了无效目录时会明确报错。切换资料库请同时设置新的 RESEARCHRABBIT_STATE_DIR，避免混用已保存状态。

浏览器端到端测试不属于上述离线测试。需安装 Playwright、Edge、DSH，并设置 RR_TEST_DSH_HOME 指向单独安装了此插件的测试配置目录。测试会启动本机服务并保存截图到 tests/e2e-output，请勿提交该目录。浏览器工作台、在线联动和模型调用尚待实测。

## 数据与安全边界

- 只读题录，默认示例库使用独立的演示状态目录。

- 独立写入：DSH 数据目录中的 dsh-researchrabbit-assistant/state.json。演示模式默认使用 dsh-researchrabbit-assistant-demo，也可以显式指定 RESEARCHRABBIT_STATE_DIR。
- 不修改 候选主表、RAG 向量数据库、原始论文、文献编号、My-Paper-Search 原始文件或其它插件。
- 不把本地文献数据库上传外部服务器；不保存 ResearchRabbit 登录凭据；不读取或输出真实 API Key。
- AI 分析依赖 dsh 已配置的对话模型；未连接模型时，种子管理、导入、去重、导出等基础功能均可正常使用。

## 已知局限

- 未确认存在 ResearchRabbit 官方公开 API，本插件采用标准文献文件交换；网页采用新标签页打开，不做 iframe 嵌入绕过。
- 真实 ResearchRabbit 导出文件联动需用户本人登录 ResearchRabbit 后验证；当前自动化验收使用明确标识的本地功能测试夹具（`LOCAL_FUNCTIONAL_TEST_FIXTURE`）。
- 本机 dsh 尚未登录模型/配置 API Key，因此真实对话模型自动调用 `rr_*` 工具并生成分析回答的测试待用户完成；Host 工具已注册并通过直调验证。
- 未实现 P2 的引用网络可视化、多研究主题切换、网页嵌入等；研究重点放在稳定完成真实科研工作流。
