"""保存检索原始记录、保守去重与批次覆盖对比；不作科研纳排决定。"""

import csv
import json
import re
from collections import Counter
from pathlib import Path

from paper_search_common import CSV_FIELDS, clean_text, get_api_key, normalize_doi, redact, utc_now, write_csv
from search_sources import collect

RAW_FIELDS = CSV_FIELDS + ["citation_bucket", "work_type", "record_id", "paper_id", "matched_by"]
UNIQUE_FIELDS = RAW_FIELDS + ["sources", "record_ids"]
SENSITIVE_KEYS = {"api_key", "apikey", "authorization", "access_token", "token", "password", "secret"}


def sanitize(value, secrets):
    if isinstance(value, dict):
        return {key: "[REDACTED]" if str(key).lower() in SENSITIVE_KEYS else sanitize(item, secrets) for key, item in value.items()}
    if isinstance(value, list):
        return [sanitize(item, secrets) for item in value]
    if isinstance(value, str):
        result = redact(value, secrets)
        return re.sub(r"(?i)([?&](?:api_key|access_token|token)=)[^&\s\"<>]*", r"\1[REDACTED]", result)
    return value


def save_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def identity(row):
    doi = normalize_doi(row.get("doi"))
    if not doi.startswith("10."):
        doi = ""
    arxiv = row.get("arxiv_id") or ""
    if not arxiv:
        match = re.search(r"(?:arxiv\.org/(?:abs|pdf)/|10\.48550/arxiv\.)([^?#\s]+)", doi or row.get("url", ""), re.I)
        if match:
            arxiv = match.group(1)
    arxiv = re.sub(r"v\d+$", "", arxiv.removesuffix(".pdf"))
    title = "".join(char for char in clean_text(row.get("title")).casefold() if char.isalnum())
    return doi, arxiv, title


