---
name: my-paper-search
description: This skill should be used when users ask “检索文献”, “帮我找论文”, “补充文献”, “查论文”, “找中英文论文”, “多源检索”, “知网检索”, “文献初筛” or “文献预筛选”; search seven sources (arXiv, Google Scholar via SerpAPI, Web of Science, OpenAlex, Crossref, AMiner and CNKI), preserve raw provenance, compare sources, deduplicate across batches and historical pools with stable paper IDs, run researcher-defined screening with direction A subtypes A1–A5, B1–B4 and evidence-level labels, and export CSV/Markdown/RIS/BibTeX. Exclude single-paper summaries and automatic Zotero imports.
metadata:
  version: 1.8.1
---

# My Paper Search

Search seven literature sources with bundled scripts, verify the returned metadata, and export a paper list.

## Workflow

1. Establish the research question, sources, query, date range and result count. Verify specialist terminology against primary sources when needed. Ask only for missing details that change the work.
2. Use `scripts/search_all.py` for combined API searches. Select only the requested sources with `--sources`; use the individual clients for source-specific options. Keep CNKI in its existing visible-browser workflow.
3. Preserve un-deduplicated records and credential-redacted API responses in a new batch directory. Read `run.json`: missing credentials, source failures and zero-hit successful searches are distinct states. Never count skipped sources as completed.
4. Review `comparison.md`, `all_raw.csv` and `papers_unique.csv`. Match DOI first, then arXiv ID, then exact normalized title; preserve strong-identifier conflicts for human checking. Describe unique papers only relative to the fetched sample.
5. Obtain the researcher's inclusion/exclusion criteria before screening. Save them as JSON with `confirmed_by_user`; use `scripts/screen_papers.py` on `all_raw.csv`. Without confirmed criteria, assign only `待定`.
6. Generate an audit sample only when requested, using the optional `--audit-output`. Leave final inclusion decisions to the researcher; compute agreement only from completed human entries. Use [course-workflow](references/course-workflow.md) for commands and acceptance checks. Honor the requested literature quantity and stopping point.

## Research boundaries

The researcher defines the topic and inclusion/exclusion criteria before screening and decides final inclusion. Metadata-based labels are proposals (`拟纳入`, `拟排除`, `待定`), not full-text assessment or proof of peer review. Official statistical standards and working papers can be included when the researcher explicitly chooses that scope. Do not import into Zotero automatically or summarize a supplied single paper under this skill.

CNKI is an existing project extension beyond the classroom's original three-source example. Preserve it as an optional source; user login, captcha and institutional authorization remain manual steps. Do not treat its mock records as live literature or as a substitute for the requested WoS comparison.

## Config-driven seven-source research workflow (v1.8.1)

For a semester research topic, keep all topic-specific choices in a JSON config instead of editing Python. A worked config is bundled at `configs/consumption-upgrading-research.json` (directions A/B, Chinese/English queries, year rules, B1–B4 keyword sets, reference pools, output directory). Copy it, change the queries/criteria/reference pools, and pass the new file; existing configs are never overwritten.

```powershell
# 1) Formal search: API six sources + CNKI for Chinese queries, resumable and quota-aware
.\.venv\Scripts\python.exe .opencode/skills/my-paper-search/scripts/research_search.py --config .opencode/skills/my-paper-search/configs/consumption-upgrading-research.json --directions A --languages en,zh --limit 10

# 2) Reuse cached query folders only (no API/browser calls), re-aggregate and post-process
.\.venv\Scripts\python.exe .opencode/skills/my-paper-search/scripts/research_search.py --config .opencode/skills/my-paper-search/configs/consumption-upgrading-research.json --aggregate-only

# 3) Standalone post-processing modules on any all_raw.csv
.\.venv\Scripts\python.exe .opencode/skills/my-paper-search/scripts/deduplicate_literature.py --input all_raw.csv --config .opencode/skills/my-paper-search/configs/consumption-upgrading-research.json --output-dir deduplication
.\.venv\Scripts\python.exe .opencode/skills/my-paper-search/scripts/screen_literature.py --input deduplication/papers_unique.csv --config .opencode/skills/my-paper-search/configs/consumption-upgrading-research.json --output-dir screening
.\.venv\Scripts\python.exe .opencode/skills/my-paper-search/scripts/export_literature.py --input screening/screening_rules.csv --output-dir literature --decisions 拟纳入 --prefix included
```

