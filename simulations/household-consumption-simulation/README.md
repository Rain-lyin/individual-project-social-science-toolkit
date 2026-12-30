# 居民收入增长与家庭消费结构升级的多智能体仿真



**Household Income Growth and Consumption Structure Upgrading: An Agent-Based Simulation**



面向社会科学研究的可复现仿真项目：使用 **Mesa 3 + networkx** 构建 100 个异质性家庭 Agent 与一个小世界社会网络，使用 **Streamlit** 提供参数配置和研究仪表盘，围绕“收入增长如何影响家庭消费结构升级”和“低收入家庭收入补贴的模型内效果”开展基准、A/B 对照、参数敏感性、固定 seed 复现与多 seed 稳健性实验。



> **数据性质声明**：本项目使用**合成家庭 Agent 与仿真数据**，不是 CFPS、CHFS、CSS 或任何真实调查数据；图表与结论仅代表模型内计算结果，不构成真实总体推断、因果识别或政策建议。模型不调用任何真实 LLM、付费 API 或真实文献数据库。



---



## 1. 项目简介



- 研究主题：**居民收入增长对家庭消费结构升级的影响——基于多智能体的仿真研究**。

- 对应教师 Lesson8 仿真主作业：选题二（自由）“迁移到自己的课题”；实现 **路线 A（必做，Mesa + networkx + 规则 + 指标 + 逐轮留痕）+ 路线 B（Streamlit 配置台）**。

- 路线 C（LangGraph 心智图 + 真实 LLM）为选做方向；本项目不调用真实收费模型 API，因此不实现路线 C。

- 关键特点：规则透明、经济约束严格、同伴互动同步更新、A/B 初始状态与政策前轨迹完全一致、固定 seed 可逐项复现、10 个随机种子配对稳健性、7 张 300dpi 中文字图、完整 `run.json` 留痕。



---



## 2. 研究问题



与前期综述/开题中的 Q1（收入与消费结构升级关系因测度口径不同而不同）、Q2（医疗与居住归类影响估计结果）及缺口 G02/G03 相衔接，本项目将其转化为可运行的仿真问题：



1. **基座层**：在基本需求约束、收入异质性与同伴消费示范条件下，收入增长如何影响家庭消费结构升级？不同收入组的路径差异如何？

2. **干预层**：对低收入家庭自第 5 轮起按初始收入 10% 发放补贴，能否改善其消费结构升级？全样本与各收入组差异如何？

3. **测量探索**：主升级指数“（发展型+享受型）/ 总消费”与两个简化模拟口径（1−模拟恩格尔系数、模拟教育文化娱乐占比）呈现的水平和变化有何不同？该部分只做模型内描述性对照，不检验真实统计口径或前期实证假设 H1.5/H2.4。



---



## 3. 仿真机制



### 3.1 家庭 Agent



- 默认 **100 个家庭**，按初始收入固定分三组：低收入 30、中等收入 40、高收入 30。

- 初始收入区间：低 [3000, 5000]、中 [5000, 10000]、高 [10000, 20000]（元/期）。

- 家庭异质性：家庭规模（1–5 人）、MPC（组基准低 0.95 / 中 0.88 / 高 0.78，带个体噪声）、发展型偏好（低 0.55 / 中 0.58 / 高 0.60，带噪声）、基本需求（900 × 家庭规模 × 组别系数）、同伴易感性（0.6–1.4）。

- 完整属性表见 `DESIGN.md` 第 4 节。



### 3.2 每轮规则（同步）



1. 市场收入按每轮增长率 0.8% 增长，并乘以同 seed 下相同的外生乘性冲击（σ=0.01）。

2. 干预开启且轮次 ≥ 5 且为低收入组：补贴 = 初始收入 × 10%；其他家庭补贴为 0。

3. 从**上一轮快照**读取邻居平均升级指数与邻居发展型占比；无邻居时同伴权重为 0。

