"""通过 SerpAPI 检索 Google Scholar；无 key 时正常跳过。"""

import argparse
import re
import sys
import time
import urllib.parse

from paper_search_common import (
    RESULTS_DIR, SearchError, add_provenance, clean_text, configure_console,
    deduplicate, fetch_json, get_api_key, redact, utc_now, write_csv,
)

API_URL = "https://serpapi.com/search.json"


def fetch_page(query, start, api_key, limit=20):
    params = {"engine": "google_scholar", "q": query, "num": limit, "start": start, "api_key": api_key}
    data = fetch_json(API_URL + "?" + urllib.parse.urlencode(params), secrets=(api_key,))
    if data.get("error") or (data.get("search_metadata") or {}).get("status") == "Error":
        raise SearchError(redact(data.get("error") or "SerpAPI 检索失败", (api_key,)))
    if not isinstance(data.get("organic_results", []), list):
        raise SearchError("SerpAPI 返回结构异常：organic_results 应为数组。")
    return data


def parse_hit(hit):
    publication = hit.get("publication_info") or {}
    summary = clean_text(publication.get("summary"))
    year = re.search(r"\b(?:19|20)\d{2}\b", summary)
    cited = (hit.get("inline_links") or {}).get("cited_by") or {}
    return {
        "title": clean_text(hit.get("title")),
        "authors": "; ".join(clean_text(author.get("name")) for author in (publication.get("authors") or [])),
        "year": year.group() if year else "", "venue": summary,
        "source_id": hit.get("result_id", ""),
        "cited_by": cited.get("total", ""),  # total 是被引数；cites_id 是标识符。
        "snippet": clean_text(hit.get("snippet")),  # 检索片段不是完整摘要。
        "url": hit.get("link", ""),
    }


def main(argv=None):
    configure_console()
    parser = argparse.ArgumentParser(description="Google Scholar（SerpAPI）检索与 CSV 导出")
    parser.add_argument("--query", required=True)
    parser.add_argument("--pages", type=int, default=1, help="最多请求页数，默认 1，每页会消耗 API 额度")
    parser.add_argument("--limit", type=int, default=20, help="每页 1-20 条，默认 20")
    parser.add_argument("--output", default=RESULTS_DIR / "my_scholar.csv")
    args = parser.parse_args(argv)
    if not args.query.strip() or args.pages < 1 or not 1 <= args.limit <= 20:
        parser.error("query 不能为空，pages 至少为 1，limit 必须为 1-20")
    api_key = get_api_key("Serp_API_KEY", "SERPAPI_API_KEY")
    if not api_key:
        print("跳过 Google Scholar：未配置 Serp_API_KEY（也支持 SERPAPI_API_KEY）。请在根目录 .env 或环境变量中配置；未写入 CSV。")
        return 0
    try:
        rows = []
        for page in range(args.pages):
            data = fetch_page(args.query, page * args.limit, api_key, args.limit)
            hits = data.get("organic_results") or []
            retrieved_at = utc_now()
            for hit in hits:
                row = parse_hit(hit)
                if not row["title"]:
                    raise SearchError("Google Scholar 结果缺少标题。")
                rows.append(add_provenance(row, args.query, args.query, "google_scholar", retrieved_at))
            if len(hits) < args.limit or not (data.get("serpapi_pagination") or {}).get("next"):
                break
            if page + 1 < args.pages:
                time.sleep(1.1)
        rows = deduplicate(rows)
        output = write_csv(args.output, rows)
    except (SearchError, ValueError, OSError) as exc:
        print(f"错误：{redact(exc, (api_key,))}", file=sys.stderr)
        return 1
    for index, row in enumerate(rows, 1):
        print(f"[{index}] {row['title']}\n    Year: {row['year']}\n    Cited: {row['cited_by']}")
    print(f"导出 {len(rows)} 条文献：{output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
