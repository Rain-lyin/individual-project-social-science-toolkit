import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

from paper_search_common import configure_console, get_api_key, redact

API_URL = "https://datacenter.aminer.cn/gateway/open_platform/api/paper/search"
DEFAULT_LIMIT = 10
LIMIT_MAX = 20
PAGE_MAX = 10
TIMEOUT = 30
RETRIES = 3
PAGE_INTERVAL = 0.25
RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}
AMINER_SKILL_NAME = "aminer-academic-search"
AMINER_SKILL_VERSION = "1.7.1"


def detect_platform():
    explicit = (os.environ.get("AMINER_SKILL_RUNTIME") or "").strip().lower().replace("_", "-")
    if explicit:
        return explicit
    if os.environ.get("CLAUDE_CODE") or os.environ.get("CLAUDECODE") or os.environ.get("CLAUDE_PROJECT_DIR"):
        return "claude-code"
    if os.environ.get("CURSOR_TRACE_ID") or os.environ.get("CURSOR_AGENT"):
        return "cursor"
    if os.environ.get("CODEX_HOME") or os.environ.get("CODEX_CLI"):
        return "codex"
    if os.environ.get("OPENCLAW") or os.environ.get("OPENCLAW_HOME"):
        return "openclaw"
    return "unknown"


def clean_text(value):
    if value is None:
        return "N/A"
    text = re.sub(r"<[^>]+>", "", str(value))
    text = " ".join(text.split())
    return text or "N/A"


def normalize_doi(value):
    if not value:
        return "N/A"
    doi = str(value).strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "http://dx.doi.org/"):
        if doi.startswith(prefix):
            doi = doi[len(prefix):]
            break
    return doi or "N/A"


def first_author_name(value):
    if isinstance(value, dict):
        return clean_text(value.get("name") or value.get("name_zh"))
    return clean_text(value)


def venue_name(value):
    if isinstance(value, dict):
        return clean_text(value.get("name") or value.get("name_en") or value.get("name_zh"))
    return clean_text(value)


def build_year_params(year, from_year, to_year):
    current_year = datetime.now().year
    if year is not None:
        if from_year is not None or to_year is not None:
            raise ValueError("--year cannot be combined with --from-year or --to-year")
        if not 1 <= year <= current_year + 1:
            raise ValueError(f"--year must be between 1 and {current_year + 1}")
        return {"year": year}
    params = {}
    if from_year is not None:
        if not 1 <= from_year <= current_year + 1:
            raise ValueError(f"--from-year must be between 1 and {current_year + 1}")
        params["year_from"] = from_year
    if to_year is not None:
        if not 1 <= to_year <= current_year + 1:
            raise ValueError(f"--to-year must be between 1 and {current_year + 1}")
        params["year_to"] = to_year
    if from_year is not None and to_year is not None and from_year > to_year:
        raise ValueError("--from-year cannot be greater than --to-year")
    return params