4. 计算有效 APC 与有效发展偏好：

   - `effective_apc = clip(mpc + w × 0.5 × (邻居平均升级指数 − 自身上一轮升级指数), 0.05, 0.99)`

   - `effective_preference = clip((1−w)×自身偏好 + w×邻居发展占比, 0.10, 0.90)`

   - `w = min(0.9, 同伴影响强度 × peer_influence)`

5. 消费预算：`B = min(收入, max(收入×有效APC, min(收入, 基本需求)))`。

6. 先满足基本需求（生存型）；剩余预算按有效偏好分配发展型/享受型；收入不足基本需求时全部用于生存型，发展与享受为 0。

7. 总消费 ≤ 当前收入，储蓄 = 收入 − 总消费 ≥ 0；总消费 = 三类消费之和；消费占比之和为 1（总消费为 0 时按 0 处理）。

8. 主升级指数：`(发展型 + 享受型) / 总消费`；同时记录总支出加权版本和两个简化模拟口径。

9. 全部 Agent 计算完毕后统一写回，记录本轮轨迹与指标。



### 3.3 网络



- Watts–Strogatz 小世界网络：`n=100, k=4, p=0.3, seed=42`，连通；200 条边、平均度 4.0。

- 记录跨收入组边比例 `cross_income_group_edge_ratio = 0.645` 作为结构暴露指标；同伴影响强度作为可调结构/机制参数用于敏感性实验。

- 可视化布局使用 `spring_layout(seed=42)`，不参与模型更新。



### 3.4 指标



- **主指标**：家庭平均消费结构升级指数（每个家庭等权，0–1）。

- **总支出加权升级指数**：`(Σ发展 + Σ享受) / Σ总消费`（与家庭平均不同，CSV 同时报告）。

- 其他：家庭平均收入、平均总消费、平均储蓄率、生存型/发展型/享受型总支出占比、分收入组指标、补贴指标（全样本 100 户户均补贴、全样本补贴总额、各收入组户均补贴，尤其是低收入组 30 户受补贴户均）、基本需求满足率、模拟 1−恩格尔系数、模拟教育文化娱乐占比。

- 注意区分“百分点（pp）”与“相对百分比（%）”；例如 0.5968→0.6087 为 +0.0118（+1.18 个百分点），相对变化约 +1.98%。



---



## 4. 目录结构



```text

household-consumption-simulation/

├── DESIGN.md                    # 仿真系统设计（研究问题、Agent、网络、规则、实验、指标、复现、假设与局限）

├── README.md                    # 本文件

├── requirements.txt             # 直接依赖（固定版本）

├── .gitignore                   # 忽略 .venv、缓存等；保留 outputs 交付结果

├── run_simulation.py            # 运行单次仿真并保存完整 run.json/CSV

├── run_experiments.py           # 一键运行基准、A/B、敏感性、复现、多 seed 与图表

├── app.py                       # Streamlit 交互配置台（路线 B）

├── configs/

│   ├── baseline.json            # 基准配置（100 家庭、30 轮、seed=42）

│   ├── intervention.json        # 低收入补贴干预配置（继承 baseline）

│   └── sensitivity.json         # 同伴影响强度敏感性配置

├── src/

│   ├── __init__.py

│   ├── config.py                # 配置继承合并与严格参数校验

│   ├── agents.py                # HouseholdAgent 定义与记录字段

│   ├── network.py               # 小世界/随机/无标度网络生成与统计

│   ├── model.py                 # Mesa 世界层：预算约束、消费分配、同步同伴更新

│   ├── metrics.py               # 宏观/分组/模拟口径指标

│   ├── experiment.py            # 运行工件、A/B、敏感性、复现、多 seed、总览

│   └── visualization.py         # 7 张图（中文字体自适应、300dpi）

├── tests/                       # 29 项 pytest 自动化测试（模型/实验/可视化/Streamlit；含补贴口径回归）

├── examples/

│   └── minimal_run.py           # 最小示例：10 个家庭 × 3 轮，纯内存运行

├── docs/

│   ├── experiment-report.md     # 中文实验报告（引用真实 output 数据）

│   └── reflection.md            # 教师主作业 6 道反思题的技术性回答（公开版；个人未确认部分不公开）

└── outputs/                     # 已由真实运行生成的正式结果

    ├── baseline/                # run.json、agent_trajectories.csv、round_metrics.csv 等

    ├── intervention/            # 补贴干预运行工件

    ├── sensitivity/             # 4 个同伴强度设置的结果与各自运行工件

    ├── comparison/              # experiment_comparison.csv、comparison_summary.json

    ├── figures/                 # 7 张 PNG 与 figure_manifest.json

    ├── reproducibility_check.json

    ├── multi_seed_results.csv / multi_seed_summary.json

    └── experiment_summary.json

```



