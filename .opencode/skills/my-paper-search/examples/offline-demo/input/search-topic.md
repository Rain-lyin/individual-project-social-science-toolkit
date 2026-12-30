# 合成检索主题：居民收入增长与家庭消费结构升级

> **合成数据声明：本案例使用合成测试数据，仅用于演示工具操作、数据结构和科研工作流，不构成真实研究证据，不得用于正式学术引用。**

## 研究主题

本示例假设研究主题为“居民收入增长与家庭消费结构升级”，用于演示多来源文献记录的输入、去重与规则预筛选流程。**本案例不执行真实检索，所有文献记录均为虚构**；示例中的标题、作者、刊名、年份、摘要和编号仅用于演示，`venue` 均标注为 `(fictional)`，`url` 均使用保留域名 `example.invalid`，不包含真实 DOI。

## 合成的检索问题拆分

1. 收入水平/收入增长与家庭消费支出或消费水平的关系；
2. 收入分配/收入结构与家庭消费结构的关系；
3. 数字经济或数字支付与家庭消费升级的可能关系；
4. “消费结构升级”的测度口径，例如教育文化娱乐支出占家庭消费总支出的比例；
5. 收入作为分组变量时，不同收入群体的消费结构差异。

## 中英文关键词示例

- 中文：居民收入增长、家庭收入、可支配收入、收入分配、家庭消费结构、消费结构升级、消费支出、教育文化娱乐支出、数字支付。
- English: household income growth; disposable income; income distribution; household consumption structure; consumption upgrading; household consumption expenditure; education, culture and entertainment expenditure; digital payments.

## 检索策略示例（仅设计，不在本离线示例中执行）

- 英文检索式：`("household income" OR "income distribution") AND ("consumption structure" OR "consumption upgrading")`；
- 中文检索式：`（居民收入 OR 收入分配）AND（消费结构 OR 消费升级）`；
- 来源分工：OpenAlex、Crossref 可用于不依赖商业 Key 的元数据检索；Google Scholar/SerpAPI、Web of Science、AMiner 需要各自密钥/配额；CNKI 需要可见浏览器和人工登录/机构权限；
- 初筛口径：年份范围、文献类型、主题词和方向分类均写入 `screening-criteria.json`。该文件中的 `confirmed_by_user: true` 仅用于让**合成演示**运行规则预筛，`confirmation_note` 已注明它不是实际用户批准，也不得当作正式审阅决定。

## 本示例的输入边界

`input/synthetic-records.csv` 是手工构造的 **7 条合成记录**，对应 6 项合成文献（`SYN-R01`–`SYN-R06`），其中 `SYN-R01` 有两条重复记录；`SYN-R04` 是消费结构升级测度示例；`SYN-R06` 是刻意放入的无关主题记录。所有记录只用于离线验证去重、规则筛选和导出结构。
