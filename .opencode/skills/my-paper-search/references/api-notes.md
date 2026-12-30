# API notes

## arXiv

- Endpoint: `https://export.arxiv.org/api/query`
- Params: `search_query`, `start` (0-based), `max_results` (default 10)
- Field prefixes: `ti` (title), `au` (author), `abs` (abstract), `co` (comment), `jr` (journal reference), `cat` (category), `rn` (report number), `id`, `all`
- Boolean operators: `AND`, `OR`, `ANDNOT`; group expressions with parentheses and wrap phrases in double quotes
- Response: Atom XML, namespace `http://www.w3.org/2005/Atom`; each paper is an `<entry>`
- Per entry: `<title>`, `<id>` (`http://arxiv.org/abs/<arxiv-id>`), `<published>` (first submission date; year = first 4 characters)
- Date filter: `submittedDate:[YYYYMMDDTTTT+TO+YYYYMMDDTTTT]`
- Request only what is needed and cache results; the API caps a single query at 30,000 records and 2,000 per slice
- Course CLI uses at most 100 per request and waits at least 3 seconds between retry attempts. Plain terms and phrases are accepted; use `--field` for the search field.
- Source: arXiv API User's Manual, sections 3.1.1 (Query Interface) and 5.1 (Query Construction)

## Web of Science Starter API

- Endpoint: `https://api.clarivate.com/apis/wos-starter/v1/documents` (note `apis`, not `api`)
- Auth header: `X-ApiKey`
- Params: `q` (required), `db=WOS`, `limit` 1..50, `page` (1-based), `sortField`
- Sort codes: `RS+D` relevance desc, `TC+D` times cited desc, `TC+A` asc, `PY+D` year desc, `LD+D` load date desc
- Response: `metadata {total, page, limit}` and `hits []`
- Hit fields: `title`, `source.publishYear`, `source.sourceTitle`, `identifiers.doi`, `citations[] {db, count}`
- Citation count: use the `citations` entry with `db == "WOS"`; some plans omit citation data
- Query field tags: `TI`, `AU`, `TS`, `SO`, `PY`, `DO`, `DT`, etc.; `TS` searches title, abstract, author keywords, and Keywords Plus
- Plain words: `TS=("word")`; combine with `AND`, `OR`, `NOT`
- `PY` searches both cover date and early-access date, so `publishYear` may not match the `PY` filter exactly
- Free Trial: 1 request/second and 50 requests/day, without citation counts; institutional plans differ. Sleep ~1.1 s between calls.
- Errors: 400 syntax, 401 bad or missing key, 404 not found, 5xx server

## OpenAlex

- Endpoint: `https://api.openalex.org/works`
- Auth: none required for basic use; optional `OPENALEX_API_KEY` sent as `Authorization: Bearer <key>` or `api_key` query parameter
- Params: `search`, `filter`, `sort`, `page` (1-based), `per-page` 1..100, `select`, `api_key`
- `search` matches titles, abstracts, full text, and keywords; supports Boolean operators and double-quoted phrases
- `filter` uses `attribute:value`; commas mean AND, `|` means OR, `!` negates; examples: `from_publication_date:2023-01-01`, `to_publication_date:2025-12-31`, `publication_year:2020-2024`, `cited_by_count:>100`, `is_oa:true`, `type:article`
- `sort`: `cited_by_count:desc`, `publication_date:desc`, `publication_year:desc`, `relevance_score:desc`; default is relevance when `search` is present; `relevance_score` requires a search
- Response: `meta {count, page, per_page}` and `results []`
- Work fields: `id` (`https://openalex.org/W...`), `doi` (`https://doi.org/...`), `title`, `publication_year`, `primary_location.source.display_name`, `cited_by_count`
- Citation ranking: use `sort=cited_by_count:desc`; the count is OpenAlex's, not WoS's
- No key: about 10 requests/second per IP and a limited daily budget; a free key gives 30 requests/second and 10x the daily budget; searches with more than 5 Boolean operators drop to 1 request/second
- Basic paging is limited to the first 10,000 results; `per-page` maximum is 100; cursor paging beyond page 1 needs a key
- `429` includes `Retry-After`; the daily budget resets at midnight UTC. Search calls cost about $1/1000, list+filter calls about $0.10/1000 (2026 pricing)
- Errors: 400 bad parameter or filter, 401 invalid key, 403 key not activated or plan restriction, 429 rate limit or daily budget

## Crossref