---



## 5. 环境与安装



### 5.1 已验证环境



| 项目 | 版本 |

|---|---|

| 操作系统 | Windows 11 |

| Python | 3.13.17（其他版本未完整验证） |

| Mesa | 3.5.5 |

| networkx | 3.7 |

| numpy | 2.6.0 |

| pandas | 3.1.2 |

| matplotlib | 3.11.2 |

| Streamlit | 1.69.0 |

| pytest | 9.2.0 |



依赖声明见 `requirements.txt`（仅 7 个直接依赖，固定版本；不是完整环境 `pip freeze`；传递依赖由 pip 解析）。



### 5.2 安装命令（项目根目录，PowerShell）



```powershell

python --version

python -m venv .venv

.\.venv\Scripts\python.exe --version

.\.venv\Scripts\python.exe -m pip install -r requirements.txt

.\.venv\Scripts\python.exe -m pip check

```



- 预期 `pip check` 输出 `No broken requirements found.`。

- 无需 `.env`、API Key、LLM 账号、Zotero 或 StatsPAI；安装公开 PyPI 依赖即可（不关闭 SSL 校验）。

- 若系统中 `python` 不是 3.13，请用完整路径或 `py -3.13` 创建 venv。



---



## 6. 快速开始与运行命令



> `outputs/` 已包含本次真实验收结果（基准、干预、敏感性、复现、多 seed、图表）。重新运行时程序默认**拒绝覆盖已有非空输出目录**；请使用新的输出目录，或显式加 `--overwrite`。



### 6.1 最小可运行示例（10 家庭 × 3 轮，纯内存，不写文件）



```powershell

.\.venv\Scripts\python.exe -X utf8 -B examples\minimal_run.py

```



预期输出包含：Agent 数 10、轮数 3、初始/终值平均升级指数、三类消费占比之和为 1。



### 6.2 一键运行基础仿真（单次）



```powershell

# 运行到新的输出目录 runs/（推荐；不会覆盖公开的 outputs/ 参考结果；runs/ 已被 .gitignore 忽略）

.\.venv\Scripts\python.exe -X utf8 -B run_simulation.py --config configs\baseline.json --output-dir runs\demo-baseline

```



如需重建正式 `outputs/baseline`（显式覆盖，谨慎）：



```powershell

.\.venv\Scripts\python.exe -X utf8 -B run_simulation.py --config configs\baseline.json --output-dir outputs\baseline --overwrite

```



也可使用其它配置：



```powershell

.\.venv\Scripts\python.exe -X utf8 -B run_simulation.py --config configs\intervention.json --output-dir runs\demo-intervention

```



输出包括 `run.json`、`agent_trajectories.csv`、`round_metrics.csv`、`initial_agents.csv`、`final_agents.csv`、`network_edges.csv`。



### 6.3 一键运行全部对照实验



```powershell

# 推荐：生成到全新输出根目录 runs/（不会覆盖公开的 outputs/ 参考结果）

.\.venv\Scripts\python.exe -X utf8 -B run_experiments.py --output-root runs\demo-experiments

# 若同名 runs 目录已存在，请换一个新目录名，或显式加 --overwrite（会清空该目录）

```



或显式覆盖正式 `outputs/`（会清空重建该目录，谨慎）：



```powershell

.\.venv\Scripts\python.exe -X utf8 -B run_experiments.py --output-root outputs --overwrite

```



该命令依次运行：基准（100×30）、A/B 补贴干预、同伴影响强度敏感性（0/0.2/0.4/0.6）、固定 seed 复现、10 个随机种子（42–51）配对稳健性、7 张图与 `experiment_summary.json`。



