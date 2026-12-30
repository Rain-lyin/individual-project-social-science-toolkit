"""arXiv 最小调用与带留痕 CSV 导出；从项目根目录或 lesson2 运行均可。"""

import argparse
import sys
import urllib.parse
import xml.etree.ElementTree as ET

from paper_search_common import (
    RESULTS_DIR, SearchError, add_provenance, clean_text, configure_console,
    deduplicate, fetch_bytes, normalize_doi, query_terms, utc_now, write_csv,
)

API_URL = "https://export.arxiv.org/api/query"
ATOM_NS = "{http://www.w3.org/2005/Atom}"
ARXIV_NS = "{http://arxiv.org/schemas/atom}"
DEFAULT_MAX_RESULTS = 20
MAX_RESULTS_LIMIT = 100  # 课程小批量上限，并非 API 的服务端上限。


def build_query(query, field="all"):
    terms = [term.replace('"', r'\"') for term in query_terms(query)]
    return " AND ".join(f'{field}:"{term}"' for term in terms)


def build_url(query, max_results, field="all"):
    params = {"search_query": build_query(query, field), "start": 0, "max_results": max_results}
    return API_URL + "?" + urllib.parse.urlencode(params)


def fetch(url):
    return fetch_bytes(url, interval=3.0)  # 包括失败重试在内，重试间隔至少 3 秒。


def parse_entries(xml_bytes):
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        raise SearchError("arXiv 返回的内容不是有效 Atom XML。") from None
    if root.tag != f"{ATOM_NS}feed":
        raise SearchError("arXiv 返回结构异常：缺少 Atom feed。")
    results = []
    for entry in root.findall(f"{ATOM_NS}entry"):
        entry_id = entry.findtext(f"{ATOM_NS}id", default="")
        title = clean_text(entry.findtext(f"{ATOM_NS}title"))
        if "/api/errors" in entry_id or title.casefold() == "error":
            raise SearchError("arXiv 拒绝了检索式：" + clean_text(entry.findtext(f"{ATOM_NS}summary")))
        arxiv_id = entry_id.rsplit("/abs/", 1)[-1]
        if not title or "/abs/" not in entry_id:
            raise SearchError("arXiv 文献缺少标题或有效 ID。")
        results.append({
            "title": title,
            "authors": "; ".join(clean_text(author.findtext(f"{ATOM_NS}name")) for author in entry.findall(f"{ATOM_NS}author")),
            "year": entry.findtext(f"{ATOM_NS}published", default="")[:4],
            "arxiv_id": arxiv_id, "source_id": arxiv_id,
            "doi": normalize_doi(entry.findtext(f"{ARXIV_NS}doi")),
            "abstract": clean_text(entry.findtext(f"{ATOM_NS}summary")),
            "url": "https://arxiv.org/abs/" + arxiv_id,
        })
    return results


def main(argv=None):
    configure_console()
    parser = argparse.ArgumentParser(description="检索 arXiv，打印标题并导出带留痕的 CSV")
    parser.add_argument("--query", required=True, help="裸词按 AND 连接；可在检索词内用双引号指定短语")
    parser.add_argument("--field", choices=["all", "ti", "abs", "au"], default="all", help="检索字段，默认 all")
    parser.add_argument("--max-results", type=int, default=DEFAULT_MAX_RESULTS, help="最多返回 1-100 条，默认 20")
    parser.add_argument("--output", default=RESULTS_DIR / "my_arxiv.csv", help="CSV 输出路径，默认 lesson2/my_arxiv.csv")
    args = parser.parse_args(argv)
    if not 1 <= args.max_results <= MAX_RESULTS_LIMIT:
        parser.error("--max-results 必须在 1 到 100 之间")
    try:
        search_query = build_query(args.query, args.field)
        entries = parse_entries(fetch(build_url(args.query, args.max_results, args.field)))[:args.max_results]
        retrieved_at = utc_now()
        rows = deduplicate([add_provenance(row, args.query, search_query, "arxiv", retrieved_at) for row in entries])
        output = write_csv(args.output, rows)
    except (SearchError, ValueError, OSError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    print(f"Query: {search_query}")
    for index, row in enumerate(rows, 1):
        print(f"[{index}] {row['title']}\n    Year: {row['year']}\n    arXiv ID: {row['arxiv_id']}")
    print(f"导出 {len(rows)} 条文献：{output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())