- **Resume/cache**: each query is saved under `<output>/raw-results/queries/<query_id>/api*` or `cnki*`. Existing `run.json` / `cnki_status.json` + CSV are reused by default (`cached=true` in `raw-results/last_run_summary.json`). `--force` writes a new subfolder instead of overwriting; `--retry-cnki` retries only blocked/error CNKI runs. `--max-queries N` caps API/browser usage.
- **CNKI orchestration**: only Chinese (`language: zh`) queries call `my_cnki_search.py` through a visible browser; English queries use the six APIs. CNKI now supports `--from-year/--to-year` (client-side filter after extracting rows, recorded in status `year_filter`), `--browser auto`, and cross-platform browser discovery with Playwright chromium fallback. Login/captcha/institution waits remain manual (`--manual-timeout`, `--keep-open`); failed or blocked CNKI stays recorded, never converted to zero-hit success.
- **Deduplication** (`deduplicate_literature.py`): batch clustering by normalized DOI → arXiv ID → exact normalized title+year (≤1 year, author-compatible). Different non-arXiv DOIs are never auto-merged; exact title with different DOI/year gap, near titles, and author conflicts are flagged as `suspected`/`version` relations for human review. Matches against `reference_pools` (e.g. `review/corpus/source_registry.json` 23 papers and `lesson3/rag-consumption/registry.json` 8 papers) with status `全新` / `已有` / `疑似重复待人工确认` plus basis (DOI, title, etc.). **Stable IDs**: `paper_identity_registry.csv` (in the dedup output dir, or `--identity-registry`) maps normalized DOI / arXiv ID / title+author+year to the existing `paper_id`; incremental runs reuse old IDs and allocate the next unused ID to new papers; ambiguous identity conflicts get a new ID plus `identity_status=待人工核实` in `identity_conflicts.csv` instead of being forced/merged. Raw records are preserved; nothing is deleted. Chinese translated titles vs English originals cannot be matched automatically — note for manual checks.
- **Screening** (`screen_literature.py`, rule v1.8.1): deterministic rules on title/abstract/snippet/keywords; outputs `direction` (A/B/A+B), `a_subtype` (A1 income level core explanatory; A2 income structure/source core explanatory; A3 mediator/mechanism; A4 control/heterogeneity only; A5 income-related but role unclear), `b_category` (`B1候选`, `B2候选`, `B3理论支持`, `B4候选`, `B待核验`, `非B/未识别`), `b_evidence_quote`, `b_hit_keywords`, `b_flags`, `evidence_level`, data/method/variable signals, and `proposed_decision` (`拟纳入/拟排除/待定`). `B1候选` requires sentence-level evidence for numerator (education-culture-entertainment expenditure), denominator (total resident consumption expenditure) and explicit single measure, with no combined-numerator/multi-category/income-denominator conflict; it is still only a candidate and must be verified against full text (formula/denominator/page) before being called B1. Generic B3 words (development/enjoyment-oriented consumption, marginal propensity to consume, generic “消费结构理论”) were removed; B3 requires substantive theory/method terms (Engel, demand system AIDS/QUAIDS/ELES, expenditure/income elasticity, Maslow/hierarchy of needs). Semantic-confusion rules separate household consumption from government education fiscal spending and higher-education/student outcomes. A4/A5 and `B待核验` default to `待定`, not `拟纳入`. `ai_assisted` and `human_decision` columns stay empty; rule output is never presented as human review. Older theory/method papers are exempt from the empirical `min_year` only when theory markers appear without empirical markers.
- **Export** (`export_literature.py`): CSV, Markdown table, RIS, BibTeX with UTF-8 Chinese support; missing fields stay empty (no fabrication). It does not modify Zotero or import into RAG.
- **Crossref abstract**: `my_crossref_search.py` now requests the optional `abstract` field; records have abstracts only when the publisher deposited one. The skill copy and `lesson2/my_crossref_search.py` are kept byte-identical where mirrored.

## Unified API entry

From the project root:

```powershell
.\.venv\Scripts\python.exe .opencode/skills/my-paper-search/scripts/search_all.py --query "factoryless goods producers" --sources arxiv,scholar,wos,openalex,crossref,aminer --limit 20
```