### 6.4 启动 Streamlit 交互界面（路线 B）



```powershell

.\.venv\Scripts\python.exe -m streamlit run app.py

```



- 默认本机地址 `http://localhost:8501`；停止按 `Ctrl+C`。

- 侧栏可调整：家庭 Agent 数量、仿真轮数、随机种子、收入增长率、同伴影响强度、补贴开关/比例/开始轮次；按钮“开始仿真”“运行 A/B 对照实验”。

- 主区显示指标卡片、网络图、各收入组与消费结构趋势图、A/B 对照图与指标表、CSV 下载和模型假设/局限说明；全部图表由当前参数实时调用模型计算，不是静态伪造图。

- 无浏览器/无头环境验证可用 `streamlit.testing.v1.AppTest`（见 `tests/test_app.py`）或 `streamlit run app.py --server.headless true`。



### 6.5 自动化测试



```powershell

.\.venv\Scripts\python.exe -X utf8 -B -m pytest -q

```



当前共 **29 项**测试，覆盖：Agent 数量与轮数、初始化可复现、收入/消费/储蓄非负、预算约束、分类加总、占比与升级指数范围、零收入边界、网络节点与连通性、同伴效应实际生效与同步更新、补贴目标与时间、关闭政策等同基准、A/B 初始及政策前一致、参数非法拒绝、无 NaN/Inf、CSV/JSON/run.json 结构、防覆盖、敏感性、复现、多 seed、图表生成与中文显示、Streamlit AppTest 交互、CLI 与最小示例，以及**补贴统计口径回归测试**（全样本户均 123.3114 vs 受补贴低收入组户均 411.0381、补贴总额 12331.1431、30 户受补贴、非目标组为 0、市场收入与冲击一致）。



---



## 7. 参数修改方式



- **配置文件**：直接编辑 `configs/baseline.json`（完整参数），或通过 `extends` 在 `configs/intervention.json` / `configs/sensitivity.json` 中覆盖指定字段；加载时会校验并拒绝非法参数（如负轮数、MPC 超出 (0,1]、未知拓扑、启用干预时开始轮次 > 轮数等）。

- **命令行覆盖**：`run_simulation.py --seed 123 --rounds 10` 可覆盖 seed/轮数（若启用干预需保证 `start_round <= rounds` 或调整配置）。

- **Streamlit**：直接使用侧栏控件；点击按钮后才运行，结果保存在当前会话状态。

- 所有参数均来自配置，不散落硬编码在模型公式中；`run.json` 保存解析继承后的完整配置。



---



## 8. 实验结果保存位置与格式



| 文件/目录 | 内容 |

|---|---|

| `outputs/baseline/run.json` | 基准运行完整工件：实验名、模型版本、起止时间、耗时、seed、Agent 数、轮数、完整配置、网络信息、干预设定、初始/终值指标、模型数据 SHA-256、LLM 调用 0/费用 0、输出清单 |

| `outputs/baseline/agent_trajectories.csv` | 3100 行（31 个时点 × 100 家庭）完整家庭轨迹 |

| `outputs/baseline/round_metrics.csv` | 31 行逐轮宏观、分组与模拟口径指标 |

| `outputs/baseline/initial_agents.csv` / `final_agents.csv` | 初始与终值家庭截面 |

| `outputs/baseline/network_edges.csv` | 200 条无向网络边 |

| `outputs/intervention/` | 干预场景同结构工件 |

| `outputs/comparison/experiment_comparison.csv` | A/B 指标终值、绝对差异、相对差异（基准为 0 时记“不适用”） |

| `outputs/comparison/comparison_summary.json` | 初始状态一致、政策前轮次一致、哈希与主要差异 |

| `outputs/sensitivity/sensitivity_results.csv` | 同伴影响强度 0/0.2/0.4/0.6 的终值与变化（每个设置另有 `peer_*/` 完整工件） |

| `outputs/reproducibility_check.json` | 固定 seed 两次运行的 SHA-256、逐项相等与最大绝对差 |