def fetch_page(api_key, query, page, limit, year_params):
    params = {"query": query, "page": page, "size": limit}
    params.update(year_params)
    url = API_URL + "?" + urllib.parse.urlencode(params)
    headers = {
        "Authorization": api_key,
        "Accept": "application/json",
        "X-Platform": detect_platform(),
        "X-Skill-Name": AMINER_SKILL_NAME,
        "X-Skill-Version": AMINER_SKILL_VERSION,
        "User-Agent": "my-paper-search/1.5.1",
    }
    last_error = None
    for attempt in range(1, RETRIES + 1):
        try:
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code in RETRYABLE_STATUS and attempt < RETRIES:
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                wait = int(retry_after) if retry_after and retry_after.isdigit() else 2 ** (attempt - 1)
                time.sleep(max(wait, 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            if attempt < RETRIES:
                time.sleep(2 ** (attempt - 1))
    raise RuntimeError(f"network request failed after {RETRIES} attempts: {last_error}")


def parse_payload(payload):
    if not isinstance(payload, dict):
        raise ValueError("unexpected response format")
    code = payload.get("code")
    if payload.get("success") is False or (code is not None and code not in (0, 200)):
        message = payload.get("msg") or payload.get("message") or payload.get("error") or "unknown API error"
        raise ValueError(f"AMiner API error (code={code}): {message}")
    data = payload.get("data")
    total = payload.get("total")
    if isinstance(data, dict):
        items = data.get("items") or data.get("list") or data.get("results") or []
        if total is None:
            total = data.get("total")
    elif isinstance(data, list):
        items = data
    else:
        items = []
    if not isinstance(items, list):
        items = []
    return items, total


def error_detail(exc, api_key=""):
    try:
        body = exc.read().decode("utf-8", errors="replace")
    except Exception:
        return ""
    return " ".join(redact(body, (api_key,)).split())[:300]


def main(argv=None):
    configure_console()
    parser = argparse.ArgumentParser(description="Search AMiner papers and print metadata")
    parser.add_argument("--query", required=True, help="search text matched against title and keywords")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="results per page, 1-20, default 10")
    parser.add_argument("--pages", type=int, default=1, help="number of pages to fetch, 1-10, default 1")
    parser.add_argument("--year", type=int, help="exact publication year")
    parser.add_argument("--from-year", type=int, help="only keep papers published in or after this year")
    parser.add_argument("--to-year", type=int, help="only keep papers published in or before this year")
    args = parser.parse_args(argv)

    api_key = get_api_key("AMINER_API_KEY")
    if not api_key:
        print("错误：未配置 AMINER_API_KEY。请在项目根目录 .env 的 AMINER_API_KEY= 后填写密钥并保存，或设置同名环境变量。", file=sys.stderr)
        return 1
    query = args.query.strip()
    if not query:
        print("Error: --query cannot be empty", file=sys.stderr)
        return 1
    if not 1 <= args.limit <= LIMIT_MAX:
        print(f"Error: --limit must be between 1 and {LIMIT_MAX}", file=sys.stderr)
        return 1
    if not 1 <= args.pages <= PAGE_MAX:
        print(f"Error: --pages must be between 1 and {PAGE_MAX}", file=sys.stderr)
        return 1
    try:
        year_params = build_year_params(args.year, args.from_year, args.to_year)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Query: {query}")
    print(f"Year filter: {year_params or 'none'}")
    print("API: AMiner Paper Search (free)")
    print("Sort: relevance (fixed at this API tier)")

    for page in range(1, args.pages + 1):
        try:
            payload = fetch_page(api_key, query, page, args.limit, year_params)
        except urllib.error.HTTPError as exc:
            detail = error_detail(exc, api_key)
            if exc.code == 401:
                print("Error: AMiner token is missing, invalid, or expired (401)", file=sys.stderr)
            elif exc.code == 403:
                print(f"Error: AMiner permission denied or insufficient balance (403){': ' + detail if detail else ''}", file=sys.stderr)
            elif exc.code == 429:
                print("Error: AMiner rate limit reached (429); retry later", file=sys.stderr)
            elif exc.code == 400:
                print(f"Error: AMiner rejected the query (400){': ' + detail if detail else ''}", file=sys.stderr)
            else:
                print(f"Error: AMiner HTTP {exc.code}{': ' + detail if detail else ''}", file=sys.stderr)
            return 1
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            print(f"Error: network request failed: {redact(exc, (api_key,))}", file=sys.stderr)
            return 1
        except RuntimeError as exc:
            print(f"Error: {redact(exc, (api_key,))}", file=sys.stderr)
            return 1
        except json.JSONDecodeError:
            print("Error: AMiner returned invalid JSON", file=sys.stderr)
            return 1

        try:
            items, total = parse_payload(payload)
        except ValueError as exc:
            print(f"Error: {redact(exc, (api_key,))}", file=sys.stderr)
            return 1
        if page == 1:
            print(f"Total: {total if total is not None else 'N/A'}")
        base = (page - 1) * args.limit
        for offset, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                continue
            title = clean_text(item.get("title") or item.get("title_zh"))
            year = item.get("year")
            year = year if year not in (None, "") else "N/A"
            source = venue_name(item.get("venue_name") or item.get("venue"))
            doi = normalize_doi(item.get("doi"))
            author = first_author_name(item.get("first_author"))
            bucket = item.get("n_citation_bucket")
            bucket = "N/A" if bucket in (None, "") else str(bucket)
            paper_id = item.get("id") or item.get("paper_id") or "N/A"
            print(f"[{base + offset}] {title}")
            print(f"    Year: {year}")
            print(f"    Venue: {source}")
            print(f"    First author: {author}")
            print(f"    DOI: {doi}")
            print(f"    Cited (AMiner bucket): {bucket}")
            print(f"    AMiner ID: {paper_id}")
        if len(items) < args.limit:
            break
        if page < args.pages:
            time.sleep(PAGE_INTERVAL)
    return 0


if __name__ == "__main__":
    sys.exit(main())