The default sources are `arxiv,scholar,wos`; select available alternatives explicitly. Each source fetches one page, up to 20 records. A batch includes per-source `*.raw.csv`, redacted responses in `raw/`, `all_raw.csv`, `papers_unique.csv`, `comparison.md` and `run.json`. Successful zero-hit calls remain visible. Missing WoS credentials produce a partial batch, not a fabricated WoS CSV. Existing batch directories are never overwritten.

Copy the complete skill directory for reuse. The helper locates the project via `AGENTS.md` or `.opencode`; without either it uses the working directory. Set `PAPER_SEARCH_ROOT` to choose a root explicitly. Outputs go under `lesson2/paper-search-runs` when `lesson2` exists, otherwise `paper-search-results/paper-search-runs`. Preserve the supporting Python modules; copying only `SKILL.md` does not carry the executable workflow.

## Choose the source

| Need | Source | Script |
|---|---|---|
| Preprints, fast topical search, no key | arXiv | `scripts/my_arxiv_search.py` |
| Google Scholar coverage with an existing SerpAPI key | Google Scholar | `scripts/my_scholar_search.py` |
| Journal articles, peer-reviewed venues | Web of Science | `scripts/my_wos_search.py` |
| Broad journal and preprint coverage, no key | OpenAlex | `scripts/my_openalex_search.py` |
| DOI metadata and journal-article records, no key | Crossref | `scripts/my_crossref_search.py` |
| Chinese and English coverage, citation buckets, free tier | AMiner | `scripts/my_aminer_search.py` |
| Chinese journal articles via the user's institutional browser access | 知网 CNKI | `scripts/my_cnki_search.py` |
| Download and verify a CNKI paper PDF | 知网 CNKI | `scripts/my_cnki_search.py --download 1` |
| Rank by citation count | Web of Science | `scripts/my_wos_search.py --sort TC+D` |
| Rank by citation count without a WoS key | OpenAlex | `scripts/my_openalex_search.py --sort "cited_by_count:desc"` |

Prefer Web of Science for a curated peer-reviewed index. Prefer OpenAlex when no WoS key is available, when the user needs broad cross-venue coverage, or when ranking by citations with a free source. Prefer arXiv for open preprints. Use Crossref for DOI/publisher metadata and journal-article discovery when a broad registry is enough. Use AMiner when Chinese/English coverage or AMiner citation buckets are useful, but not when an exact citation ranking is required. Use 知网 CNKI when the user asks for Chinese-language journal literature ("帮我找中文论文"), needs to use their own institutional access, or needs a paper PDF; it drives a visible browser and may pause for manual login or captcha. Do not run multiple sources unless the user asks for a combined or comparative list.

## Before running

- Use the project's Python 3.13 `.venv`. The arXiv, Scholar, WoS and AMiner scripts share `scripts/paper_search_common.py`, which loads python-dotenv when reading a local .env file. Install this Skill's requirements.txt for full functionality. Run scripts/offline_demo.py with Python 3.13 for a standard-library-only demo. OpenAlex and Crossref use the standard library.
- Run commands from the project root. The paths above are relative to it.
- WoS accepts `WOS_API_KEY`; Scholar accepts `Serp_API_KEY` or `SERPAPI_API_KEY`; AMiner accepts `AMINER_API_KEY`. These scripts read the project root `.env` as a fallback to the process environment. Without a key Scholar/WoS exit 0 after a skip message, while AMiner exits 1 with configuration guidance. Missing credentials never count as a successful live-source search. Obtain an AMiner key from `https://open.aminer.cn/open/board?tab=control`. Never request keys in chat, embed them in source code, print them, or save them in search output. Keep `.env` out of Git.
- `OPENALEX_API_KEY` and `CROSSREF_MAILTO` are optional. OpenAlex works anonymously at about 10 requests/second; setting its key raises the daily budget. Crossref works anonymously at about 5 requests/second; setting an email enters the polite pool at about 10 requests/second. Follow the same rule: never print or save a key.
- All API clients and helpers needed for this Skill live in its scripts directory. Unified-entry, screening and CNKI modules live only in the skill's `scripts/` directory.
- arXiv, Scholar and WoS print records and write UTF-8-BOM CSVs under `lesson2/my_arxiv.csv`, `lesson2/my_scholar.csv`, and `lesson2/my_wos.csv`. Use `--output` for another path. CSV columns include original `query`, actual `search_query`, `source`, and timezone-aware `retrieved_at`; missing fields stay empty. Network/parse failures return nonzero and preserve existing CSVs.
- CNKI uses Playwright (`playwright==1.65.2`) and `pypdf==7.2.0` from the root `requirements.txt`. The default browser channel is an installed Edge; use `--browser chromium` after `playwright install chromium` if needed. The browser is visible unless `--headless` is passed.
- CNKI requires no API key. It uses the user's existing browser session: `lesson2/.cnki_browser_profile` persists cookies across runs. When login, captcha, or institution authorization appears, the script keeps the window open and polls every 1.5 s until the user handles it in the browser, then continues; never ask for credentials in chat.
- The CNKI scripts live only under `scripts/` (there is no `lesson2` mirror); `scripts/cnki_pdf_check.py` is the PDF parser/verifier and `scripts/test_my_cnki_search.py` is the offline test suite.