| `outputs/multi_seed_results.csv` / `multi_seed_summary.json` | 10 个 seed 配对基线/干预终值、差异与统计摘要 |

| `outputs/figures/` | 7 张 300dpi PNG 与 `figure_manifest.json`（标题、文件、大小、dpi） |

| `outputs/experiment_summary.json` | 全部实验的总览与文件索引 |



---



## 9. 实际验证结果摘要（本次真实运行）



- **基准情景**（seed=42、100 家庭、30 轮）：家庭平均升级指数由第 0 轮 **0.487019** 升至第 30 轮 **0.596832**（+10.98 个百分点，相对 +22.55%）；生存型/发展型/享受型占比由 0.4507/0.3245/0.2248 变为 0.3591/0.3736/0.2673；终值平均收入 10648.31、平均总消费 8822.96；总支出加权升级指数终值 0.640886（高于家庭平均 0.596832，差 0.044054）。

- **A/B 对照**（低收入组自第 5 轮起按初始收入 10% 补贴）：初始状态完全一致，政策前 0–4 轮指标完全一致；全样本平均升级指数终值 0.596832 → 0.608669（+0.011836，+1.18 个百分点，相对 +1.98%）；低收入组 0.471741 → 0.509172（+0.037430，+3.74 个百分点，相对 +7.93%）；中等/高收入组分别 +0.000982/+0.000715（约 +0.098/+0.072 个百分点，直接补贴为 0）。**仅模型内结果，不是真实政策效应。**

- **补贴口径**：全样本 100 户口均补贴 **123.3114 元/期**（= 补贴总额 12331.1431 元/期 ÷ 100）；30 户受补贴低收入组户均补贴 **411.0381 元/期**（= 补贴总额 ÷ 30）；非目标组直接补贴为 0；全样本平均收入增加 123.3114 元/期与全样本户均补贴一致，低收入组平均收入增加 411.0381 元/期与低收入组户均补贴一致。

- **同伴影响敏感性**（0→0.6）：家庭平均升级指数 0.591096 → 0.596947（+0.59 个百分点），但总支出加权升级指数 0.645498 → 0.638028（−0.75 个百分点），高收入组下降、低/中收入组上升；同伴影响幅度有限、口径与组间异质、非简单单调。

- **固定 seed 复现**：两次独立运行 3131 条模型记录（3100 条家庭轨迹 + 31 条逐轮指标）SHA-256 均为 `0c04f22852b084e27d01699ac9637b7f85a7c27c1d6a51fe9bdd8bbd3244c05b`，逐项相等，最大绝对差 0.0。

- **多 seed（42–51，10 个）**：配对平均差异 0.011504（1.15 个百分点），标准差 0.000939（0.094 个百分点），最小 0.010006、中位 0.011603、最大 0.012793，10/10 为正；低收入组配对平均差异 0.036387（3.64 个百分点），10/10 为正；仅模型内稳健性，不是真实总体推断。

- **基准运行耗时** 约 0.23 秒（100×30，规则型，无 LLM），完整实验约数秒；`run.json` 中 `llm_calls=0`、`api_calls=0`、`tokens=0`、`cost_usd=0.0`、`llm_used=false`。



完整分析与数值表见 `docs/experiment-report.md`；所有数值均对应 `outputs/` 文件。



---



## 10. 示例图表



全部图表由 `src/visualization.py` 根据 `outputs/` 中真实 CSV 生成，使用中文字体族名自适应（不写死本机字体绝对路径）、`axes.unicode_minus=False`、300 dpi，并标注“仿真数据”脚注（图外下方，避免遮挡）。



| 图 | 文件 | 内容 |

|---:|---|---|

| 图1 | `outputs/figures/fig1_network.png` | 家庭社会关系网络结构（100 节点、200 边，按基准收入组着色） |

| 图2 | `outputs/figures/fig2_group_upgrade.png` | 各收入组平均消费结构升级指数变化（基准情景） |

| 图3 | `outputs/figures/fig3_consumption_shares.png` | 三类消费支出占比变化（基准情景） |

