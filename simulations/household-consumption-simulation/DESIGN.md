# 居民收入增长与家庭消费结构升级的多智能体仿真系统设计（DESIGN）



> 项目目录：`household-consumption-simulation`

> 模型版本：1.0.0

> 实现路线：教师要求的 **路线 A（必做，Mesa + networkx 规则世界）+ 路线 B（Streamlit 配置台）**；未选择路线 C（LangGraph + 真实 LLM）。

> 说明：本文档是**仿真模型设计**，其中的参数、规则与预期机制属于**人为建模假设**，不是真实调查数据的实证结果，也不等同于前期实证研究假设 H1.5/H2.4 的检验结论。



---



## 1. 研究背景与研究问题



### 1.1 前期研究衔接



本人前期综述与开题材料围绕“居民收入与消费结构升级”形成了两个核心问题：



- **Q1（主问题）**：居民收入水平与消费结构升级之间的关系是否因测度口径不同而不同（前期假设 H1.5）。

- **Q2（拓展问题）**：医疗保健与居住支出的不同归类是否改变收入与消费结构升级关系的估计结果（前期假设 H2.4）。

- 综述识别的相关缺口：**G02 五种测度口径并存**、**G03 三分法归类无共识**；三分法将消费分为生存型、发展型、享受型，但医疗、居住等项目的归类在不同文献中不一致。

- 前期材料同时指出：收入增长/结构转型是消费结构变化的重要背景（如 Engel 消费周期与结构转型理论、个税改革与收入异质性证据、数字经济/医疗保障/老龄化等制度因素），但既有证据在测度口径、数据层级与识别策略上存在分歧。



本仿真项目不重复前期计量实证，也不声称替代 CFPS/CHFS/省级面板实证；它把前期主题转化为一个**可解释、可复现的规则型多智能体模型**，用于演示收入增长、预算约束、收入异质性与同伴互动如何共同作用于家庭消费结构。



### 1.2 本仿真的两层研究问题



- **基座层（任何基线运行都会触及）**：在存在基本需求约束、收入异质性与同伴消费示范的条件下，居民收入增长如何影响家庭消费结构升级？不同收入组的升级路径有何差异？

- **干预层（打开政策开关后触及）**：对低收入家庭按初始收入的一定比例发放收入补贴，能否改善其消费结构升级？不同收入组受到的影响如何分布？

- **测量探索（辅助、非因果检验）**：不同简化模拟口径（主指标“发展+享受占比”、模拟“1−恩格尔系数”、模拟“教育文化娱乐占比”）是否呈现不同水平与变化幅度？这一部分只做描述性对照，用来呼应前期 Q1 对测度口径差异的关注，不构成对真实统计口径的实证检验。



### 1.3 理论依据与模型假设的区分



| 类别 | 内容 | 在本项目中的处理 |

|---|---|---|

| 真实文献中的理论/证据线索 | 结构转型与收入效应（Foellmi & Zweimüller, 2008；Comin et al., 2021；Herrendorf et al., 2014）；消费三分法及归类差异（Xue et al., 2026；Guo et al., 2023；Chen & Guo, 2023；窦姝云、韩秀兰, 2026）；消费结构升级测度差异（Li Chen, 2022；Xing & Ye, 2022 等前期综述所引文献） | 用于提出问题与指标口径意识；不把文献中的实证系数直接搬入模型作为校准值 |

| 人为模型假设 | 收入三组比例 30/40/30；MPC 与偏好参数；基本需求水平；同伴 APC/偏好混合规则；补贴强度 10%、第 5 轮开始；小世界网络参数 | 明确写入配置与本文档，属于可调参数；敏感性实验与多 seed 验证其影响 |

| 合成家庭数据 | 由固定 seed 的随机数生成器产生的 100 个家庭属性、初始收入与网络 | 不是任何真实家庭或调查样本；输出中统一标注“仿真数据” |

| 仿真计算结果 | 30 轮轨迹、A/B 对照、敏感性、复现与多 seed 分布 | 由程序真实计算并保存于 `outputs/`，只解释模型内部机制 |

| 尚未实证验证的结论 | 补贴对真实家庭消费结构的因果效应、模型参数的真实取值 | 明确不作真实总体推断；不得当作 CFPS/CHFS 实证结果 |



---



## 2. 研究动机与仿真的适用性



选择 ABM（Agent-Based Modeling）的原因：



1. **异质性**：家庭在收入、家庭规模、边际消费倾向、基本需求、消费偏好与同伴易感性上存在差异；宏观平均难以展示分布与组间差异。

2. **预算约束与结构分配**：消费结构升级不是单一口径的“支出越多越好”，需要先在收入约束下满足基本需求，再分配发展型/享受型消费。

3. **网络互动**：同伴消费示范通过家庭所在社会网络传播，适合用网络结构直接表示。

4. **反事实实验**：可以保持同一随机种子、初始家庭、网络和随机冲击，仅改变补贴开关，做可复现的 A/B 对照。