## arXiv

```bash
python .opencode/skills/my-paper-search/scripts/my_arxiv_search.py --query "large language model" --max-results 10
```

The script:

- joins plain query terms with `AND`, each scoped to `all`; double-quoted phrases stay together;
- supports `--field all|ti|abs|au` and `--max-results 1..100` (default 20; the limit is a course convention);
- times out after 30 s, makes at most 3 attempts, and waits at least 3 s between retries;
- prints title, year, and arXiv ID and exports metadata plus provenance to CSV.

Use English queries and quote multi-word arguments in the shell. This CLI accepts plain terms and quoted phrases, not arbitrary raw Boolean API syntax. For API field meanings and error notes, read `references/api-notes.md`.

## Google Scholar through SerpAPI

```bash
python .opencode/skills/my-paper-search/scripts/my_scholar_search.py --query "large language model" --limit 20
```

Use an existing `Serp_API_KEY` or `SERPAPI_API_KEY`. `--limit` is 1..20 and `--pages` defaults to 1; each fetched page uses the account's search allowance. Read citation counts from `inline_links.cited_by.total`, never from `cites_id`. Keep snippets separate from full abstracts, and treat a year inferred from publication summary text as a heuristic. See the official [API reference](https://serpapi.com/google-scholar-api) and account plan for current quotas.

## Web of Science

Set the key once in the shell, then run the script:

```powershell
$env:WOS_API_KEY = "<key-value>"
python .opencode/skills/my-paper-search/scripts/my_wos_search.py --query "sentiment factor" --limit 10 --sort "TC+D"
```

```bash
export WOS_API_KEY="<key-value>"
python .opencode/skills/my-paper-search/scripts/my_wos_search.py --query "sentiment factor" --limit 10 --sort "TC+D"
```

The script:

- turns bare words into `TS=("word")` joined by `AND`;
- appends `PY=<from>-<current year>` when `--from-year` is given;
- supports `--limit 1..50` (default 25), `--pages` (default 1, sleeps 1.1 s between pages), and `--sort` (`RS+D` relevance, `TC+D` citations, `TC+A` ascending);
- prints title, year, source title, lowercased DOI, and available WOS citation counts, then exports a CSV with provenance;
- reads `.env` as a fallback, skips cleanly without a key, and retries only transient failures.

The Free Trial plan allows 1 request/second and 50/day and does not return citation counts; institutional plans differ. Keep `--pages 1` unless a larger slice was requested. `TC+D` sorts by the API's Times Cited metric, so displayed WOS counts may not decrease strictly. See the [official plans](https://developer.clarivate.com/apis/wos-starter).

## OpenAlex

No key is required:

```bash
python .opencode/skills/my-paper-search/scripts/my_openalex_search.py --query "sentiment factor" --phrase --from-year 2023 --limit 10 --sort "cited_by_count:desc"
```

The script:

- sends `search=<query>`; OpenAlex matches titles, abstracts, full text, and keywords, so `--phrase` is recommended for multi-word topics;
- adds `filter=from_publication_date:<year>-01-01` when `--from-year` is given;
- supports `--limit 1..100` (default 25), `--pages` (default 1, sleeps 0.25 s between pages), and `--sort` (`cited_by_count:desc`, `publication_date:desc`, `relevance_score:desc`);
- prints title, year, source, lowercased DOI, OpenAlex citation count, and OpenAlex ID;
- writes no files.

