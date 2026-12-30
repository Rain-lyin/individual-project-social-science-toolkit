"""配置驱动的七来源研究检索编排：方向/语言查询 → API 批次 + CNKI 批次 → 聚合 → 去重/预筛/导出。

特性：
- 读取主题配置 JSON（如 configs/consumption-upgrading-research.json），不改源码即可换题。
- 每个查询单独落盘并支持断点复用：已有 run.json / cnki_status.json + CSV 默认直接复用，不重复消耗 API/浏览器。
- 单源失败不中断；CNKI 只对中文查询运行可见浏览器流程，验证码/登录由 --manual-timeout 等待人工处理。
- 聚合批次目录带时间戳，不覆盖历史；聚合后调用 deduplicate_literature / screen_literature / export_literature。

示例：
    python research_search.py --config configs/consumption-upgrading-research.json --directions A --languages en,zh --limit 10
    python research_search.py --config configs/consumption-upgrading-research.json --aggregate-only
"""

import argparse
import csv
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

from paper_search_common import CSV_FIELDS, PROJECT_ROOT, configure_console, utc_now, write_csv
from search_pipeline import RAW_FIELDS, run_search, save_json
from search_sources import SOURCES as API_SOURCES

SCRIPTS_DIR = Path(__file__).resolve().parent


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def resolve_config_path(value):
    path = Path(value)
    if not path.is_absolute():
        for base in (Path.cwd(), PROJECT_ROOT, SCRIPTS_DIR.parent):
            candidate = base / path
            if candidate.is_file():
                return candidate.resolve()
        path = SCRIPTS_DIR.parent / path
    return path.resolve()