5. **可审计性**：每个 Agent 每轮的状态与规则计算可追踪，便于检查经济逻辑与复现。



适用边界：仿真是“机制实验室”，不是对真实总体的统计估计；本项目不调用真实 LLM，不使用真实调查数据，也不进行因果识别。



---



## 3. Agent 定义



- **Agent 类型**：`HouseholdAgent`（Mesa `Agent` 子类）；每个 Agent 代表一个合成家庭。

- **默认数量**：`N = 100`（配置 `n_agents`；可调范围由校验限制为 2–1000，正式实验为 100）。

- **认知方式**：纯规则型（mock/rule-based）；没有 LangGraph 心智图，没有真实 LLM 调用。

- **Agent 分组**：按初始收入分为 `low`（低收入）、`medium`（中等收入）、`high`（高收入），默认比例 30%/40%/30%，由固定 seed 的随机排列分配；**分组在仿真过程中固定**，不因后续收入增长或补贴而重新分组。

- **环境位置**：每个 Agent 对应网络图的一个节点（`node_id` 0–99）；通过 Mesa `NetworkGrid` 读取邻居。



---



## 4. Agent 属性及异质性



| 属性 | 含义 | 初始值/生成方式 | 是否随轮次变化 |

|---|---|---|---|

| `household_id` | 家庭标识（H001…H100） | 按节点顺序生成 | 否 |

| `node_id` | 网络节点编号 0–99 | 与 Agent 创建顺序一致 | 否 |

| `income_group` | 基准收入组 low/medium/high | 按配置份额随机分配后固定 | 否 |

| `initial_income` | 初始收入（元/期） | 组内均匀分布：低 [3000,5000]、中 [5000,10000]、高 [10000,20000] | 否 |

| `market_income` | 不含补贴的市场收入 | 初始等于 `initial_income`，逐轮按增长率与冲击更新 | 是 |

| `current_income` | 当前可支配收入 | `market_income + subsidy_amount` | 是 |

| `subsidy_amount` | 本轮政策补贴 | 默认 0；干预开启且轮次≥开始轮次且为低收入组时 = 补贴比例 × 初始收入 | 是 |

| `household_size` | 家庭规模（人） | 1–5 均匀整数 | 否 |

| `mpc` | 边际消费倾向基准（决定预算中消费比例） | 组基准 + 噪声：低 0.95、中 0.88、高 0.78；噪声 ±0.02；限制 [0.5,0.99] | 否（有效 APC 可受同伴影响） |

| `savings` | 本轮储蓄 | 当前收入 − 总消费，非负 | 是 |

| `savings_rate` | 实际储蓄率 | `savings / current_income`（收入 0 时为 0） | 是 |

| `basic_needs` | 基本生活需求（生存型最低支出） | 900 × 家庭规模 × 组别系数（低 1.0、中 1.15、高 1.35） | 否 |

| `basic_needs_met` | 基本需求是否被完全满足 | 消费预算 ≥ 基本需求 | 是 |

| `consumption_preference` | 对发展型消费的基准偏好（剩余预算中发展型份额） | 组基准 + 噪声：低 0.55、中 0.58、高 0.60；噪声 ±0.08；限制 [0.10,0.90] | 否（实际分配使用有效偏好） |

| `peer_influence` | 同伴易感性系数 | 均匀分布 [0.6,1.4] | 否 |

| `effective_apc` | 本轮有效消费倾向 | `clip(mpc + w × apc_gain × (邻居平均升级指数 − 自身上一轮升级指数))` | 是（用于记录与计算） |

| `effective_preference` | 本轮有效发展偏好 | `(1−w)×自身偏好 + w×邻居发展占发展+享受之比` | 是（用于记录） |

| `peer_weight` | 本轮同伴权重 `w` | `min(0.9, 同伴影响强度 × peer_influence)`；无邻居时为 0 | 是 |

| `neighbor_avg_upgrade_prev` | 上一轮邻居平均升级指数 | 无邻居时等于自身上一轮值 | 是 |

| `survival_consumption` | 生存型消费 | 见预算规则 | 是 |

| `development_consumption` | 发展型消费 | 剩余预算 × 有效偏好 | 是 |

| `enjoyment_consumption` | 享受型消费 | 剩余预算 × (1−有效偏好) | 是 |

| `total_consumption` | 总消费 | 三类消费之和（≤ 当前收入） | 是 |

| `upgrade_index` | **主升级指数** | `(发展型 + 享受型) / 总消费`（总消费 0 时为 0） | 是 |

| `survival_share` / `development_share` / `enjoyment_share` | 家庭三类消费占比 | 类别消费/总消费；总消费 0 时均为 0 | 是 |

| `food_consumption` | 模拟食品消费（生存型的一部分） | `survival_consumption × 0.6` | 是 |

| `education_consumption` | 模拟教育文化娱乐消费（发展型的一部分） | `development_consumption × 0.6` | 是 |

