"""统一入口的 API 适配层：复用既有客户端，返回未去重的标准记录。"""

import json
import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime

import my_aminer_search as aminer
import my_arxiv_search as arxiv
import my_crossref_search as crossref
import my_openalex_search as openalex
import my_scholar_search as scholar
import my_wos_search as wos
from paper_search_common import add_provenance, clean_text, get_api_key, normalize_doi, utc_now

SOURCES = ("arxiv", "scholar", "wos", "openalex", "crossref", "aminer")
KEY_NAMES = {"scholar": ("Serp_API_KEY", "SERPAPI_API_KEY"), "wos": ("WOS_API_KEY",), "aminer": ("AMINER_API_KEY",)}


def text(value):
    result = clean_text(value)
    return "" if result in {"N/A", "None"} else result


def reconstruct_abstract(index):
    """OpenAlex 倒排摘要按位置还原，不把标题或检索片段当摘要。"""
    if not isinstance(index, dict):
        return ""
    words = {}
    for word, positions in index.items():
        for position in positions or []:
            words[position] = word
    return " ".join(words[position] for position in sorted(words))


def collect(source, query, limit=20, from_year=None):
    """每源只取一页；返回 rows、命中总数、原始响应和安全的请求条件。"""
    key = get_api_key(*KEY_NAMES[source]) if source in KEY_NAMES else ""
    if source in KEY_NAMES and not key:
        return {"status": "skipped_missing_key", "reason": "未配置 " + KEY_NAMES[source][0], "rows": []}
    started_at = utc_now()
    actual_query = query
    total = None
    raw_format = "json"
    if source == "arxiv":
        params = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(arxiv.build_url(query, limit)).query))
        actual_query = params["search_query"]
        if from_year:
            actual_query += f" AND submittedDate:[{from_year}01010000 TO {datetime.now().year}12312359]"
            params["search_query"] = actual_query
        raw = arxiv.fetch(arxiv.API_URL + "?" + urllib.parse.urlencode(params))
        rows = arxiv.parse_entries(raw)[:limit]
        total_text = ET.fromstring(raw).findtext("{http://a9.com/-/spec/opensearch/1.1/}totalResults")
        total = int(total_text) if total_text and total_text.isdigit() else None
        raw = raw.decode("utf-8")
        raw_format = "xml"
    elif source == "scholar":
        # 年份过滤使用 Scholar 的 as_ylo；此适配器会记录完整请求条件。
        params = {"engine": "google_scholar", "q": query, "num": limit, "start": 0, "api_key": key}
        if from_year:
            params["as_ylo"] = from_year
        raw = scholar.fetch_json(scholar.API_URL + "?" + urllib.parse.urlencode(params), secrets=(key,))
        if raw.get("error"):
            raise ValueError(str(raw["error"]))
        if (raw.get("search_metadata") or {}).get("status") == "Error":
            raise ValueError("SerpAPI search status is Error")
        hits = raw.get("organic_results") or []
        if not isinstance(hits, list):
            raise ValueError("Scholar organic_results 不是数组")
        rows = [scholar.parse_hit(hit) for hit in hits[:limit]]
        total = (raw.get("search_information") or {}).get("total_results")
        actual_query = query + (f"; as_ylo={from_year}" if from_year else "")
    elif source == "wos":
        actual_query = wos.build_query(query, from_year)
        raw = wos.fetch_page(actual_query, 1, key, limit, "RS+D")
        rows = [wos.parse_hit(hit) for hit in raw["hits"][:limit]]
        total = (raw.get("metadata") or {}).get("total")
    elif source == "openalex":
        filter_text = openalex.build_filter(from_year)
        raw = openalex.fetch_page(query, 1, limit, None, filter_text, get_api_key("OPENALEX_API_KEY"))
        if not isinstance(raw.get("results"), list):
            raise ValueError("OpenAlex 返回结构异常：缺少 results")
        total = (raw.get("meta") or {}).get("count")
        actual_query = f"search={query}" + (f"; filter={filter_text}" if filter_text else "")
        rows = []
        for hit in raw["results"][:limit]:
            venue = (hit.get("primary_location") or {}).get("source") or {}
            rows.append({
                "title": text(hit.get("title")), "year": hit.get("publication_year", ""),
                "authors": "; ".join(text((author.get("author") or {}).get("display_name")) for author in hit.get("authorships") or []),
                "venue": text(venue.get("display_name")), "doi": normalize_doi(hit.get("doi")),
                "source_id": hit.get("id", ""), "url": hit.get("id", ""),
                "cited_by": hit.get("cited_by_count", ""),
                "work_type": "journal-article" if hit.get("type") == "article" and venue.get("type") == "journal" else hit.get("type", ""),
                "abstract": reconstruct_abstract(hit.get("abstract_inverted_index")),
            })
    elif source == "crossref":
        filter_text = crossref.build_filter(from_year, None)
        raw = crossref.fetch_page(query, "bibliographic", 1, limit, "relevance", "desc", filter_text, get_api_key("CROSSREF_MAILTO"))
        message = raw.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("items"), list):
            raise ValueError("Crossref 返回结构异常：缺少 message.items")
        total = message.get("total-results")
        actual_query = f"query.bibliographic={query}" + (f"; filter={filter_text}" if filter_text else "")
        rows = []
        for hit in message["items"][:limit]:
            rows.append({
                "title": text(crossref.clean_text((hit.get("title") or [""])[0])),
                "year": text(crossref.extract_year(hit)),
                "venue": text((hit.get("container-title") or [""])[0]),
                "doi": normalize_doi(hit.get("DOI")), "source_id": normalize_doi(hit.get("DOI")),
                "url": hit.get("URL", ""), "cited_by": hit.get("is-referenced-by-count", ""),
                "work_type": hit.get("type", ""),
                "abstract": text(crossref.clean_text(hit.get("abstract", ""))),
            })
    elif source == "aminer":
        years = aminer.build_year_params(None, from_year, None)
        raw = aminer.fetch_page(key, query, 1, limit, years)
        hits, total = aminer.parse_payload(raw)
        actual_query = query + (f"; year_from={from_year}" if from_year else "")
        rows = []
        for hit in hits[:limit]:
            paper_id = hit.get("id") or hit.get("paper_id") or ""
            rows.append({
                "title": text(aminer.clean_text(hit.get("title") or hit.get("title_zh"))),
                "authors": text(aminer.first_author_name(hit.get("first_author"))),
                "year": hit.get("year", ""), "venue": text(aminer.venue_name(hit.get("venue_name") or hit.get("venue"))),
                "doi": normalize_doi(hit.get("doi")), "source_id": paper_id,
                "url": "https://www.aminer.cn/pub/" + str(paper_id) if paper_id else "",
                "citation_bucket": str(hit["n_citation_bucket"]) if hit.get("n_citation_bucket") is not None else "",
            })
    else:
        raise ValueError("未知来源：" + source)
    retrieved_at = utc_now()
    for row in rows:
        if not row.get("title"):
            raise ValueError(source + " 结果缺少标题")
    return {
        "status": "success", "rows": [add_provenance(row, query, actual_query, source, retrieved_at) for row in rows],
        "total_reported": total, "raw": raw, "raw_format": raw_format,
        "started_at": started_at, "retrieved_at": retrieved_at,
    }