- Endpoint: `https://api.crossref.org/works`
- Auth: none required; include `mailto=<email>` and a descriptive `User-Agent` for the polite pool
- Pools and limits: public 5 requests/second with 1 concurrent request; polite 10 requests/second with 3 concurrent; Metadata Plus 150 requests/second
- Params: `query.bibliographic`, `query.title`, `query.author`, `query.container-title`, `query` (general), `rows` 1..1000, `offset`, `sort`, `order`, `select`, `mailto`
- `filter` uses `name:value`; commas mean AND; examples: `from-pub-date:2023-01-01`, `until-pub-date:2025-12-31`, `type:journal-article`, `has-abstract:1`, `has-orcid:1`, `issn:1234-5678`
- Sort: `relevance` (default), `is-referenced-by-count`, `published`, `published-print`, `published-online`, `issued`, `updated`, `deposited`, `indexed`, `references-count`; direction `asc` or `desc`
- The script maps `cited_by_count` to `is-referenced-by-count` and `publication_date` to `published`
- Response: `status`, `message-type`, `message.total-results`, `message.items []`
- Item fields: `DOI`, `title []`, `container-title []`, `issued.date-parts`, `is-referenced-by-count`, `type`, `URL`
- `is-referenced-by-count` only counts references deposited with Crossref; it can be lower than OpenAlex or WoS
- Crossref search is fuzzy bibliographic matching, not Boolean/full-text search; `query.title` and other field queries are also fuzzy, so scan titles and add filters
- `select` reduces payload; `cursor=*` and `next-cursor` support deep paging beyond the basic offset window
- Titles can contain JATS/HTML markup and entities; the script strips tags and decodes entities
- Errors: 400 bad parameter/filter/sort, 403 manually blocked, 429 rate limit, 503 temporary unavailability

## AMiner