| `engel_complement` | 模拟口径 1−恩格尔系数 | `1 − food_consumption / total_consumption`（总消费 0 时为 0） | 是 |

| `education_share` | 模拟口径教育文化娱乐占比 | `education_consumption / total_consumption`（总消费 0 时为 0） | 是 |



> 说明：`food_share_of_survival = 0.6` 与 `education_share_of_development = 0.6` 是简化模拟映射参数，不代表国家统计局八大类口径；医疗全部隐含在发展型中、居住隐含在生存型中，前期 Q2 的归类敏感性在本文中作为解释边界讨论，不作为本仿真已检验的实证结论。



---



## 5. Agent 所处环境



- **世界**：`HouseholdConsumptionModel`（Mesa `Model` 子类），管理网络、Agent、轮次、随机冲击、同步更新与数据记录。

- **空间**：`mesa.space.NetworkGrid` 承载 networkx 生成的小世界网络；Agent 只能观察相邻节点家庭的上一轮状态。

- **时间**：离散轮次，初始为第 0 轮（初始消费分配），随后运行 1…`rounds` 轮；正式配置 30 轮。

- **记录环境**：每轮结束保存所有 Agent 状态（`agent_trajectories.csv`）与宏观/分组指标（`round_metrics.csv`），并在 `run.json` 保存完整配置、网络信息、时间、成本与输出清单。



---



## 6. 社会网络结构及构建方法



- **拓扑**：小世界网络（Watts–Strogatz），参数 `k = 4`（每个节点初始连接 4 个最近邻）、`rewire_probability = 0.3`；由 `networkx.watts_strogatz_graph(n=100, k=4, p=0.3, seed=seed)` 生成。

- **连通性**：生成后若出现多个连通分量，按节点编号排序后用确定性边连接各分量，保证整个网络连通。

- **网络规模**：100 个节点、200 条无向边、平均度 4.0、密度 0.040404；节点标签统一为 0…99，与 Agent 的 `node_id` 一一对应。

- **结构自变量（对应教师要求的“结构自变量 analog”）**：

  1. **同伴影响强度** `peer.influence_strength`（可调参数 0–1；敏感性实验 0、0.2、0.4、0.6）——控制网络影响在家庭决策中的权重；

  2. **跨收入组边比例** `cross_income_group_edge_ratio` = 连接不同基准收入组的边数 / 总边数（默认网络为 0.645）——描述网络接触结构的异质性程度；

  3. 网络的拓扑参数（`k`、`rewire_probability`）和平均度/密度记录在 `run.json` 的 `network` 字段中，便于核查不同网络结构的影响（本项目主实验固定网络，敏感性只改变同伴影响强度）。

- **布局策略**：可视化使用 `spring_layout(seed=42)`，布局只在生成图表时计算，不参与模型更新；网络更新使用固定邻接关系。



---



## 7. 初始状态及参数设置



### 7.1 关键参数表（`configs/baseline.json`）



| 参数 | 默认值 | 说明 |

|---|---:|---|

| `n_agents` | 100 | 家庭 Agent 数量 |

| `rounds` | 30 | 仿真轮数（记录第 0 轮初始状态，共 31 条逐轮指标） |

| `seed` | 42 | 主实验随机种子 |

| `network.topology` | `small_world` | Watts–Strogatz 小世界网络 |

| `network.k` / `rewire_probability` | 4 / 0.3 | 小世界参数 |

| `income.growth_rate_per_round` | 0.008 | 每轮市场收入增长率（0.8%） |

| `income.shock_sigma` | 0.01 | 每轮对数外生收入冲击标准差（正态近似 `N(0,0.01)` 乘性冲击） |

| `income.group_shares` | 0.3 / 0.4 / 0.3 | 低/中/高收入组份额 |

| `income.group_ranges` | [3000,5000] / [5000,10000] / [10000,20000] | 初始收入均匀抽样区间（元/期） |

| `income.mpc_by_group` | 0.95 / 0.88 / 0.78 | 三组基准边际消费倾向 |

| `income.mpc_noise` | 0.02 | MPC 个体噪声幅度 |

| `household.size_min/max` | 1 / 5 | 家庭规模范围 |

| `household.basic_need_per_capita` | 900 | 人均基本需求（元/期） |

| `household.basic_need_group_multiplier` | 1.0 / 1.15 / 1.35 | 三组基本需求系数 |

| `household.preference_by_group` | 0.55 / 0.58 / 0.60 | 三组发展型偏好基准 |

| `household.preference_noise` | 0.08 | 偏好噪声幅度 |

| `household.peer_susceptibility_min/max` | 0.6 / 1.4 | 同伴易感性范围 |

| `peer.influence_strength` | 0.4 | 同伴影响强度（敏感性实验自变量） |

| `peer.apc_gain` | 0.5 | 升级指数差距对有效 APC 的敏感系数 |

| `peer.max_weight` | 0.9 | 同伴权重上限 |