| 图4 | `outputs/figures/fig4_policy_comparison.png` | 基准 vs 低收入补贴干预升级指数对比（第 5 轮开始补贴） |

| 图5 | `outputs/figures/fig5_group_policy_effect.png` | 不同收入群体政策干预效果比较（终值） |

| 图6 | `outputs/figures/fig6_peer_sensitivity.png` | 同伴影响强度参数敏感性分析 |

| 图7 | `outputs/figures/fig7_multi_seed_distribution.png` | 10 个随机种子下政策干预差异分布 |



![图4 基准与补贴干预对比](outputs/figures/fig4_policy_comparison.png)



![图7 多随机种子政策差异分布](outputs/figures/fig7_multi_seed_distribution.png)



> 图片均可在 `outputs/figures/` 查看；每个文件约 150–520 KB（300dpi）。



---



## 11. 可复现性说明



- 固定 seed（默认 42）下，初始家庭、网络、收入冲击、同步更新顺序均完全确定；同配置同 seed 两次独立运行所有模型数据哈希完全一致。

- 复现比较排除时间戳、运行耗时、输出路径等非模型元信息；`reproducibility_check.json` 保存哈希、相等标志与最大绝对差。

- 多 seed（42–51）配对验证用于检查模型内方向稳定性，不作真实总体统计推断。

- 所有运行默认拒绝覆盖已有非空输出目录（抛出明确错误），避免无提示覆盖历史实验成果；显式 `--overwrite` 才会清空目标目录。

- 项目内部路径均基于 `Path(__file__).resolve()` 动态定位，不依赖固定项目根目录或个人绝对路径；可在独立临时目录中复制运行。



---



## 12. 模型局限与解释边界



1. **合成数据**：100 个家庭及所有属性由随机数生成，不代表真实家庭、CFPS/CHFS/CSS 或省级面板；不能用于真实政策建议或宣称实证发现。

2. **规则型 Agent 简化**：无学习、预期与真实人类认知；MPC、偏好、基本需求等参数为教学设定，未用真实数据校准。

3. **分类与测量简化**：生存型/发展型/享受型与模拟恩格尔/教育口径是简化映射，不是国家统计局八大类；前期 Q2 医疗/居住 2×2 归类敏感性未在真实统计口径上实证检验。

4. **网络与局部均衡简化**：固定小世界网络，未模拟网络形成、价格/就业/财政反馈；补贴无财政成本约束。

5. **非因果识别**：A/B 与多 seed 是模型内反事实/稳健性实验，不能解释为真实政策因果效应或统计显著性。

6. **路线 C 未实现**：无 LangGraph 心智图与真实 LLM；不讨论 LLM silicon sampling 或真实模型非确定性。

7. **平台**：仅在 Windows 11 + Python 3.13.17 完整验证；Linux/macOS 未完整测试。



更完整的设计假设与边界见 `DESIGN.md`，详细实验分析见 `docs/experiment-report.md`。



---



## 13. 外部服务、费用与第三方依赖



- **外部服务/API Key**：本项目**不需要**任何外部 API Key、模型账号、Zotero、StatsPAI 或网络学术数据库；所有运行离线可完成（仅首次安装依赖需要访问 PyPI/配置的公开镜像）。未读取或使用任何 `.env`/认证文件。

- **模型/API 费用**：**0**；不调用真实 LLM；`run.json` 记录 `model_calls.llm_used=false`、`llm_calls=0`、`api_calls=0`、`tokens=0`、`cost_usd=0`。

- **第三方 Python 依赖**（见 `requirements.txt`，遵循各自开源许可证与官方文档）：

  - Mesa 3.5.5（ABM 框架；参考 ter Hoeven et al., 2025, JOSS, DOI: 10.21105/joss.07668；Mesa 文档 https://mesa.readthedocs.io/stable/）；

  - networkx 3.7（网络生成与分析）；

  - numpy 2.6.0、pandas 3.1.2（数值计算与数据处理）；

  - matplotlib 3.11.2（300dpi 图表与中文字体适配）；

  - streamlit 1.69.0（路线 B 交互界面）；

  - pytest 9.2.0（自动化测试）。