Anonymous requests allow about 10 requests/second; set `OPENALEX_API_KEY` in the environment for higher limits. OpenAlex searches full text, so scan titles and add filters before exporting. Citation counts are OpenAlex's and may differ from WoS.

## Crossref

No key is required. Optionally set an email for the polite pool:

```bash
python .opencode/skills/my-paper-search/scripts/my_crossref_search.py --query "investor sentiment factor extraction" --limit 10 --type journal-article --from-year 2010
```

The script:

- sends `query.bibliographic=<query>` by default; `--field` can be `title`, `author`, `container-title`, or `general`;
- adds `filter=from-pub-date:<year>-01-01` and `filter=type:<type>` when `--from-year` or `--type` is given;
- supports `--limit 1..100` (default 25), `--pages` (default 1, sleeps 0.25 s between pages), and `--sort` (`relevance`, `is-referenced-by-count`, `published`, etc.; `cited_by_count:desc` and `publication_date:desc` are accepted aliases);
- prints title, year, source, lowercased DOI, Crossref citation count, and work type;
- writes no files.

Crossref is a DOI and publisher-metadata registry, not a full-text or semantic index. Its relevance search is fuzzy, and even `--field title` can return partial matches; sorting a broad query by citations can surface unrelated high-cited works. Use Crossref for journal-article discovery and metadata checking, then scan titles and cross-check citations with OpenAlex or WoS. `is-referenced-by-count` only counts references deposited with Crossref, so counts are often lower. Set `CROSSREF_MAILTO` or pass `--mailto` for the polite pool (about 10 requests/second instead of 5).

## AMiner