| `peer.min_apc/max_apc` | 0.05 / 0.99 | 有效 APC 截断范围 |

| `measurement.food_share_of_survival` | 0.6 | 模拟食品占生存型比例 |

| `measurement.education_share_of_development` | 0.6 | 模拟教育文化娱乐占发展型比例 |

| `intervention.enabled` | false（基准） | 是否实施低收入补贴 |

| `intervention.target_group` | `low` | 补贴对象（按基准收入组固定） |

| `intervention.subsidy_rate` | 0.1 | 补贴 = 初始收入 × 10% |

| `intervention.start_round` | 5 | 补贴开始轮次（1 起算） |

| `intervention.basis` | `initial_income` | 补贴基数固定为初始收入 |

| `sensitivity.peer_values` | [0.0, 0.2, 0.4, 0.6] | 同伴影响强度敏感性取值 |

| `sensitivity.multi_seed_count/start` | 10 / 42 | 多 seed 稳健性：42–51 共 10 个种子 |



### 7.2 初始状态



- 第 0 轮由初始化函数按初始收入、MPC、偏好与基本需求进行消费分配；初始状态不使用同伴信息（同伴权重 = 0）。

- 主指标初始值：全样本平均升级指数 0.487019；总支出加权升级指数 0.549333；初始平均收入 8317.08；初始平均消费 6990.69；初始平均储蓄率 0.1255。

- 初始低收入组平均升级指数 0.338998、中等收入组 0.462080、高收入组 0.668291；初始基本需求满足率 0.96（4 个低收入家庭因收入低于基本需求而未能完全满足基本需求）。

- 基准组与干预组共享完全相同的初始家庭、初始状态、网络与随机冲击流（由相同 seed 派生）。



---



## 8. 每轮 Agent 决策规则



每轮按以下顺序执行（所有 Agent 同步）：



```text

（1）保存上一轮全部 Agent 的状态快照 prev

（2）按固定顺序生成同 seed 的外生收入冲击 shocks

（3）对每个 Agent：

    a. 更新市场收入：market_income_t = market_income_{t-1} × (1 + g) × max(0, 1 + shock_t)

    b. 判断政策：若干预开启、轮次 t ≥ start_round、且 income_group == target_group，

       则 subsidy_t = subsidy_rate × initial_income；否则 subsidy_t = 0

    c. current_income_t = market_income_t + subsidy_t（非负）

    d. 从 prev 快照读取邻居：

       neighbor_upgrade = mean(prev[邻居].upgrade_index)

       neighbor_dev_share = mean(prev[邻居].development / (prev[邻居].development + prev[邻居].enjoyment))

       若没有邻居，则同伴权重 w=0，邻居平均升级指数退化为自身上一轮值

       w = min(0.9, influence_strength × peer_influence)

    e. 有效消费倾向：

       effective_apc = clip(mpc + w × apc_gain × (neighbor_upgrade − prev[自身].upgrade_index), min_apc, max_apc)

    f. 有效发展偏好：

       effective_preference = clip((1−w) × consumption_preference + w × neighbor_dev_share, pref_min, pref_max)

    g. 计算消费预算：

       B_t = min(current_income_t, max(current_income_t × effective_apc, min(current_income_t, basic_needs)))

    h. 分配消费：

       若 current_income_t < basic_needs：生存型 = B_t，发展型 = 0，享受型 = 0，basic_needs_met = False

       否则：生存型 = basic_needs；

             剩余预算 = B_t − basic_needs；

             发展型 = 剩余预算 × effective_preference；

             享受型 = 剩余预算 × (1 − effective_preference)；basic_needs_met = True

    i. 总消费 = 生存型 + 发展型 + 享受型（≤ current_income_t）；

       储蓄 = current_income_t − 总消费 ≥ 0；

       savings_rate = 储蓄 / current_income_t（收入为 0 时为 0）

    j. 计算消费占比与升级指数：

       upgrade_index = (发展型 + 享受型) / 总消费（总消费为 0 时为 0）

       food = 生存型 × food_share_of_survival；education = 发展型 × education_share_of_development

       engel_complement = 1 − food / 总消费；education_share = education / 总消费（总消费为 0 时均为 0）

（4）所有 Agent 计算完成后，统一把待更新状态写回 Agent（不边算边写）

（5）记录本轮全部 Agent 轨迹与宏观/分组指标

```



**空值与边界处理**：`current_income = 0` 或 `total_consumption = 0` 时占比与升级指数均定义为 0，不产生 NaN；收入不足基本需求时全部收入用于生存型消费，不出现负消费或负储蓄。



---



## 9. Agent 之间的互动规则



- **互动渠道**：家庭通过固定小世界网络观察邻居上一轮的消费结构，不直接观察本轮刚更新的状态。

- **同伴消费示范（有效 APC 渠道）**：若邻居上一轮平均升级指数高于自身上一轮水平，则提高自身有效消费倾向（更愿意把收入用于消费而非储蓄）；反之降低。这样同伴示范可以改变消费预算，从而影响生存型消费在总消费中的相对份额和升级指数。

