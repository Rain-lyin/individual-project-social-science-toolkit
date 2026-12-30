# Markdown output template

Copy the relevant layout and replace the placeholders. Keep the table rows in API order unless the user asks for a different order.

## Web of Science

```markdown
# Web of Science 检索结果：<query>

- 检索式：`<query actually sent>`
- 排序：`<sort>`
- 命中总数：<total>
- 本次导出：<n> 条
- 检索日期：<YYYY-MM-DD>

| # | 标题 | 年份 | 来源 | DOI | 被引 (WOS) |
|---|------|------|------|-----|-----------|
| 1 | ... | ... | ... | ... | ... |
```

## OpenAlex

```markdown
# OpenAlex 检索结果：<query>

- 检索式：`search=<query>`；过滤：`<filter or none>`
- 排序：`<sort or relevance (default)>`
- 命中总数：<total>
- 本次导出：<n> 条
- 检索日期：<YYYY-MM-DD>

| # | 标题 | 年份 | 来源 | DOI | 被引 (OpenAlex) | OpenAlex ID |
|---|------|------|------|-----|-----------------|-------------|
| 1 | ... | ... | ... | ... | ... | ... |
```

Build the ID link as `https://openalex.org/<id>`; keep the short `W...` form in the table.

## Crossref

```markdown
# Crossref 检索结果：<query>

- 检索式：`query.bibliographic=<query>`
- 过滤：`<filter or none>`
- 排序：`<sort> <order>`
- 命中总数：<total>
- 本次导出：<n> 条
- 检索日期：<YYYY-MM-DD>

| # | 标题 | 年份 | 来源 | DOI | 被引 (Crossref) | 类型 |
|---|------|------|------|-----|-----------------|------|
| 1 | ... | ... | ... | ... | ... | ... |
```

Crossref 的 `is-referenced-by-count` 只统计已向 Crossref 存缴的参考文献，通常低于 OpenAlex 或 WoS 的被引数；导出时保留来源标签。

## AMiner

```markdown
# AMiner 检索结果：<query>

- 检索式：`query=<query>`
- 年份过滤：`<year filter or none>`
- 排序：`relevance`（免费 Paper Search 固定排序）
- 命中总数：<total>
- 本次导出：<n> 条
- 检索日期：<YYYY-MM-DD>

| # | 标题 | 年份 | 来源 | 第一作者 | DOI | 被引区间 (AMiner) | AMiner ID |
|---|------|------|------|----------|-----|-------------------|-----------|
| 1 | ... | ... | ... | ... | ... | ... | ... |
```

Build the ID link as `https://www.aminer.cn/pub/<id>`. `n_citation_bucket` is a range, not an exact count; keep the original values such as `51-200` or `5000+`.

## arXiv

```markdown
# arXiv 检索结果：<query>

- 检索式：`all:<query>`
- 本次导出：<n> 条
- 检索日期：<YYYY-MM-DD>

| # | 标题 | 年份 | arXiv ID | 链接 |
|---|------|------|----------|------|
| 1 | ... | ... | ... | ... |
```

The arXiv script prints only titles, years, and IDs, so do not invent a total hit count. Build links as `https://arxiv.org/abs/<id>`.

## 知网 CNKI

```markdown
# 知网 CNKI 检索结果：<query>

- 检索式：`SU=<query>`；字段：SU（主题）
- 命中总数：<total_hint or "页面未提供">
- 本次导出：<n> 条
- 检索日期：<YYYY-MM-DD>
- 运行状态：<ok / partial>；数据文件：`lesson2/my_cnki_status.json`

| # | 标题 | 作者 | 年份 | 期刊 | DOI | 摘要 | 详情页 |
|---|------|------|------|------|-----|------|--------|
| 1 | ... | ... | ... | ... | ... | ... | [链接](<url>) |
```

Use the title link printed in `lesson2/my_cnki.csv` as the 详情页 URL; do not synthesize a CNKI URL. Abstract cells can be shortened to one sentence, but the CSV keeps the full text. If a PDF was downloaded, add a line with its verified path and page count. Label mock runs explicitly and never present them as live results.

## Field rules

- Write `N/A` for a missing DOI, source, or year; never guess.
- Lowercase DOIs and keep the `10.` prefix.
- Preserve arXiv version suffixes such as `v2`.
- Preserve short OpenAlex IDs (`W...`) and label citation counts by source.
- Keep the Crossref work type (`journal-article`, `posted-content`, etc.).
- Preserve AMiner IDs and keep citation buckets as ranges; label the column `被引区间 (AMiner)`.
- Normalize titles by collapsing newlines and repeated spaces.
- Add a short note under the table for off-topic hits, a non-monotonic citation order, or an incomplete field.
- Confirm the exported row count matches the printed results.