Set `AMINER_API_KEY` in the root `.env` or shell environment (the process environment takes priority), then run Paper Search. See the [official API documentation](https://open.aminer.cn/open/docs) for current service details.

```powershell
.\.venv\Scripts\python.exe .opencode/skills/my-paper-search/scripts/my_aminer_search.py --query "investor sentiment" --from-year 2020 --limit 10
```

```bash
./.venv/bin/python .opencode/skills/my-paper-search/scripts/my_aminer_search.py --query "investor sentiment" --from-year 2020 --limit 10
```

The script:

- sends `query=<query>`, matched against title and keywords; supports `--year` or `--from-year`/`--to-year`;
- supports `--limit 1..20` (default 10) and `--pages 1..10` (default 1, sleeps 0.25 s between pages);
- uses the free `/api/paper/search` endpoint, ranked by relevance; this tier has no sort option;
- prints title, year, venue, first author, lowercased DOI, AMiner citation bucket, and AMiner ID;
- reads credentials independently of the current working directory, gives a configuration hint if missing, and redacts the key from error messages;
- writes no files.

AMiner search results expose `n_citation_bucket` (`0`, `1-10`, `11-50`, `51-200`, `201-1000`, `1001-5000`, `5000+`), not an exact citation count. Never convert a bucket into a number or compare buckets numerically. The paid `paper_search_pro` tier costs about ¥0.01 per call and supports `order=n_citation` and 100 results per page, but this bundled script does not call it. Do not use AMiner for exact citation ranking without explicit user approval for the paid tier.

## 知网 CNKI

```powershell
.\.venv\Scripts\python.exe .opencode/skills/my-paper-search/scripts/my_cnki_search.py --query "数字金融与企业创新" --limit 5 --pages 1 --download 1
```

```bash
./.venv/bin/python .opencode/skills/my-paper-search/scripts/my_cnki_search.py --query "数字金融与企业创新" --limit 5 --pages 1 --download 1
```

The script:

- opens a visible browser at `https://www.cnki.net/`, fills the search box, clicks 检索, reads result rows, follows 下一页, and opens paper detail pages in tabs;
- supports `--field SU|TI|KY|AB` (主题/篇名/关键词/摘要), `--limit 1..50`, `--pages`, `--detail all|first|none`, `--delay` (default 0.8 s between details), and `--query-file` for a UTF-8 one-line query when the shell mangles Chinese arguments;
- extracts title, authors, year, journal, abstract, DOI and detail link from the actual page; missing fields stay empty in CSV and `N/A` in Markdown exports;
- writes the unified UTF-8-BOM CSV `lesson2/my_cnki.csv` (same columns as the other sources, `source=cnki`) and `lesson2/my_cnki_status.json` with search conditions, counts, per-step status, manual interventions, and download results; screenshots of blocked pages go to `lesson2/my_cnki_debug/`;
- with `--download N`, clicks the detail page's PDF download button, saves under `lesson2/my_cnki_pdfs/`, and verifies the `%PDF-` header, page count, and title overlap with `pypdf`; PDFs carrying an XML tail after `%%EOF` are parsed directly or repaired, and `*.verify.json` records the result;
- on login/captcha/institution blocks, keeps the browser open, waits `--manual-timeout` seconds (default 600) plus `--keep-open-seconds` (default 300), and resumes automatically once the block clears in the browser; exit code 2 means the block was not cleared.

For an offline test that never touches the site, add `--mock`. Local fixtures are served over `http://127.0.0.1`, so paging and a generated PDF with an XML tail are exercised end to end; pass `--output`, `--status-file` and `--pdf-dir` to keep test artifacts out of the default paths. Run the full suite with:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s .opencode/skills/my-paper-search/scripts -p "test_my_cnki_search.py" -v
```

CNKI is browser-driven rather than a stable API: selectors are tried in order, and a screenshot is saved when results do not load. If a run fails, attach the status JSON and screenshot instead of guessing metadata. Never treat `--mock` results as live literature.

## Query precision

Both `TS=("a") AND TS=("b")` and OpenAlex `search` match terms anywhere, and OpenAlex can match full text. Crossref uses fuzzy bibliographic matching and does not support Boolean operators. AMiner's free tier matches title and keywords and has a fixed relevance order. High-citation results can therefore include off-topic papers. Scan titles before delivering. When relevance is poor, explain the mismatch and offer a narrower query with extra terms such as `stock`, `return`, `investor`, or `market`, or add `--phrase` for OpenAlex, `--field title` for Crossref (still fuzzy), or the appropriate source-specific filters.

## Export and verify

Write the file in the folder the user is working in. Copy the template from `references/output-template.md` rather than inventing a layout. For arXiv lists, include `arXiv ID` and a `https://arxiv.org/abs/<id>` link instead of source, DOI, and citation columns. For OpenAlex lists, include `被引 (OpenAlex)` and `OpenAlex ID`, and build links as `https://openalex.org/<id>`. For Crossref lists, include `被引 (Crossref)` and the work type. For AMiner lists, include `被引区间 (AMiner)` and `AMiner ID`, and build links as `https://www.aminer.cn/pub/<id>`. For CNKI lists, use the detail link from the CSV, keep the authors and journal columns, and mark every live row with the retrieval date plus the source label 知网 CNKI; never label mock fixtures as live results.

Before finishing, verify:

- the exported row count matches the printed results;
- every row has a title and year, with `N/A` for missing fields;
- DOIs are lowercase and keep the `10.` prefix;
- the query string in the file matches what the script sent;
- citation numbers are labeled with their source (WOS, OpenAlex, Crossref, or the AMiner bucket);
- for CNKI, the CSV row count equals `counts.rows` in `my_cnki_status.json`, and any download has a matching `*.verify.json` plus a path in `downloads`;
- no API key appears anywhere in the file.

Never invent metadata. Report the output path and any relevance caveat in the final reply.

## Resources

- `references/api-notes.md`: endpoints, field prefixes, parameters, sort codes, browser selectors, quotas, and troubleshooting.
- `references/output-template.md`: the exact Markdown layout and field rules.
- `examples/usage.md`: worked requests for arXiv, top-cited WoS, OpenAlex without a key, Crossref metadata search, AMiner free-tier search, Chinese CNKI search, and a year-filtered export.
- `scripts/cnki_pdf_check.py`: PDF structure/page-count/title verification with XML-tail handling.
- `tests/fixtures/mock_cnki/` and `scripts/test_my_cnki_search.py`: offline browser fixtures and tests.
- `scripts/search_all.py`, `search_sources.py`, `search_pipeline.py`: unified API collection, raw preservation, conservative deduplication and batch comparison.
- `scripts/screen_papers.py` and `references/screening-criteria.example.json`: provisional screening and human audit, with no invented human approvals.
- `references/course-workflow.md`: reproducible commands, classroom deliverables and manual acceptance steps.
- `examples/trigger-cases.json`: three positive trigger variants and two exclusions; expected behavior only, not a claim that fresh-session or peer tests passed.