- **同伴偏好渠道**：家庭的“发展型 vs 享受型”分配偏好向邻居上一轮发展型占发展+享受之比靠拢，权重受同伴影响强度与个体易感性共同决定。

- **同步性保证**：`step()` 先为全部 Agent 保存 `prev_states`，再逐个计算 `pending`，最后统一写回。任何 Agent 计算时都不会读取本轮已经更新过的邻居状态，因此不会因循环顺序产生虚假同伴效应；`tests/test_model.py::test_synchronous_update_uses_previous_round_states` 对此进行验证。

- **关闭同伴影响**：`peer.influence_strength = 0` 时，所有 Agent 的 `peer_weight = 0`，与没有同伴机制的世界一致（确定性规则下可复现）。

- **网络效应验证**：`tests/test_model.py::test_peer_effect_actually_changes_outcomes` 验证同伴强度 0 与 0.6 在相同 seed/初始状态下产生不同的轨迹与状态。



---



## 10. 状态更新机制



- **同步更新**：两阶段“快照 → 计算待更新 → 统一写回”。

- **状态记录**：共 31 个记录时点（第 0 轮初始状态 + 第 1–30 轮）× 100 个 Agent = 3100 条家庭-轮记录；逐轮宏观/分组指标共 31 条。

- **经济守恒约束**（每次记录后由 `validate_invariants` 检查）：

  1. 收入、各类消费、总消费、储蓄均非负；

  2. 总消费 ≤ 当前收入；

  3. 生存型 + 发展型 + 享受型 = 总消费；

  4. 总消费 > 0 时三类占比之和 = 1；总消费 = 0 时占比均为 0；

  5. 升级指数 ∈ [0,1]；

  6. 所有数值有限（无 NaN/Inf）。

- **状态连续性**：市场收入按上一轮值复利增长；Agent 的基准偏好、MPC、基本需求和收入组在轮次间保持不变；有效 APC/有效偏好仅作为每轮计算状态并记录。



---



## 11. 基准情景



- **配置**：`configs/baseline.json`；`seed=42`、100 个家庭、30 轮、无补贴、无额外政策。

- **运行命令**：`python run_simulation.py --config configs/baseline.json --output-dir outputs/baseline`

- **结果文件**：`outputs/baseline/run.json`、`agent_trajectories.csv`、`round_metrics.csv`、`initial_agents.csv`、`final_agents.csv`、`network_edges.csv`。

- **实际基准结果（真实运行数据，不是预设值）**：

  - 初始平均升级指数 0.487019 → 第 30 轮 0.596832（变化 +0.109813，约 +10.98 个百分点；相对初始 +22.55%）；

  - 总支出加权升级指数 0.549333 → 0.640886；

  - 终值平均收入 10648.31，终值平均消费 8822.96，平均储蓄率 0.130012；

  - 终值三类支出占比：生存型 0.359114、发展型 0.373615、享受型 0.267271（合计 1）；

  - 终值分组平均升级指数：低收入 0.471741、中等收入 0.583360、高收入 0.739885；

  - 初始基本需求满足率 0.96，终值 1.00。

- **流程示意图**：



```mermaid

flowchart TD

    A[初始化：配置校验 / 固定 seed] --> B[生成小世界网络与 100 个家庭 Agent]

    B --> C[第 0 轮：按初始收入与自身 MPC/偏好分配消费]

    C --> D[进入第 t 轮：保存全部 Agent 上一轮状态快照]

    D --> E[生成同 seed 外生收入冲击]

    E --> F[对每个 Agent 计算市场收入、补贴与预算]

    F --> G[读取上一轮邻居升级指数与发展偏好]

    G --> H[计算有效 APC / 有效偏好并分配三类消费]

    H --> I[全部 Agent 计算完毕后统一写回状态]

    I --> J[记录本轮轨迹与宏观/分组指标]

    J --> K{t <= rounds ?}

    K -- 是 --> D

    K -- 否 --> L[输出 CSV、run.json 与图表]

```



---



## 12. 干预情景及 A/B 实验设计



| 情景 | 配置文件 | 唯一有意变化 | 其他条件 |

|---|---|---|---|

| A 基准组 | `configs/baseline.json` | `intervention.enabled = false` | seed=42、相同 100 家庭、相同小世界网络、相同初始状态与冲击 |

| B 干预组 | `configs/intervention.json`（继承 baseline） | `intervention.enabled = true`，`target_group = low`，`subsidy_rate = 0.1`，`start_round = 5`，`basis = initial_income` | 其余所有模型参数与 A 完全相同 |



- **干预实现**：对基准收入组为 `low` 的家庭，自第 5 轮起每轮发放 `0.1 × initial_income` 的补贴；补贴金额不随市场收入复利，且不改变家庭收入组（按干预前收入分组，避免分组漂移导致比较偏差）。