def load_config(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def output_root_for(config, override=None):
    if override:
        root = Path(override)
        return root if root.is_absolute() else (Path.cwd() / root).resolve()
    configured = Path(config.get("output_dir") or "lesson2/my-paper-search-output")
    return (configured if configured.is_absolute() else PROJECT_ROOT / configured).resolve()


def selected_queries(config, directions=None, languages=None):
    chosen = []
    for direction, spec in config.get("directions", {}).items():
        if directions and direction not in directions:
            continue
        for language, queries in spec.get("queries", {}).items():
            if languages and language not in languages:
                continue
            for query in queries:
                chosen.append({"direction": direction, "language": language, **query})
    return chosen


def latest_subdir(base, pattern, marker):
    if not base.exists():
        return None
    candidates = sorted([p for p in base.glob(pattern) if p.is_dir() and (p / marker).is_file()])
    return candidates[-1] if candidates else None


def run_api_query(query, folder, api_sources, limit, from_year, force=False):
    cached = latest_subdir(folder, "api*", "run.json") if not force else None
    if cached is not None and (cached / "all_raw.csv").is_file():
        manifest = json.loads((cached / "run.json").read_text(encoding="utf-8-sig"))
        return cached, manifest, True
    target = folder / ("api" if not folder.exists() or not (folder / "api").exists() else f"api-retry-{utc_now().replace(':', '').replace('+', '')}")
    manifest = run_search(target, query["query"], api_sources, limit, from_year)
    return target, manifest, False


def run_cnki_query(query, folder, limit, from_year, detail, force=False, retry_cnki=False, manual_timeout=180, keep_open=60):
    marker = "cnki_status.json"
    cached = latest_subdir(folder, "cnki*", marker) if not force else None
    if cached is not None and (cached / "cnki.csv").is_file():
        status = json.loads((cached / marker).read_text(encoding="utf-8-sig"))
        if not (retry_cnki and status.get("status") in ("blocked", "error")):
            return cached, status, True
    name = "cnki" if not folder.exists() or not (folder / "cnki").exists() else f"cnki-retry-{utc_now().replace(':', '').replace('+', '')}"
    target = folder / name
    target.mkdir(parents=True, exist_ok=False)
    query_file = target / "query.txt"
    query_file.write_text(query["query"], encoding="utf-8")
    cmd = [
        sys.executable, "-X", "utf8", str(SCRIPTS_DIR / "my_cnki_search.py"),
        "--query-file", str(query_file), "--field", query.get("field", "SU"), "--limit", str(limit),
        "--pages", str(max(1, (limit + 19) // 20)), "--detail", detail, "--delay", "0.8",
        "--browser", "auto", "--manual-timeout", str(manual_timeout), "--keep-open-seconds", str(keep_open),
        "--output", str(target / "cnki.csv"), "--status-file", str(target / marker),
        "--pdf-dir", str(target / "pdfs"),
    ]
    if from_year:
        cmd += ["--from-year", str(from_year)]
    (target / "command.json").write_text(json.dumps([c.replace(sys.executable, "<python>") for c in cmd], ensure_ascii=False, indent=2), encoding="utf-8")
    completed = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    (target / "cnki_run.log").write_text((completed.stdout or "") + "\n" + (completed.stderr or ""), encoding="utf-8")
    if (target / marker).is_file():
        status = json.loads((target / marker).read_text(encoding="utf-8-sig"))
    else:
        status = {"source": "cnki", "status": "error", "errors": [f"CNKI 脚本退出码 {completed.returncode}，未生成状态文件"], "output_csv": str(target / "cnki.csv")}
        save_json(target / marker, status)
    return target, status, False


def load_historical(config):
    items = []
    for entry in config.get("historical_batches", []):
        base = Path(entry["path"])
        if not base.is_absolute():
            base = PROJECT_ROOT / base
        for rel in entry.get("files", []):
            path = base / rel
            items.append({"entry": entry, "path": path})
    return items


def cached_record_for(query, qdir, use_cnki):
    record = {"id": query["id"], "direction": query["direction"], "language": query["language"], "query": query["query"], "batches": []}
    cached_api = latest_subdir(qdir, "api*", "run.json")
    if cached_api and (cached_api / "all_raw.csv").is_file():
        manifest = json.loads((cached_api / "run.json").read_text(encoding="utf-8-sig"))
        record["api"] = {"dir": str(cached_api), "cached": True, "status": manifest.get("status"),
                         "raw_count": manifest.get("raw_count"), "unique_count": manifest.get("unique_count"),
                         "sources": {k: {"status": v.get("status"), "raw_count": v.get("raw_count"), "reason": v.get("reason", "")} for k, v in manifest.get("sources", {}).items()}}
        record["batches"].append({"kind": "api", "path": str(cached_api / "all_raw.csv"), "cached": True})
    if use_cnki and query["language"] == "zh":
        cached_cnki = latest_subdir(qdir, "cnki*", "cnki_status.json")
        if cached_cnki and (cached_cnki / "cnki.csv").is_file():
            status = json.loads((cached_cnki / "cnki_status.json").read_text(encoding="utf-8-sig"))
            record["cnki"] = {"dir": str(cached_cnki), "cached": True, "status": status.get("status"),
                              "raw_count": status.get("counts", {}).get("rows"), "mode": status.get("mode"),
                              "errors": status.get("errors", []), "manual_interventions": status.get("manual_interventions", [])}
            if status.get("status") in ("ok", "partial"):
                record["batches"].append({"kind": "cnki", "path": str(cached_cnki / "cnki.csv"), "cached": True})
    if not record["batches"]:
        return None
    return record


def aggregate(output_root, query_records, historical_items=None):
    raw_root = output_root / "raw-results"
    stamp = utc_now().replace(":", "").replace("-", "").replace("+", "Z")
    agg = raw_root / f"aggregate-{stamp}"
    agg.mkdir(parents=True, exist_ok=False)
    fields = list(CSV_FIELDS) + ["record_id", "direction", "language", "query_id", "work_type", "citation_bucket"]
    all_rows = []
    historical_summary = []
    for item in query_records:
        for sub in item["batches"]:
            csv_path = sub["path"]
            if not csv_path or not Path(csv_path).is_file():
                continue
            rows = read_csv(csv_path)
            for index, row in enumerate(rows, 1):
                record = {field: row.get(field, "") for field in fields}
                record["direction"] = item["direction"]
                record["language"] = item["language"]
                record["query_id"] = item["id"]
                original_id = row.get("record_id") or f"{row.get('source', 'src')}-{index:04d}"
                record["record_id"] = f"{item['id']}|{original_id}"
                all_rows.append(record)
    for hist in historical_items or []:
        entry = hist["entry"]
        path = hist["path"]
        if not path.is_file():
            historical_summary.append({"id": entry["id"], "path": str(path), "exists": False, "rows": 0})
            continue
        rows = read_csv(path)
        for index, row in enumerate(rows, 1):
            record = {field: row.get(field, "") for field in fields}
            record["direction"] = entry.get("direction", "")
            record["language"] = entry.get("language", "")
            record["query_id"] = entry["id"]
            original_id = row.get("record_id") or f"{row.get('source', 'src')}-{index:04d}"
            record["record_id"] = f"{entry['id']}|{original_id}"
            all_rows.append(record)
        historical_summary.append({"id": entry["id"], "label": entry.get("label", ""), "path": str(path), "exists": True, "rows": len(rows), "note": entry.get("note", "")})
    write_csv(agg / "all_raw.csv", all_rows, fields)
    per_source = Counter(row["source"] for row in all_rows)
    manifest = {
        "generated_at": utc_now(), "query_records": query_records, "historical_batches": historical_summary,
        "raw_count": len(all_rows), "per_source_raw": dict(per_source),
        "note": "仅聚合本次配置查询的成功/已缓存记录及配置声明的历史真实批次；失败来源保留在各查询子目录的 run.json/status 中。",
    }
    save_json(agg / "run.json", manifest)
    return agg, all_rows


def main(argv=None):
    configure_console()
    parser = argparse.ArgumentParser(description="主题配置驱动的七来源编排、断点复用、聚合与后处理")
    parser.add_argument("--config", required=True, help="主题配置 JSON 路径")
    parser.add_argument("--directions", help="逗号分隔，如 A,B；默认配置中的全部方向")
    parser.add_argument("--languages", help="逗号分隔，如 en,zh；默认全部语言")
    parser.add_argument("--sources", help="覆盖配置的来源列表，如 arxiv,scholar,wos,openalex,crossref,aminer,cnki")
    parser.add_argument("--limit", type=int, help="覆盖每源每查询条数（1-20）")
    parser.add_argument("--max-queries", type=int, help="最多执行前 N 个查询（控制配额）")
    parser.add_argument("--query-ids", help="逗号分隔，只执行指定查询 ID，如 A-en-1,B-zh-1")
    parser.add_argument("--output-dir", help="覆盖配置的输出根目录")
    parser.add_argument("--aggregate-only", action="store_true", help="不调用任何来源，仅聚合已缓存的查询结果并后处理")
    parser.add_argument("--no-postprocess", action="store_true", help="只聚合，不运行去重/预筛/导出")
    parser.add_argument("--force", action="store_true", help="忽略缓存重新运行 API 与 CNKI（会新建子目录，不覆盖）")
    parser.add_argument("--retry-cnki", action="store_true", help="仅在缓存 CNKI 状态为 blocked/error 时重试")
    parser.add_argument("--cnki-detail", choices=("all", "first", "none"), default="all")
    parser.add_argument("--manual-timeout", type=int, default=180)
    parser.add_argument("--keep-open", type=int, default=60)
    args = parser.parse_args(argv)

    config = load_config(resolve_config_path(args.config))
    output_root = output_root_for(config, args.output_dir)
    output_root.mkdir(parents=True, exist_ok=True)
    directions = [d.strip() for d in args.directions.split(",") if d.strip()] if args.directions else None
    languages = [l.strip() for l in args.languages.split(",") if l.strip()] if args.languages else None
    selected = selected_queries(config, directions, languages)
    if args.query_ids:
        wanted_ids = {q.strip() for q in args.query_ids.split(",") if q.strip()}
        selected = [q for q in selected if q["id"] in wanted_ids]
    if args.max_queries:
        selected = selected[: args.max_queries]
    if args.sources:
        wanted = [s.strip().lower() for s in args.sources.split(",") if s.strip()]
    else:
        wanted = list(config.get("sources") or (list(API_SOURCES) + ["cnki"]))
    api_sources = [s for s in wanted if s in API_SOURCES]
    use_cnki = "cnki" in wanted
    limit = args.limit or int(config.get("limit_per_source") or 10)
    if not 1 <= limit <= 20:
        parser.error("--limit 必须在 1-20 之间")
    from_year = config.get("from_year")
    queries_root = output_root / "raw-results" / "queries"
    query_records = []
    for query in selected:
        qdir = queries_root / query["id"]
        record = {"id": query["id"], "direction": query["direction"], "language": query["language"], "query": query["query"], "batches": []}
        is_zh = query["language"] == "zh"
        print(f"查询 {query['id']}: {query['query']}", flush=True)
        target = query.get("target")
        if target == "cnki":
            query_api_sources = []
        elif target in API_SOURCES:
            query_api_sources = [target]
        else:
            query_api_sources = api_sources
        if not args.aggregate_only and query_api_sources:
            api_dir, manifest, cached = run_api_query(query, qdir, query_api_sources, limit, from_year, force=args.force)
            record["api"] = {"dir": str(api_dir), "cached": cached, "status": manifest.get("status"),
                             "raw_count": manifest.get("raw_count"), "unique_count": manifest.get("unique_count"),
                             "sources": {k: {"status": v.get("status"), "raw_count": v.get("raw_count"), "reason": v.get("reason", "")} for k, v in manifest.get("sources", {}).items()}}
            record["batches"].append({"kind": "api", "path": str(api_dir / "all_raw.csv"), "cached": cached})
            print(f"  API: {manifest.get('status')} raw={manifest.get('raw_count')} (cached={cached})", flush=True)
        else:
            cached_api = latest_subdir(qdir, "api*", "run.json")
            if cached_api and (cached_api / "all_raw.csv").is_file():
                manifest = json.loads((cached_api / "run.json").read_text(encoding="utf-8-sig"))
                record["api"] = {"dir": str(cached_api), "cached": True, "status": manifest.get("status"),
                                 "raw_count": manifest.get("raw_count"), "unique_count": manifest.get("unique_count"),
                                 "sources": {k: {"status": v.get("status"), "raw_count": v.get("raw_count"), "reason": v.get("reason", "")} for k, v in manifest.get("sources", {}).items()}}
                record["batches"].append({"kind": "api", "path": str(cached_api / "all_raw.csv"), "cached": True})
            else:
                record["api"] = {"status": "未执行"}
        if not args.aggregate_only and use_cnki and is_zh:
            cnki_dir, status, cached = run_cnki_query(query, qdir, min(limit, 50), from_year, args.cnki_detail,
                                                      force=args.force, retry_cnki=args.retry_cnki,
                                                      manual_timeout=args.manual_timeout, keep_open=args.keep_open)
            csv_path = Path(status.get("output_csv") or (cnki_dir / "cnki.csv"))
            record["cnki"] = {"dir": str(cnki_dir), "cached": cached, "status": status.get("status"),
                              "raw_count": status.get("counts", {}).get("rows"), "mode": status.get("mode"),
                              "errors": status.get("errors", []), "manual_interventions": status.get("manual_interventions", [])}
            if csv_path.is_file() and status.get("status") in ("ok", "partial"):
                record["batches"].append({"kind": "cnki", "path": str(csv_path), "cached": cached})
            print(f"  CNKI: {status.get('status')} rows={status.get('counts', {}).get('rows')} (cached={cached})", flush=True)
        else:
            cached_cnki = latest_subdir(qdir, "cnki*", "cnki_status.json")
            if use_cnki and is_zh and cached_cnki and (cached_cnki / "cnki.csv").is_file():
                status = json.loads((cached_cnki / "cnki_status.json").read_text(encoding="utf-8-sig"))
                record["cnki"] = {"dir": str(cached_cnki), "cached": True, "status": status.get("status"),
                                  "raw_count": status.get("counts", {}).get("rows"), "mode": status.get("mode"),
                                  "errors": status.get("errors", []), "manual_interventions": status.get("manual_interventions", [])}
                if status.get("status") in ("ok", "partial"):
                    record["batches"].append({"kind": "cnki", "path": str(cached_cnki / "cnki.csv"), "cached": True})
        query_records.append(record)

    # 聚合时自动纳入配置中所有已有缓存的查询（即使本次只执行了部分查询），避免重复计费并保留已取得结果。
    covered = {item["id"] for item in query_records}
    for query in selected_queries(config, None, None):
        if query["id"] in covered:
            continue
        cached = cached_record_for(query, queries_root / query["id"], use_cnki)
        if cached:
            cached["added_from_cache_only"] = True
            query_records.append(cached)

    historical_items = load_historical(config)
    agg_dir, all_rows = aggregate(output_root, query_records, historical_items)
    print(f"聚合 {len(all_rows)} 条原始记录（含历史复用）→ {agg_dir}", flush=True)
    result = {"aggregate_dir": str(agg_dir), "raw_count": len(all_rows)}
    if not args.no_postprocess:
        from deduplicate_literature import deduplicate
        from screen_literature import screen
        from export_literature import export
        registry_cfg = config.get("identity_registry")
        registry_path = None
        if registry_cfg:
            registry_path = Path(registry_cfg)
            if not registry_path.is_absolute():
                registry_path = output_root / registry_path
        dedup = deduplicate(agg_dir / "all_raw.csv", config, output_root / "deduplication", identity_registry=registry_path)
        screening = screen(output_root / "deduplication" / "papers_unique.csv", config, output_root / "screening")
        export_path = output_root / "screening" / "screening_rules.csv"
        rows = read_csv(export_path)
        export(rows, output_root / "literature", "literature_all", title="文献总表（规则预筛后）")
        export(rows, output_root / "literature", "literature_included_pending", decisions="拟纳入", title="拟纳入候选（待人工复核）")
        result.update({"dedup": {k: dedup[k] for k in ["raw_records", "unique_papers_including_history", "new_vs_pools", "existing_in_pools", "suspected_duplicate_needs_review"]},
                       "screening": {k: screening[k] for k in ["proposed_decisions", "directions", "b_categories"]}})
    save_json(output_root / "raw-results" / "last_run_summary.json", {"finished_at": utc_now(), **result, "query_records": query_records})
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