def cluster_rows(rows):
    """先匹配 DOI，再 arXiv ID，最后精确规范化题名；强标识冲突时保留分开。"""
    rows = [dict(row) for row in rows]
    parents = list(range(len(rows)))
    ids = [identity(row) for row in rows]
    doi_sets = [{item[0]} if item[0] else set() for item in ids]
    arxiv_sets = [{item[1]} if item[1] else set() for item in ids]
    methods = {}

    def root(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    edges = []
    for left, a in enumerate(ids):
        for right in range(left + 1, len(ids)):
            b = ids[right]
            if a[0] and a[0] == b[0]:
                edges.append((0, left, right, "doi"))
            elif a[1] and a[1] == b[1]:
                edges.append((1, left, right, "arxiv_id"))
            elif a[2] and len(a[2]) >= 12 and a[2] == b[2]:
                # 年份偏差可能来自预印本/在线发表；相差过大时交给人工判断。
                years = [str(rows[index].get("year", "")) for index in [left, right]]
                if all(year.isdigit() for year in years) and abs(int(years[0]) - int(years[1])) > 1:
                    continue
                edges.append((2, left, right, "normalized_title"))
    for priority, left, right, method in sorted(edges):
        a, b = root(left), root(right)
        if a == b:
            continue
        if doi_sets[a] and doi_sets[b] and doi_sets[a].isdisjoint(doi_sets[b]):
            continue
        if priority > 0 and arxiv_sets[a] and arxiv_sets[b] and arxiv_sets[a].isdisjoint(arxiv_sets[b]):
            continue
        parents[b] = a
        doi_sets[a].update(doi_sets[b])
        arxiv_sets[a].update(arxiv_sets[b])
        methods[right] = method
    groups = {}
    for index in range(len(rows)):
        groups.setdefault(root(index), []).append(index)
    unique = []
    for number, indexes in enumerate(groups.values(), 1):
        paper_id = f"P{number:04d}"
        for index in indexes:
            rows[index]["paper_id"] = paper_id
            rows[index]["matched_by"] = methods.get(index, "representative" if index == indexes[0] else "cluster")
        # 选择字段较完整的实际记录；不混合不同来源的被引量。
        best = max(indexes, key=lambda i: sum(bool(rows[i].get(field)) for field in ["doi", "abstract", "authors", "venue", "url"]))
        canonical = dict(rows[best])
        canonical["sources"] = ";".join(sorted({rows[i]["source"] for i in indexes}))
        canonical["record_ids"] = ";".join(rows[i]["record_id"] for i in indexes)
        unique.append(canonical)
    return rows, unique


def markdown_cell(value):
    return str(value if value is not None else "未提供").replace("|", "\\|").replace("\n", " ")


def write_comparison(folder, manifest, rows, unique):
    sources = manifest["requested_sources"]
    lines = [
        "# 文献来源实测对比", "", f"- 原检索词：`{manifest['query']}`",
        f"- 批次开始：{manifest['started_at']}", f"- 每源最多：{manifest['limit_per_source']} 条",
        "- 各 API 的分词、字段和排序不同；同一关键词不代表完全相同检索语义。",
        "- 以下独有数量仅针对本批次已成功获取的样本，不代表整个数据库的覆盖率。", "",
        "| 来源 | 状态 | API 报告命中数 | 原始条数 | 去重论文数 | 有精确被引数 | 有被引区间 | 有完整摘要 | 本批次独有 |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for source in sources:
        status = manifest["sources"][source]
        selected = [row for row in rows if row["source"] == source]
        ids = {row["paper_id"] for row in selected}
        exclusive = [row for row in unique if row["sources"] == source]
        values = [source, status["status"], status.get("total_reported"), len(selected), len(ids),
                  sum(row.get("cited_by") not in (None, "") for row in selected),
                  sum(bool(row.get("citation_bucket")) for row in selected),
                  sum(bool(row.get("abstract")) for row in selected), len(exclusive)]
        if status["status"] != "success":
            values[2:] = ["未调用/未完成"] * 7
        lines.append("| " + " | ".join(markdown_cell(value) for value in values) + " |")
    lines += ["", "## 各源在本批次的独有文献举例", ""]
    for source in sources:
        exclusive = [row for row in unique if row["sources"] == source]
        lines.append(f"- {source}：" + ("；".join(row["title"] for row in exclusive[:3]) if exclusive else "未取得独有记录或来源未完成"))
    lines += ["", "## 去重与统计口径", "",
              "- 顺序：DOI → 去版本 arXiv ID → 精确规范化题名；不同 DOI 等强标识冲突时不自动合并。",
              "- 保留所有原始记录在 all_raw.csv；papers_unique.csv 仅用于去重后的阅读清单。初筛原料使用 all_raw.csv。",
              "- 不对模糊近似题名自动合并；书籍版本、译名、年份差异和潜在重复仍需人工核查。",
              "- AMiner 被引区间单列，不换算为精确被引次数；不同来源的被引数不直接作同口径比较。",
              "- Crossref 当前客户端只请求部分字段，摘要缺失反映本次导出，不表示 Crossref 永远不提供摘要。",
              "- API 报告总数可能为估计、截断上限或随时间变化；实际保存条数以原始 CSV 为准。", ""]
    for source in sources:
        entry = manifest["sources"][source]
        if entry.get("reason"):
            lines.append(f"- {source}：{entry['reason']}")
    (Path(folder) / "comparison.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_search(folder, query, sources, limit=20, from_year=None, collector=collect):
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "raw").mkdir()
    secrets = [get_api_key(*names) for names in [("Serp_API_KEY", "SERPAPI_API_KEY"), ("WOS_API_KEY",), ("AMINER_API_KEY",), ("OPENALEX_API_KEY",)]]
    manifest = {"query": query, "requested_sources": sources, "limit_per_source": limit,
                "from_year": from_year, "started_at": utc_now(), "sources": {}}
    raw_rows = []
    for source in sources:
        print(f"查询 {source}…", flush=True)
        try:
            result = collector(source, query, limit, from_year)
            # 在任何写盘前对响应及标准记录统一脱敏。
            result = sanitize(result, secrets)
            rows = result.pop("rows", [])
            raw = result.pop("raw", None)
            if raw is not None:
                raw_path = folder / "raw" / (source + "." + result.get("raw_format", "json"))
                if result.get("raw_format") == "xml":
                    raw_path.write_text(raw, encoding="utf-8")
                else:
                    save_json(raw_path, raw)
            for number, row in enumerate(rows, 1):
                row["record_id"] = f"{source}-{number:04d}"
            if result["status"] == "success":
                write_csv(folder / (source + ".raw.csv"), rows, RAW_FIELDS)
            raw_rows.extend(rows)
            result["raw_count"] = len(rows)
            manifest["sources"][source] = result
        except Exception as exc:
            # 个别来源失败保留其他来源；不把错误当零命中成功。
            reason = sanitize(str(exc), secrets)
            manifest["sources"][source] = {"status": "failed", "reason": reason, "raw_count": 0}
        print(f"{source}: {manifest['sources'][source]['status']} ({manifest['sources'][source]['raw_count']} 条)", flush=True)
        save_json(folder / "run.json", manifest)
    grouped, unique = cluster_rows(raw_rows)
    write_csv(folder / "all_raw.csv", grouped, RAW_FIELDS)
    write_csv(folder / "papers_unique.csv", unique, UNIQUE_FIELDS)
    manifest.update({"finished_at": utc_now(), "raw_count": len(grouped), "unique_count": len(unique),
                     "status": "complete" if all(item["status"] == "success" for item in manifest["sources"].values()) else "partial"})
    save_json(folder / "run.json", manifest)
    write_comparison(folder, manifest, grouped, unique)
    return manifest