- **同一随机冲击**：收入冲击由独立 seeded RNG 按固定 `household_id` 顺序生成，干预开关不消耗额外随机数；因此 A/B 的第 0 轮初始状态与第 0–4 轮政策前轨迹完全一致（程序核对 `initial_states_identical = true`，`pre_intervention_metrics_identical = true`）。

- **对照指标**：见第 13 节；A/B 结果写入 `outputs/comparison/experiment_comparison.csv`。

- **多重稳健性**：使用 10 个随机种子（42–51）配对运行 A/B，报告平均干预差异、标准差、分布与方向稳定性；多 seed 仅做稳健性检查，不作真实总体统计推断。

- **结果解释原则**：允许干预无效、效应较小或负向；不对模型预设“补贴必然有效”。本仿真默认参数下实际观察到低收入组正向变化，但这只是该合成模型与参数组合下的计算结果，不能据此推断真实政策因果效应。



---



## 13. 核心测量指标及计算公式



| 指标 | 公式/定义 | 口径说明 |

|---|---|---|

| 家庭平均收入 | `mean(current_income)` | 元/期，100 个家庭等权 |

| 家庭平均消费支出 | `mean(total_consumption)` | 元/期 |

| 生存型消费占比 | `Σ survival_consumption / Σ total_consumption` | 总支出加权占比 |

| 发展型消费占比 | `Σ development_consumption / Σ total_consumption` | 总支出加权占比 |

| 享受型消费占比 | `Σ enjoyment_consumption / Σ total_consumption` | 总支出加权占比 |

| **消费结构升级指数（家庭平均）** | `mean(upgrade_index_i)`，其中 `upgrade_index_i = (development_i + enjoyment_i) / total_consumption_i` | **主指标**，每个家庭等权；总消费为 0 时取 0 |

| 升级指数（总支出加权） | `(Σ development + Σ enjoyment) / Σ total_consumption` | 与家庭平均指标可能不同，同时保留在 CSV 中 |

| 平均储蓄率 | `mean(savings_rate_i)` | 家庭等权 |

| 补贴指标 | 全样本户均补贴 `mean_subsidy = Σ subsidy_amount / 100`；补贴总额 `subsidy_total = Σ subsidy_amount`；分组户均补贴 `group_{g}_mean_subsidy = mean(subsidy_amount | group=g)`（低收入组为 30 户受补贴户均） | 必须区分全样本分母（100）与受补贴组分母（30）；默认参数下第 5 轮起全样本户均 123.3114 元/期、低收入组户均 411.0381 元/期、补贴总额 12331.1431 元/期 |

| 分组指标 | 按固定基准收入组 low/medium/high 分别计算家庭平均升级指数、平均收入、平均总消费、平均储蓄率、户均补贴、生存型占比 | 分组不随补贴变化 |

| 模拟口径 2：1−恩格尔系数 | `mean(1 − food_consumption_i / total_consumption_i)` | 简化模拟口径，`food` 为生存型消费的固定比例 0.6，不等同真实食品烟酒统计 |

| 模拟口径 3：教育文化娱乐占比 | `mean(education_consumption_i / total_consumption_i)` | 简化模拟口径，`education` 为发展型消费的固定比例 0.6 |



**口径解释（避免混淆）**：

1. **升级指数采用 `(发展型 + 享受型) / 总消费` 的原因**：与前期综述中的三分法“发展型+享受型占比”方向一致，表示消费从生存型向发展/享受型转移的程度；指标天然位于 [0,1]，便于跨收入组比较。

2. **家庭平均占比 vs 总支出加权占比**：家庭平均升级指数对每个家庭等权，高消费家庭不会因支出规模大而获得更高权重；总支出加权指数则让支出规模大的家庭权重更大。两者的差异可能反映消费规模与结构的分布差异，本项目同时报告两者，主指标采用家庭平均升级指数。

3. **总消费为 0**：占比与升级指数定义为 0，消费占比之和在总消费为 0 时按 0 处理，并在测试中覆盖该边界；正常模拟中收入与消费均大于 0。

4. **百分比与百分点**：指标本身是 0–1 比例；两个比例之差乘以 100 后称为“百分点（pp）”，相对变化率称为“%”；报告中严格区分，例如“升级指数从 0.5968 升至 0.6087，差 0.0118（约 1.18 个百分点），相对变化约 1.98%”。

5. **目标群体分组**：政策目标组始终按干预前的基准收入组（`income_group`）确定，不按补贴后的当期收入重新排序，避免“补贴把家庭推入更高组”造成的分组漂移偏差。

6. **测量口径边界**：三类消费属于仿真简化分类，不是国家统计局八大类；`1−恩格尔系数`、`教育文化娱乐占比` 也是模拟映射，不能冒称为真实统计调查口径；前期 Q2 的医疗/居住归类 2×2 敏感性在真实统计中很重要，本仿真只通过简化参数和解释边界作提示，未做真实口径的实证验证。



---