- **理论/方法参考（来自课程材料与前期综述，不作为仿真参数校准）**：Watts & Strogatz (1998) 小世界网络；结构转型与收入效应文献（Foellmi & Zweimüller, 2008；Comin et al., 2021；Herrendorf et al., 2014）；消费结构测度与分类文献（Li Chen, 2022；Xing & Ye, 2022；Guo et al., 2023；Chen & Guo, 2023；Xue et al., 2026；窦姝云、韩秀兰, 2026）；课程 Lesson8 文档（`design-polarization-sim.md`、`langgraph-sim-app-lab.md`）。具体书目与前期来源以本人前期综述/开题材料为准；不完整字段未补编。

- **AI 辅助使用**：代码、测试、图表与文档在 AI 编程助手辅助下完成；仿真本身无 LLM 调用；详见 `docs/experiment-report.md` 第 17 节与 `docs/reflection.md`。



---



## 14. 教师 Lesson8 要求对照（摘要）



| 教师主作业要求 | 本项目落点 |

|---|---|

| 路线 A（必做）：Mesa + networkx + 规则 + 指标 + 逐轮留痕 | `src/model.py`、`src/network.py`、`src/metrics.py`、`run_simulation.py`、`outputs/*/run.json` 与 CSV |

| 路线 B/C 至少选一 | 选 **路线 B**：`app.py` Streamlit 配置台；未选路线 C（不调用真实 LLM） |

| 设计文档八要素（研究问题、Agent、网络、初始状态、互动规则、干预/A-B、指标与结构自变量、可复现留痕） | `DESIGN.md` 第 1–17 节与附录 A |

| ≥10 Agent、≥3 轮、逐轮轨迹可查 | 实际 100 Agent × 30 轮，3100 条家庭轨迹 + 31 条逐轮指标 |

| 改至少一个参数（同 seed 对照可见差异） | 同伴影响强度 0/0.2/0.4/0.6 敏感性实验，初始状态与 seed 固定 |

| 至少一个干预 A/B（同 seed 只翻开关） | 低收入补贴 10% 自第 5 轮；A/B 初始与政策前 5 轮完全一致 |

| 同配置同 seed 结果完全一致 | 两次运行 3131 条记录 SHA-256 完全一致，最大绝对差 0 |

| 一次运行完整落盘 config/轨迹/指标/成本 | 每次运行 `run.json`（配置、网络、初始状态、指标、耗时、成本 0、输出清单） |

| 设计文档、代码、runs、README | `DESIGN.md`、`src/`、`outputs/`、`README.md`；未修改公共案例或课堂练习 |

| 6 道主作业反思题 | `docs/reflection.md` 第一部分逐题回答；课堂练习反思题为附录概念性记录 |

| 报告与 AI 使用声明 | `docs/experiment-report.md`（17 节，含 AI 使用说明） |

| 额外要求：Streamlit 界面、20+ 测试、7 图、多 seed、独立环境验收 | 已实现并通过：AppTest + 真实启动验证、29 项 pytest、7 张 300dpi 图、10 seed、独立临时目录全新 venv 验收 |



---



## 15. 相关文档



- [`DESIGN.md`](DESIGN.md)：完整仿真系统设计（17 节 + 教师八要素核对 + 路线说明）。

- [`docs/experiment-report.md`](docs/experiment-report.md)：中文实验报告（真实数据、图表引用、局限、AI 使用说明）。

- [`docs/reflection.md`](docs/reflection.md)：教师主作业 6 道反思题的技术性回答（公开版）；个人学习感受等未确认内容保留在课程正式项目中，未公开。

- [`outputs/experiment_summary.json`](outputs/experiment_summary.json)：全部实验总览与索引。

- [`configs/baseline.json`](configs/baseline.json)、[`configs/intervention.json`](configs/intervention.json)、[`configs/sensitivity.json`](configs/sensitivity.json)。



> 声明：本项目为课程 Lesson8 仿真实验主作业，采用合成数据与规则型模型；所有图表与结论仅用于课程教学与仿真方法演示。