- Official documentation: [AMiner API docs](https://open.aminer.cn/open/docs).
- Base URL: `https://datacenter.aminer.cn/gateway/open_platform`
- Free endpoint: `GET /api/paper/search`; paid Pro endpoint: `GET /api/paper/search/pro` (about ¥0.01/call)
- Auth: `AMINER_API_KEY` is required. The script reads the process environment first, then the root `.env`; it sends `Authorization: <token>` (not `Bearer`). Generate it at `https://open.aminer.cn/open/board?tab=control`.
- Required identity headers: `X-Platform` (`claude-code`, `cursor`, `codex`, `openclaw`, or `unknown`), `X-Skill-Name: aminer-academic-search`, and `X-Skill-Version` (the AMiner skill catalog version, currently `1.7.1`)
- Free params: `query` (required, title + keywords), `page` 1..10, `size` 1..20, and `year` or `year_from`/`year_to`; `year` cannot be combined with the range
- Free tier has no per-field search and no sort; results are relevance-ranked
- Response envelope: typically `code`, `success`, `data`, and `total`; `data` is usually an array, but the script also accepts `data.items`, `data.list`, or `data.results`
- Result fields: `id`, `title`, `title_zh`, `doi`, `first_author`, `n_citation_bucket`, `venue_name`, `year`
- `n_citation_bucket` values: `0`, `1-10`, `11-50`, `51-200`, `201-1000`, `1001-5000`, `5000+`; never treat a bucket as an exact citation count
- Pro adds per-field `title`/`keyword`/`abstract`/`author`/`org`/`venue`, `order=year|n_citation`, and `size` up to 100, but costs money; the bundled script does not call it
- Errors: 400 bad parameter, 401 missing/invalid/expired token, 403 insufficient balance or permission, 429 rate limit

## 知网 CNKI (browser-driven, not an API)

- Entry: `https://www.cnki.net/`; search box candidates include `#txtSearch` and `input[name='kw']`; search button `#btnSearch`, 检索 or 搜索, with Enter as fallback.
- `--field`: `SU` 主题, `TI` 篇名, `KY` 关键词, `AB` 摘要. The script records the query as `SU=<query>` in `search_query`.
- Result rows: `table.result-table-list tbody tr` with fallbacks; title `td.name a`, authors `td.author`, journal `td.source`, date `td.date`; next page `a#nxt`, `a.next` or 下一页.
- Detail pages may open in a new tab; abstract comes from `.abstract`/`#abstract` or the 摘要 text; DOI comes from a `10.xxxx/...` regex on the page. Missing values stay empty.
- `--limit` 1..50, `--pages` >= 1, `--detail all|first|none`, `--delay` seconds between detail visits.
- Manual-block signals check **visible** text only (`get_by_text(...).is_visible()`), because the results page hides captcha template text in the DOM; visible `input[placeholder*='验证码']` or `img[src*='captcha']` also counts. Screenshots land in `lesson2/my_cnki_debug/`.
- Use `--query-file <utf8.txt>` if the shell passes Chinese arguments as mojibake; it takes priority over `--query`.
- PDF: click the detail page's 下载/PDF下载 link inside `expect_download`; `pypdf` checks `%PDF-`, page count, and title overlap against page text plus metadata title (threshold 0.6). Bytes after the last `%%EOF` are flagged as `xml_tail`; parsing is retried on truncated bytes when needed.
- The persistent profile `lesson2/.cnki_browser_profile` keeps the user's session. Use existing access only; never enter, print, or save credentials.
- `--mock` serves `tests/fixtures/mock_cnki` over 127.0.0.1 so `download` attributes emit real download events; it never contacts CNKI.
- No stable public API or documented quota. The site is anti-bot sensitive: selectors are tried in order, delays are short, and a debug screenshot is saved when results do not load.

## Troubleshooting

- **401 Unauthorized**: check `WOS_API_KEY` or `AMINER_API_KEY` in the root `.env` or process environment; the process value takes priority. Never request keys in chat. For OpenAlex, `OPENALEX_API_KEY` is optional; remove it to fall back to anonymous access.
- **403 Forbidden (OpenAlex)**: the key is not activated or the plan does not allow the request; retry without the key.
- **403 Forbidden (Crossref)**: the client may have been manually blocked for misuse; stop retrying and check the request rate/contact address.
- **403 Forbidden (AMiner)**: the account has insufficient balance or the token lacks permission; do not retry blindly.
- **429 Too Many Requests**: wait at least 1 second, reduce `--pages`, and retry once. The WoS free plan allows about 50 requests/day; OpenAlex has a per-second limit and a daily budget; Crossref public/polite pools allow 5/10 requests per second.
- **400 Bad Request**: inspect the query sent by the script. Avoid unmatched quotes, stray Boolean operators, and malformed `filter` or `sort` values.
- **Timeout or connection error**: retry once, then report the failure with the command that was run.
- **Empty results**: remove the year filter, simplify the query, or try a broader term.
- **CNKI no result list / anti-bot page**: inspect `lesson2/my_cnki_debug/no_results_*.png`, retry with a smaller `--limit` and larger `--delay`, or use the already logged-in profile; do not guess metadata.
- **CNKI login/captcha/institution block**: complete it in the visible browser window; the script detects the change and continues. If it exits with code 2, the wait expired; rerun after finishing manual steps in the same profile.
- **CNKI download did not start**: the account may lack full-text permission; check the status JSON `downloads[].error`. A saved PDF with `ok=false` means structure/page/title verification failed; open `*.verify.json` for details.
- **Too many or off-topic results (OpenAlex)**: OpenAlex matches full text. Use `--phrase`, add a year filter, add a narrower term, or sort by citations only after scanning titles.
- **Too many or off-topic results (Crossref)**: Crossref relevance search is fuzzy. Use `--field title`, `--type journal-article`, a year filter, or a more specific query.
- **Low Crossref citation counts**: `is-referenced-by-count` only includes Crossref-deposited references; cross-check with OpenAlex or WoS instead of treating it as a complete count.
- **Missing citation counts**: some WoS plans omit `citations`; print `N/A` instead of guessing.
- **Missing DOI or source**: conference papers and preprints may lack one; print `N/A` rather than inventing a value.
- **AMiner citation bucket**: print the bucket string as-is and label it `被引区间 (AMiner)`; do not turn `51-200` into `51`, `200`, or an exact count.

## Output conventions

- Normalize titles: collapse newlines and repeated spaces.
- Lowercase DOIs; keep the `10.` prefix.
- arXiv IDs may include a version suffix (`v2`); preserve it.
- Preserve short OpenAlex IDs (`W...`) and build links as `https://openalex.org/<id>`.
- Preserve AMiner paper IDs and build links as `https://www.aminer.cn/pub/<id>`.
- Label citation counts by source: `被引 (WOS)`, `被引 (OpenAlex)`, or `被引 (Crossref)`; label AMiner buckets as `被引区间 (AMiner)`.
- Keep the Crossref work type (`journal-article`, `posted-content`, etc.) when exporting.
- For CNKI, keep the detail link from the CSV (`source_id` is the CNKI filename when available); missing fields stay empty in CSV and become `N/A` in Markdown.
- Never store API keys in output files or logs.