## 14. 随机性控制与固定 seed 机制



- **初始家庭/网络随机性**：`random.Random(seed)` 分配收入组、初始收入、家庭规模、MPC 噪声、偏好噪声与同伴易感性；networkx 使用同一 `seed` 生成小世界网络。

- **外生收入冲击随机性**：独立 `random.Random(seed + 1_000_003)` 生成每轮收入冲击；每轮按固定 `household_id` 排序依次抽样，保证与循环顺序无关，且干预组与基准组消耗完全一致的随机序列（干预不产生额外随机数）。

- **同步更新顺序**：待更新计算按 `household_id` 排序，全部读取上一轮快照，写回顺序不影响结果。

- **固定 seed 复现验证**：同一配置、同 seed 独立运行两次，比较全部 3100 条家庭-轮记录与 31 条逐轮指标（共 3131 条记录），SHA-256 完全一致且逐字段相等，`max_abs_difference = 0.0`。比较时排除时间戳、运行耗时、输出路径等非模型元信息。

- **多 seed 稳健性**：主实验之外的 10 个 seed（42–51）配对运行 A/B，报告均值、标准差、最小值、中位数、最大值、方向一致性；用于稳健性检查，不冒充真实总体抽样推断。



---



## 15. 数据保存和可复现性设计



### 15.1 输出结构



```text

outputs/

├── baseline/

│   ├── run.json

│   ├── agent_trajectories.csv

│   ├── round_metrics.csv

│   ├── initial_agents.csv

│   ├── final_agents.csv

│   └── network_edges.csv

├── intervention/（同结构）

├── sensitivity/

│   ├── sensitivity_results.csv

│   ├── sensitivity_summary.json

│   └── peer_0.0/ … peer_0.6/（每次运行完整 run.json / CSV）

├── comparison/

│   ├── experiment_comparison.csv

│   └── comparison_summary.json

├── figures/

│   ├── fig1_network.png … fig7_multi_seed_distribution.png

│   └── figure_manifest.json

├── multi_seed_results.csv

├── multi_seed_summary.json

├── reproducibility_check.json

└── experiment_summary.json

```



### 15.2 `run.json` 字段（每次运行）



`experiment_name`、`model_name`、`model_version`、`status`/`success`、`started_at`/`finished_at`、`elapsed_seconds`、`seed`、`n_agents`、`rounds`、完整 `config`（解析继承后的全部参数）、`network`（拓扑、参数、节点数、边数、连通性、平均度、密度、跨收入组边比例、边文件）、`intervention`、`initial_state`（初始摘要、初始 Agent 文件、初始状态 SHA-256）、`final_state`、`trajectory`（轨迹与逐轮指标文件及行数）、`core_metrics`（初始/终值指标与变化）、`model_data_sha256`、`model_calls`（`llm_used=false`、`llm_calls=0`、`api_calls=0`、`tokens=0`、`cost_usd=0.0`）、`output_files`。



### 15.3 防覆盖与复现留痕



- 单次运行/全部实验默认**拒绝覆盖已有非空输出目录**（抛出明确错误并提示使用新目录或 `--overwrite`）；只有显式 `overwrite=True`/`--overwrite` 才清空重建。

- 相同配置/seed 的输出数据可用 `model_data_sha256` 核对；`reproducibility_check.json` 保存两次独立运行的哈希与逐项比较。

- 输出中不包含任何本机绝对路径、用户名、API Key 或认证信息；本项目不需要 `.env`。

- 所有输出文件（CSV、JSON、PNG）由仿真程序实际计算生成；`experiment_report` 中引用的数值均取自 `outputs/`。



---



## 16. 模型假设及理论依据



### 16.1 关键模型假设



1. 家庭收入按固定外生增长率与正态乘性冲击演化；不考虑失业、资产价格与家庭内部议价。

2. 基本需求由家庭规模与组别系数决定；基本需求未满足时所有收入用于生存型消费且无储蓄。

3. 预算中先满足基本需求，剩余预算按有效偏好分配发展型与享受型；模型不包含借贷与负储蓄。

4. 基准 MPC、消费偏好与同伴易感性在组内随机异质，但组间均值不同；MPC 三组低 > 中 > 高（低收入家庭消费倾向更高、储蓄率更低）。

5. 同伴影响通过上一轮邻居的升级指数差距（改变有效 APC）与邻居发展偏好（改变发展/享受分配）发生；权重受全局同伴影响强度与个体易感性共同调节。

6. 低收入补贴按初始收入固定比例发放，目标组在干预前固定为低收入组。

7. 三类消费及辅助指标为简化模拟分类，不是真实统计调查的八大类消费。



### 16.2 与理论/文献的关系



- 结构转型与收入效应文献（Engel 消费周期、长期收入与价格效应等）支持“收入增长伴随消费结构变化”的方向性直觉，但本项目参数并非来自这些文献的实证估计，不能将模拟结果当作对它们的检验。

