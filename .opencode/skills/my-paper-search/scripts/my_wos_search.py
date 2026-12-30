"""WoS Starter API 检索与 CSV 导出；无 key 时正常跳过。"""

import argparse
import sys
import time
import urllib.parse
from datetime import datetime

from paper_search_common import (
    RESULTS_DIR, SearchError, add_provenance, clean_text, configure_console,
    deduplicate, fetch_json, get_api_key, normalize_doi, query_terms, redact,
    utc_now, write_csv,
)

API_URL = "https://api.clarivate.com/apis/wos-starter/v1/documents"
DEFAULT_LIMIT = 25
DEFAULT_SORT_FIELD = "RS+D"
PAGE_INTERVAL = 1.1


def build_query(text, from_year=None):
    terms = [term.replace('"', r'\"') for term in query_terms(text)]
    query = " AND ".join(f'TS=("{term}")' for term in terms)
    if from_year is not None:
        current_year = datetime.now().year
        if not 1 <= from_year <= current_year:
            raise ValueError(f"--from-year 必须在 1 到 {current_year} 之间")
        query += f" AND PY={from_year}-{current_year}"
    return query


def fetch_page(query, page, api_key, limit, sort_field):
    params = {"q": query, "db": "WOS", "limit": limit, "page": page, "sortField": sort_field}
    data = fetch_json(
        API_URL + "?" + urllib.parse.urlencode(params),
        headers={"X-ApiKey": api_key, "Accept": "application/json"},
        interval=PAGE_INTERVAL, secrets=(api_key,),
    )
    if not isinstance(data.get("hits"), list):
        raise SearchError("WoS 返回结构异常：缺少 hits 数组。")
    return data


def get_citations(hit):
    for citation in hit.get("citations") or []:
        if str(citation.get("db", "")).upper() == "WOS":
            return citation.get("count", "")
    return ""  # 免费试用计划不返回被引量，缺失不能记为 0。


def parse_hit(hit):
    source = hit.get("source") or {}
    identifiers = hit.get("identifiers") or {}
    return {
        "title": clean_text(hit.get("title")),
        "authors": "; ".join(clean_text(author.get("displayName")) for author in ((hit.get("names") or {}).get("authors") or [])),
        "year": source.get("publishYear", ""), "venue": source.get("sourceTitle", ""),
        "doi": normalize_doi(identifiers.get("doi")), "source_id": hit.get("uid", ""),
        "cited_by": get_citations(hit), "url": (hit.get("links") or {}).get("record", ""),
    }


def main(argv=None):
    configure_console()
    parser = argparse.ArgumentParser(description="Web of Science Starter 检索与 CSV 导出")
    parser.add_argument("--query", required=True, help="裸词按 AND 连接，双引号中的短语保持整体")
    parser.add_argument("--from-year", type=int)
    parser.add_argument("--pages", type=int, default=1)
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="每页 1-50 条，默认 25")
    parser.add_argument("--sort", default=DEFAULT_SORT_FIELD)
    parser.add_argument("--output", default=RESULTS_DIR / "my_wos.csv")
    args = parser.parse_args(argv)
    if args.pages < 1 or not 1 <= args.limit <= 50:
        parser.error("pages 至少为 1，limit 必须在 1 到 50 之间")
    try:
        query = build_query(args.query, args.from_year)
    except ValueError as exc:
        parser.error(str(exc))
    api_key = get_api_key("WOS_API_KEY")
    if not api_key:
        print("跳过 Web of Science：未配置 WOS_API_KEY。请在根目录 .env 或环境变量中配置；未写入 CSV。")
        return 0
    try:
        rows = []
        print(f"Query: {query}\nSort: {args.sort}")
        for page in range(1, args.pages + 1):
            data = fetch_page(query, page, api_key, args.limit, args.sort)
            hits = data["hits"]
            total = (data.get("metadata") or {}).get("total")
            if page == 1:
                print(f"Total: {total if total is not None else 'unknown'}")
            retrieved_at = utc_now()
            for hit in hits:
                row = parse_hit(hit)
                if not row["title"]:
                    raise SearchError("WoS 结果缺少标题。")
                rows.append(add_provenance(row, args.query, query, "wos", retrieved_at))
            if len(hits) < args.limit or (isinstance(total, int) and page * args.limit >= total):
                break
            if page < args.pages:
                time.sleep(PAGE_INTERVAL)
        rows = deduplicate(rows)
        output = write_csv(args.output, rows)
    except (SearchError, ValueError, OSError) as exc:
        print(f"错误：{redact(exc, (api_key,))}", file=sys.stderr)
        return 1
    for index, row in enumerate(rows, 1):
        print(f"[{index}] {row['title']}\n    Year: {row['year']}\n    Source: {row['venue']}\n    DOI: {row['doi']}\n    Cited (WOS): {row['cited_by']}")
    print(f"导出 {len(rows)} 条文献：{output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
