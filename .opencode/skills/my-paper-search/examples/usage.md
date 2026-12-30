# Usage examples

## 1. Chinese request for sentiment-factor literature

User: "帮我找几篇情绪因子构建方面的文献，按被引量排序，导出 md"

```powershell
$env:WOS_API_KEY = "<key-value>"
python .opencode/skills/my-paper-search/scripts/my_wos_search.py --query "sentiment factor" --limit 10 --sort "TC+D"
```

- Use WoS because the user wants citation ranking.
- Expect some off-topic records, because both words can appear anywhere in a paper. Scan the titles and warn about the mismatch.
- Export with `references/output-template.md` and note the query and sort.

## 2. OpenAlex search without a key

User: "没有 WoS key，找 2023 年以来 sentiment factor 的高被引论文，前 10 篇"

```bash
python .opencode/skills/my-paper-search/scripts/my_openalex_search.py --query "sentiment factor" --phrase --from-year 2023 --limit 10 --sort "cited_by_count:desc"
```

- No key is needed; `OPENALEX_API_KEY` is optional.
- `--phrase` wraps the query in double quotes because OpenAlex searches full text; without it, results are much broader.
- Citation counts are OpenAlex's; label the export column `被引 (OpenAlex)`.
- If the top hits are off-topic, narrow the query with terms such as `stock` or `return`.

## 3. Crossref journal-article search

User: "用 Crossref 查 investor sentiment factor extraction 的期刊论文"

```bash
export CROSSREF_MAILTO="researcher@example.org"
python .opencode/skills/my-paper-search/scripts/my_crossref_search.py --query "investor sentiment factor extraction" --type journal-article --from-year 2010 --limit 10
```

- Crossref relevance search is fuzzy; scan titles before treating the list as on-topic.
- `CROSSREF_MAILTO` is optional but enters the polite pool; without it, use the public pool at about 5 requests/second.
- Sorting by `is-referenced-by-count` is supported, but a broad query can return unrelated high-cited works; use it only after narrowing.
- `is-referenced-by-count` only counts Crossref-deposited references, so do not compare it directly with OpenAlex or WoS counts.
- Export with the Crossref layout and label the citation column `被引 (Crossref)`.

## 4. arXiv topical search

User: "找 10 篇 large language model 的 arXiv 论文"

```bash
python .opencode/skills/my-paper-search/scripts/my_arxiv_search.py --query "large language model" --max-results 10
```

- The default is 20; pass `--max-results 10` for ten records.
- The individual arXiv CLI has no year filter. The unified `search_all.py --from-year` applies a submitted-date filter for arXiv; source date meanings still differ.

## 5. AMiner free-tier search

User: "用 AMiner 找 2020 年以来 investor sentiment 的论文"

```powershell
# Configure AMINER_API_KEY in the project root .env first.
.\.venv\Scripts\python.exe .opencode/skills/my-paper-search/scripts/my_aminer_search.py --query "investor sentiment" --from-year 2020 --limit 10
```

- `AMINER_API_KEY` is read from the process environment first, then the project root `.env`; get it from `https://open.aminer.cn/open/board?tab=control`. Official documentation: https://open.aminer.cn/open/docs .
- This calls the free Paper Search tier: no sort, 20 results per page maximum, and 10 pages maximum.
- AMiner returns citation buckets such as `51-200`, not exact counts; export them as `被引区间 (AMiner)` and do not compare them numerically.
- If the user needs exact citation ranking, explain that this requires the paid Pro tier and ask before spending credits.

## 6. Year-filtered WoS export

User: "检索 2023 年以来关于 investor sentiment 的论文，导出前 25 篇"

```powershell
$env:WOS_API_KEY = "<key-value>"
python .opencode/skills/my-paper-search/scripts/my_wos_search.py --query "investor sentiment" --from-year 2023 --limit 25 --sort "RS+D"
```

- `--from-year 2023` appends `PY=2023-<current year>`.
- `--limit 25` fills one page; keep `--pages 1` unless the user asks for more.
- Export with `references/output-template.md`; include the actual query string, not just the user's wording.

## 7. Chinese literature via 知网 CNKI

User: "帮我找中文论文，主题是数字金融与企业创新，前 5 篇，下载其中 1 篇 PDF"

```powershell
.\.venv\Scripts\python.exe .opencode/skills/my-paper-search/scripts/my_cnki_search.py --query "数字金融与企业创新" --field SU --limit 5 --pages 1 --download 1
```

- Use CNKI for Chinese-language journal literature and when the user wants to use their own institutional access; no API key is needed.
- A visible Edge window opens. If login, captcha, or institution authorization appears, let the user finish it in that window; the script polls and continues automatically.
- Outputs: `lesson2/my_cnki.csv` (unified records), `lesson2/my_cnki_status.json` (conditions/status), and `lesson2/my_cnki_pdfs/*.pdf` plus `*.verify.json`.
- Export with the CNKI layout in `references/output-template.md`; keep the real detail link and mark `N/A` for missing fields.
- For an offline dry run, add `--mock`; those fixture records must not be reported as live literature.