- 前期综述指出的三分法归类差异与测度口径分歧，为本项目设置主升级指数与两个辅助模拟口径、并在报告中强调“口径差异不等于真实经济机制”提供问题意识。

- 小世界网络用于表示熟人关系结构；同伴消费示范是社会互动的一般建模假设，不代表已在本项目中得到真实数据校准。

- 本项目不包含 LangGraph 心智图与真实 LLM；**未使用任何真实 LLM、API、真实家庭调查数据或个人文献库**。



---



## 17. 研究局限与解释边界



1. **模拟数据而非实证数据**：所有家庭、收入、偏好与网络均为合成生成，不能外推真实中国家庭、CFPS/CHFS 或省级面板总体；所有报告与图表均标注“仿真数据”。

2. **规则型 Agent 的简化**：Agent 没有学习、预期形成与复杂记忆；消费分类与参数为教学演示设定，未做真实数据校准；不能把参数值当作真实行为参数。

3. **部分均衡与无一般均衡反馈**：收入增长外生，不考虑企业、价格、就业与公共财政反馈；补贴成本未纳入财政预算约束。

4. **补贴效应不是因果识别**：A/B 是同一模型设定下的反事实仿真，不是自然实验或真实政策评估；多 seed 结果只是模型内稳健性。

5. **测量口径简化**：`1−恩格尔系数` 与 `教育文化娱乐占比` 是模拟映射；前期 Q2 医疗/居住归类 2×2 敏感性未在真实统计口径上实现，不能声称已验证 Q2。

6. **网络与同伴机制简化**：网络固定为小世界；未模拟网络形成、动态重连、信息不对称与多阶段传播；同伴影响强度敏感性只改变一个参数，结果只适用于本模型设定。

7. **未使用真实模型**：路线 C（LangGraph + LLM）未实现；本项目按教师“路线 A 必做 + B/C 选一”选择 A+B，原因是路线 C 需真实 LLM/API Key 与成本管理，且本次不调用收费 API；因此本仿真不讨论 LLM 认知与非确定性。

8. **软件与跨平台**：已在 Windows 11 + Python 3.13.17 上验证；Linux/macOS 未完整验证；不同 Mesa/依赖版本下需按 README 复现。



---



## 附录 A：教师 Lesson8 主作业八要素核对



| 教师设计要求 | 本设计对应位置 |

|---|---|

| 1. 研究问题（基座层 + 干预层） | 第 1.2 节：基座层收入增长/异质性与消费结构升级；干预层低收入补贴 |

| 2. Agent 定义（数量、persona/异质、认知规则） | 第 3、4、8 节：100 个合成家庭，规则型 Mesa Agent，年龄等人口学壳改为家庭经济属性异质（无 LLM persona） |

| 3. 网络（拓扑、参数、camp/分组、布局） | 第 6 节：Watts–Strogatz 小世界 n=100,k=4,p=0.3；收入组按 seed 分配；可视化 spring_layout(seed=42) |

| 4. 初始状态（分布与强度） | 第 7 节：三组收入区间、初始收入/MPC/偏好/基本需求分布与第 0 轮消费 |

| 5. 互动规则（mock 规则必做；评论/发言权可选） | 第 8、9 节：规则型同步互动；本项目为家庭消费主题，无评论流通与发言权机制（不适用），用同伴 APC 与偏好混合替代 |

| 6. 干预与 A/B（同 seed 只翻开关） | 第 12 节：低收入补贴 10% 从第 5 轮开始；同 seed/初始/网络/冲击；初始状态与政策前 5 轮完全一致 |

| 7. 指标（结果 + 结构自变量 analog） | 第 13 节：升级指数（家庭平均/加权）、三类占比、分组指标；结构自变量：同伴影响强度、跨收入组边比例、网络参数 |

| 8. 可复现与留痕（seed、run.json/等价） | 第 14、15 节：固定 seed 双运行哈希一致；`run.json` 含完整配置/轨迹/指标/成本=0 |



## 附录 B：实现路线说明



- **路线 A（必做）**：Mesa 3.5.5 世界层 + networkx 3.7 小世界网络 + 规则型家庭 Agent + 指标计算 + 逐轮 CSV/`run.json` 留痕。

- **路线 B（已选）**：在路线 A 上增加 Streamlit 1.69.0 配置台 `app.py`：侧栏参数 → 开始仿真/A-B 对照 → 网络/趋势/对照图与数据下载；已用 Streamlit 测试与真实启动验证。

- **路线 C（未选）**：需要 LangGraph 心智图 + 真实 LLM 后端 + 成本预估；本次不调用真实收费模型 API，且路线 A+B 已满足教师“B/C 至少选一”，故不实现路线 C，在报告中如实说明。

- **课堂练习说明**：`task1.py`、`task2.py` 及 LangGraph 进阶实验属于课堂练习（部分依赖真实 LLM API Key）；本仿真主作业是独立项目，不修改课堂练习文件，也不复用其真实 LLM 调用。
