# 合成综述片段（静态预期示例，未通过正式闸口）

> **本案例使用合成测试数据，仅用于演示工具操作、数据结构和科研工作流，不构成真实研究证据，不得用于正式学术引用。**

> 状态说明：本文件是用于展示题名引用锚点和证据边界的静态示例，**不是正式稿件，也没有完成 G-纳入、G-大纲、G-引用或 G-终审批准**。所有引用的“文献”均为虚构合成材料。

## 片段示例

在合成文献池中，收入与消费的关系呈现明显的概念分层。SYN-R01 关注的是家庭收入增长与家庭总消费支出（消费水平）的关联，并不能直接说明消费结构升级 [[cite:Synthetic study SYN-R01: Household income growth and household consumption level]]。相比之下，SYN-R02 把收入分配与家庭消费结构联系起来，但使用的是虚构地区面板 [[cite:Synthetic study SYN-R02: Income distribution and household consumption structure in a fictional regional economy]]；SYN-R05 则只把收入作为分组变量比较城乡消费结构 [[cite:Synthetic study SYN-R05: Income groups and household consumption structure: a fictional urban-rural comparison]]。因此，即使这些模拟材料都提到“消费”，也不能把消费水平、消费结构和收入群体差异视为同一结果变量。

消费结构升级的测度同样需要单独讨论。SYN-R04 使用教育文化娱乐支出占家庭消费总支出的比例作为消费结构升级的测度 [[cite:Synthetic study SYN-R04: Education, culture and entertainment expenditure share as a measure of household consumption structure upgrading]]；该材料只提供了测度线索，不能据此认定为已核实的 B1 口径，也不能忽略分母、价格和其他消费类别的限制。SYN-R03 则从数字支付角度提出交易成本可能影响消费升级的机制线索 [[cite:Synthetic study SYN-R03: Digital payments and household consumption upgrading in a fictional survey]]，但其虚构横截面设计不能识别因果，也没有回答收入分配或家庭异质性如何调节这一关系。

综上，在这个**合成示例**中，已有材料只能支持“收入增长、收入分配、消费结构测度、数字支付机制和收入群体差异需要区分讨论”这一教学性判断；不能据此声称真实领域存在某个确定的研究空白，也不能把这些模拟结论写成真实经验发现。

## 引用锚点与合成文献编号对照

| 正文中的完整题名锚点 | 合成编号 | 合成笔记位置 | 本片段的使用边界 |
|---|---|---|---|
| `[[cite:Synthetic study SYN-R01: Household income growth and household consumption level]]` | SYN-R01 | `input/notes/SYN-R01.md` | 仅说明消费水平，不支持结构升级 |
| `[[cite:Synthetic study SYN-R02: Income distribution and household consumption structure in a fictional regional economy]]` | SYN-R02 | `input/notes/SYN-R02.md` | 地区层面、收入分配，不支持家庭因果 |
| `[[cite:Synthetic study SYN-R03: Digital payments and household consumption upgrading in a fictional survey]]` | SYN-R03 | `input/notes/SYN-R03.md` | 机制线索，不是因果或异质性结论 |
| `[[cite:Synthetic study SYN-R04: Education, culture and entertainment expenditure share as a measure of household consumption structure upgrading]]` | SYN-R04 | `input/notes/SYN-R04.md` | 测度线索，不是已核实 B1 |
| `[[cite:Synthetic study SYN-R05: Income groups and household consumption structure: a fictional urban-rural comparison]]` | SYN-R05 | `input/notes/SYN-R05.md` | 分组比较，不能当作收入增长效应 |

## 白名单与审批状态

- 正式 `review-gen` 编译只允许 `review/corpus/source_registry.json` 中完整题名进入题名引用白名单（`cite` 语法）；本文件没有写入正式 `review/` 注册表，也没有执行 `workflow.py compile`。
- 所有合成编号均来自 `input/literature-pool.md`，没有引用池外真实文献，没有虚构作者、年份、DOI、期刊卷期或页码。
- 该片段保持**待审**状态：G-引用需要用户核对每一处引用支持关系，G-终审需要用户决定是否接受；在此之前不能当作正式综述文本。
