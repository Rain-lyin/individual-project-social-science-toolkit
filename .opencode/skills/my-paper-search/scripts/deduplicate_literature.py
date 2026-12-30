"""跨源、跨批次文献去重：保留原始记录，区分多源同文献、版本、疑似重复与历史池重复。

用法：
    python deduplicate_literature.py --input all_raw.csv --config configs/topic.json --output-dir out/

设计原则：
- 强标识优先：规范化 DOI（排除 arXiv DOI 冲突）→ 去版本 arXiv ID → 精确规范化题名+年份（相差<=1）。
- 不同非 arXiv DOI 永不自动合并；题名完全相同但 DOI 不同记为疑似冲突，交人工判断。
- 题名精确相同但年份相差 >1 或预印本/正式版差异记为“同论文不同版本”关系，不自动合并计数。
- 与历史文献池（如 23 篇）和 RAG 库（如 8 篇）逐一比对，输出全新/已有/疑似待确认及匹配依据。
- 不删除任何原始记录，不修改历史文件。中文译名无法跨语言自动匹配，报告中明确提示人工核查。
"""

import argparse
import csv
import difflib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from paper_search_common import PROJECT_ROOT, configure_console, normalize_doi, utc_now, write_csv
from search_pipeline import RAW_FIELDS, save_json

EXTRA_FIELDS = [
    "paper_id", "sources", "record_ids", "source_count", "cluster_size",
    "duplicate_type", "match_basis",
    "history_status", "in_review_pool", "in_rag_library", "matched_pool_ids",
    "history_match_basis", "history_match_note",
    "version_relations", "suspected_duplicates",
    "identity_basis", "identity_status",
]

IDENTITY_REGISTRY_FIELDS = [
    "paper_id", "doi", "alt_dois", "arxiv_id", "alt_arxiv_ids",
    "normalized_title", "title", "authors", "year",
    "identity_status", "identity_basis", "first_seen", "last_seen", "sources_last",
]


def norm_title(value):
    """NFKC + casefold + 去变音 + 仅保留字母数字（含中文），得到严格题名键。"""
    text = unicodedata.normalize("NFKC", str(value or ""))
    text = "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch))
    return "".join(ch for ch in text.casefold() if ch.isalnum())


def valid_doi(value):
    doi = normalize_doi(value)
    return doi if doi.startswith("10.") else ""


def extract_arxiv(row):
    arxiv = str(row.get("arxiv_id") or "").strip()
    doi = valid_doi(row.get("doi"))
    url = str(row.get("url") or "")
    if not arxiv and doi.startswith("10.48550/arxiv."):
        arxiv = doi.split("10.48550/arxiv.", 1)[1]
    if not arxiv:
        match = re.search(r"arxiv\.org/(?:abs|pdf)/([^?#\s]+)", url, re.I)
        if match:
            arxiv = match.group(1)
    return re.sub(r"v\d+$", "", arxiv.removesuffix(".pdf")).lower()


def is_preprint(row):
    doi = valid_doi(row.get("doi"))
    kind = str(row.get("work_type") or "").lower()
    return bool(extract_arxiv(row)) or doi.startswith("10.48550/arxiv.") or kind in {"preprint", "posted-content"}


def first_author_segment(value):
    """取第一作者段：去掉 Google Scholar 的 “- 期刊/年份” 尾注，按分号/逗号切分。"""
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    text = re.split(r"\s[-–—]\s", text)[0]
    return re.split(r"[;；,，]", text)[0].strip()


def first_author(value):
    part = first_author_segment(value)
    return "".join(ch for ch in part if ch.isalnum())


def author_compatible(a, b):
    """两位作者都缺失或可对应即兼容；能识别 “B Li” 与 “Bowen Li” 的缩写-全名，但不同名首字母冲突则拒绝。"""
    if not a or not b:
        return True
    ca, cb = first_author(a), first_author(b)
    if not ca or not cb:
        return True
    if ca == cb or ca in cb or cb in ca:
        return True
    ta = re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]+", first_author_segment(a))
    tb = re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]+", first_author_segment(b))
    if len(ta) >= 2 and len(tb) >= 2:
        shared = [t for t in ta if t in tb and len(t) >= 2]
        if shared:
            rest_a = [t for t in ta if t not in shared]
            rest_b = [t for t in tb if t not in shared]
            if rest_a and rest_b:
                return rest_a[0][0] == rest_b[0][0]
            return True
        return False
    # 中文姓名或无法切分时的保守回退。
    return ca[:2] == cb[:2]


def parse_year(value):
    text = str(value or "").strip()
    match = re.search(r"(19|20)\d{2}", text)
    return int(match.group(0)) if match else None


def load_reference_pools(config):
    pools = []
    for spec in config.get("reference_pools", []):
        path = Path(spec["path"])
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        entries = []
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            if spec.get("format") == "dict_papers":
                records = list((data.get("papers") or {}).values())
            else:
                records = data if isinstance(data, list) else list((data.get("papers") or values()) if isinstance(data, dict) else [])
            for record in records:
                entries.append({
                    "pool": spec["id"], "pool_label": spec.get("label", spec["id"]),
                    "id": str(record.get(spec.get("id_field", "id"), "")),
                    "title": str(record.get(spec.get("title_field", "title"), "")),
                    "authors": str(record.get(spec.get("authors_field", "authors"), "")),
                    "year": parse_year(record.get(spec.get("year_field", "year"))),
                    "doi": valid_doi(record.get(spec.get("doi_field", "doi"))),
                })
        pools.append({"spec": spec, "path": str(path), "exists": path.is_file(), "entries": entries})
    return pools


def match_pool(paper, pools):
    """返回 (status, matches)；status ∈ {existing, suspected, new}。"""
    matches = []
    p_title = norm_title(paper.get("title"))
    p_doi = valid_doi(paper.get("doi"))
    p_arxiv = extract_arxiv(paper)
    p_year = parse_year(paper.get("year"))
    p_author = first_author(paper.get("authors"))
    for pool in pools:
        for entry in pool["entries"]:
            e_title = norm_title(entry["title"])
            if not (p_title or p_doi):
                continue
            basis = ""
            similarity = 0.0
            match_type = "existing_in_pool"
            note = ""
            year_diff = None
            if p_doi and entry["doi"] and p_doi == entry["doi"]:
                basis = "doi"
            elif p_arxiv and entry["doi"].startswith("10.48550/arxiv.") and p_arxiv == entry["doi"].split("10.48550/arxiv.", 1)[1]:
                basis = "arxiv_id"
            elif p_title and e_title and p_title == e_title:
                year_diff = abs(p_year - entry["year"]) if (p_year and entry["year"]) else None
                if year_diff is not None and year_diff > 1:
                    basis = "exact_title_year_diff"
                    match_type = "same_work_different_version"
                    note = f"题名完全一致，年份相差 {year_diff} 年，可能是预印本/正式版本或转载"
                elif (p_doi and entry["doi"] and p_doi != entry["doi"]
                      and not p_doi.startswith("10.48550/arxiv.") and not entry["doi"].startswith("10.48550/arxiv.")):
                    basis = "exact_title_doi_conflict"
                    match_type = "suspected_duplicate_needs_review"
                    note = f"题名完全一致但 DOI 不同（{p_doi} vs {entry['doi']}），需人工确认是否同一论文或重复登记"
                elif not author_compatible(paper.get("authors"), entry["authors"]):
                    basis = "exact_title_author_conflict"
                    match_type = "suspected_duplicate_needs_review"
                    note = "题名完全一致但第一作者不同，需人工确认是否同名或同名不同文"
                else:
                    basis = "exact_title"
            elif p_title and e_title and min(len(p_title), len(e_title)) >= 8:
                similarity = difflib.SequenceMatcher(None, p_title, e_title).ratio()
                if similarity >= 0.92:
                    year_diff = abs(p_year - entry["year"]) if (p_year and entry["year"]) else None
                    author_ok = author_compatible(paper.get("authors"), entry["authors"])
                    if (year_diff is None or year_diff <= 1) and author_ok:
                        basis = "near_title_high_similarity"
                        match_type = "suspected_duplicate_needs_review"
                        note = f"题名相似度 {similarity:.3f}" + (f"，年份差 {year_diff}" if year_diff is not None else "")
            if basis:
                matches.append({
                    "pool": pool["spec"]["id"], "pool_label": pool["spec"].get("label", pool["spec"]["id"]),
                    "pool_id": entry["id"], "pool_title": entry["title"], "pool_year": entry["year"] or "",
                    "pool_doi": entry["doi"], "match_basis": basis, "match_type": match_type,
                    "similarity": f"{similarity:.3f}" if similarity else "", "year_diff": "" if year_diff is None else year_diff,
                    "note": note,
                })
    if any(item["match_type"] == "existing_in_pool" for item in matches):
        status = "existing"
    elif matches:
        status = "suspected"
    else:
        status = "new"
    return status, matches


def load_identity_registry(path):
    """读取稳定身份登记表；不存在返回空列表（首次运行会新建）。"""
    p = Path(path)
    if not p.is_file():
        return []
    with p.open(encoding="utf-8-sig", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def registry_doi_set(entry):
    values = set()
    for field in ("doi", "alt_dois"):
        for part in re.split(r"[;；]", str(entry.get(field) or "")):
            doi = valid_doi(part)
            if doi and not doi.startswith("10.48550/arxiv."):
                values.add(doi)
    return values


def registry_arxiv_set(entry):
    values = set()
    for field in ("arxiv_id", "alt_arxiv_ids"):
        for part in re.split(r"[;；]", str(entry.get(field) or "")):
            token = re.sub(r"v\d+$", "", part.strip().lower())
            if token:
                values.add(token)
    return values


def match_identity_registry(cluster_dois, cluster_arxivs, title, authors, year, registry):
    """按 规范化DOI → arXiv ID → 规范题名+作者+年份(±1) 查找旧编号；返回 (paper_id, basis, candidate_ids)。"""
    if not registry:
        return None, "", []
    doi_hits = []
    for entry in registry:
        if cluster_dois & registry_doi_set(entry):
            doi_hits.append(entry["paper_id"])
    doi_hits = sorted(set(doi_hits))
    if doi_hits:
        return (doi_hits[0], "doi", doi_hits) if len(doi_hits) == 1 else (None, "doi_conflict", doi_hits)
    arxiv_hits = sorted({entry["paper_id"] for entry in registry if cluster_arxivs & registry_arxiv_set(entry)})
    if arxiv_hits:
        return (arxiv_hits[0], "arxiv_id", arxiv_hits) if len(arxiv_hits) == 1 else (None, "arxiv_conflict", arxiv_hits)
    nt = norm_title(title)
    if not nt:
        return None, "", []
    title_hits = []
    for entry in registry:
        et = norm_title(entry.get("normalized_title") or entry.get("title"))
        if et != nt:
            continue
        ey = parse_year(entry.get("year"))
        year_ok = not (year and ey and abs(year - ey) > 1)
        if year_ok and author_compatible(authors, entry.get("authors")):
            title_hits.append(entry["paper_id"])
    title_hits = sorted(set(title_hits))
    if len(title_hits) == 1:
        return title_hits[0], "title_author_year", title_hits
    if len(title_hits) > 1:
        return None, "title_conflict", title_hits
    return None, "", []


def cluster_records(rows, identity_registry=None):
    """批次内聚类；返回 (clustered_rows, papers, relations, suspicious, registry, conflicts, id_stats)。"""
    rows = [dict(row) for row in rows]
    for index, row in enumerate(rows, 1):
        if not row.get("record_id"):
            row["record_id"] = f"rec-{index:05d}"
    # 保证 record_id 唯一，防止多个子批次拼接后冲突。
    seen = Counter()
    for row in rows:
        seen[row["record_id"]] += 1
        if seen[row["record_id"]] > 1:
            row["record_id"] = f"{row['record_id']}#{seen[row['record_id']]}"

    parent = list(range(len(rows)))
    doi_sets = [{valid_doi(row.get("doi"))} if valid_doi(row.get("doi")) and not valid_doi(row.get("doi")).startswith("10.48550/arxiv.") else set() for row in rows]
    arxiv_sets = [{extract_arxiv(row)} if extract_arxiv(row) else set() for row in rows]

    def root(index):
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    relations = []
    suspicious = []
    candidates = []
    for left in range(len(rows)):
        a_title = norm_title(rows[left].get("title"))
        for right in range(left + 1, len(rows)):
            b_title = norm_title(rows[right].get("title"))
            doi_left, doi_right = valid_doi(rows[left].get("doi")), valid_doi(rows[right].get("doi"))
            arxiv_left, arxiv_right = extract_arxiv(rows[left]), extract_arxiv(rows[right])
            year_left, year_right = parse_year(rows[left].get("year")), parse_year(rows[right].get("year"))
            title_equal = bool(a_title and a_title == b_title and (len(a_title) >= 8 or not a_title.isascii()))
            if doi_left and doi_left == doi_right and not doi_left.startswith("10.48550/arxiv."):
                candidates.append((0, left, right, "doi"))
            elif arxiv_left and arxiv_left == arxiv_right:
                candidates.append((1, left, right, "arxiv_id"))
            elif title_equal:
                strong_conflict = bool(doi_left and doi_right and doi_left != doi_right
                                       and not doi_left.startswith("10.48550/arxiv.")
                                       and not doi_right.startswith("10.48550/arxiv."))
                if strong_conflict:
                    suspicious.append({
                        "left_record": rows[left]["record_id"], "right_record": rows[right]["record_id"],
                        "left_title": rows[left].get("title", ""), "right_title": rows[right].get("title", ""),
                        "type": "doi_conflict_same_title",
                        "note": f"题名一致但 DOI 不同（{doi_left} vs {doi_right}），不自动合并，需人工判断是否同一论文/更正/重复登记",
                    })
                elif year_left is not None and year_right is not None and abs(year_left - year_right) > 1:
                    relations.append({
                        "left_record": rows[left]["record_id"], "right_record": rows[right]["record_id"],
                        "left_title": rows[left].get("title", ""), "right_title": rows[right].get("title", ""),
                        "type": "possible_version_pair",
                        "note": f"题名一致，年份 {year_left} vs {year_right} 相差超过 1 年"
                                + ("，含预印本" if is_preprint(rows[left]) or is_preprint(rows[right]) else "")
                                + "，未自动合并",
                    })
                elif not author_compatible(rows[left].get("authors"), rows[right].get("authors")):
                    suspicious.append({
                        "left_record": rows[left]["record_id"], "right_record": rows[right]["record_id"],
                        "left_title": rows[left].get("title", ""), "right_title": rows[right].get("title", ""),
                        "type": "title_match_author_conflict",
                        "note": "题名一致但第一作者可能不同，未自动合并，需人工确认",
                    })
                else:
                    candidates.append((2, left, right, "title_year"))
            elif a_title and b_title and min(len(a_title), len(b_title)) >= 12:
                similarity = difflib.SequenceMatcher(None, a_title, b_title).ratio()
                if similarity >= 0.92:
                    strong_conflict = bool(doi_left and doi_right and doi_left != doi_right)
                    year_ok = not (year_left and year_right and abs(year_left - year_right) > 1)
                    author_ok = author_compatible(rows[left].get("authors"), rows[right].get("authors"))
                    if not strong_conflict and year_ok and author_ok:
                        suspicious.append({
                            "left_record": rows[left]["record_id"], "right_record": rows[right]["record_id"],
                            "left_title": rows[left].get("title", ""), "right_title": rows[right].get("title", ""),
                            "type": "near_title_suspected_duplicate",
                            "note": f"题名相似度 {similarity:.3f}、年份与作者兼容，未自动合并，需人工确认",
                        })

    candidate_method = {}
    for priority, left, right, method in sorted(candidates):
        a, b = root(left), root(right)
        if a == b:
            continue
        if doi_sets[a] and doi_sets[b] and doi_sets[a].isdisjoint(doi_sets[b]):
            suspicious.append({
                "left_record": rows[left]["record_id"], "right_record": rows[right]["record_id"],
                "left_title": rows[left].get("title", ""), "right_title": rows[right].get("title", ""),
                "type": "doi_conflict_blocked_merge",
                "note": "合并被不同 DOI 阻断，保留为独立记录",
            })
            continue
        parent[b] = a
        doi_sets[a] |= doi_sets[b]
        arxiv_sets[a] |= arxiv_sets[b]
        candidate_method[(left, right)] = method

    # 为每个簇选择代表，并记录每个成员与组内关系。
    groups = defaultdict(list)
    for index in range(len(rows)):
        groups[root(index)].append(index)

    cluster_objs = []
    for indexes in groups.values():
        row_methods = {
            i: ("representative" if i == indexes[0] else candidate_method.get((indexes[0], i), "cluster"))
            for i in indexes
        }
        best = max(indexes, key=lambda i: sum(bool(rows[i].get(field)) for field in ["doi", "abstract", "authors", "venue", "url"]))
        canonical = dict(rows[best])
        # 同一论文的定义性字段从簇内成员补齐：代表记录可能来自没有 DOI/摘要的来源。
        for field in ["doi", "abstract", "authors", "venue", "url", "year", "cited_by", "work_type", "snippet"]:
            if not canonical.get(field):
                donor = next((rows[i] for i in indexes if rows[i].get(field)), None)
                if donor is not None:
                    canonical[field] = donor[field]
        sources = sorted({str(rows[i].get("source", "")) for i in indexes if rows[i].get("source")})
        canonical.update({
            "sources": ";".join(sources),
            "record_ids": ";".join(rows[i]["record_id"] for i in indexes),
            "source_count": len(sources),
            "cluster_size": len(indexes),
            "duplicate_type": ("same_work_multi_source" if len(sources) > 1 else "within_source_duplicate") if len(indexes) > 1 else "single_record",
            "match_basis": "representative",
            "version_relations": "", "suspected_duplicates": "",
        })
        cluster_methods = sorted({row_methods[i] for i in indexes if row_methods[i] not in ("", "representative", "cluster")})
        canonical["match_basis"] = ";".join(cluster_methods) if cluster_methods else "single_record"
        cluster_objs.append((indexes, canonical, row_methods))

    registry = [dict(e) for e in (identity_registry or [])]
    registry_by_id = {e["paper_id"]: e for e in registry if e.get("paper_id")}
    existing_numbers = [int(pid[1:]) for pid in registry_by_id if re.fullmatch(r"P\d+", pid)]
    next_num = max(existing_numbers, default=0) + 1
    used_ids = set()
    now = utc_now()
    papers = []
    conflicts = []
    id_stats = {"reused_old_ids": 0, "new_ids": 0, "pending_manual_id_check": 0}

    for indexes, canonical, row_methods in cluster_objs:
        cluster_dois = set()
        cluster_arxivs = set()
        for i in indexes:
            doi_i = valid_doi(rows[i].get("doi"))
            if doi_i and not doi_i.startswith("10.48550/arxiv."):
                cluster_dois.add(doi_i)
            arx_i = extract_arxiv(rows[i])
            if arx_i:
                cluster_arxivs.add(arx_i)
        doi_c = valid_doi(canonical.get("doi"))
        if doi_c and not doi_c.startswith("10.48550/arxiv."):
            cluster_dois.add(doi_c)
        arx_c = extract_arxiv(canonical)
        if arx_c:
            cluster_arxivs.add(arx_c)

        matched, basis, candidates = match_identity_registry(
            cluster_dois, cluster_arxivs, canonical.get("title"), canonical.get("authors"),
            parse_year(canonical.get("year")), registry,
        )
        is_conflict = len(candidates) > 1 or basis.endswith("conflict") or bool(matched and matched in used_ids)
        if matched and not is_conflict:
            paper_id = matched
            identity_status = "复用旧编号"
            identity_basis = f"reuse:{basis}"
            id_stats["reused_old_ids"] += 1
        elif not registry and not identity_registry:
            # 首次运行且无旧登记：维持 P0001 起的顺序编号，同时建立登记表。
            paper_id = f"P{next_num:04d}"
            next_num += 1
            identity_status = "新建登记"
            identity_basis = "new_registry"
            id_stats["new_ids"] += 1
        else:
            paper_id = f"P{next_num:04d}"
            next_num += 1
            if is_conflict:
                identity_status = "待人工核实"
                identity_basis = f"conflict:{basis}:" + ",".join(candidates)
                id_stats["pending_manual_id_check"] += 1
                conflicts.append({
                    "cluster_title": canonical.get("title", ""),
                    "candidates": ";".join(candidates),
                    "basis": basis,
                    "assigned_paper_id": paper_id,
                    "note": "身份匹配到多个旧编号或候选已被占用，未强行合并/复用，已分配新编号并标记待人工核实",
                })
            else:
                identity_status = "新文献"
                identity_basis = "new_identity"
                id_stats["new_ids"] += 1
        used_ids.add(paper_id)

        for index in indexes:
            row = rows[index]
            row["paper_id"] = paper_id
            row["match_basis"] = row_methods[index]
        canonical.update({"paper_id": paper_id, "identity_basis": identity_basis, "identity_status": identity_status})
        papers.append(canonical)

        entry = registry_by_id.get(paper_id)
        if entry is None:
            entry = {field: "" for field in IDENTITY_REGISTRY_FIELDS}
            entry["paper_id"] = paper_id
            entry["first_seen"] = now
            registry.append(entry)
            registry_by_id[paper_id] = entry
        entry["doi"] = entry.get("doi") or canonical.get("doi", "")
        entry["arxiv_id"] = entry.get("arxiv_id") or (sorted(cluster_arxivs)[0] if cluster_arxivs else "")
        old_dois = {part.strip() for part in re.split(r"[;；]", str(entry.get("alt_dois") or "")) if part.strip()}
        entry["alt_dois"] = ";".join(sorted(old_dois | cluster_dois))
        old_arx = {part.strip() for part in re.split(r"[;；]", str(entry.get("alt_arxiv_ids") or "")) if part.strip()}
        entry["alt_arxiv_ids"] = ";".join(sorted(old_arx | cluster_arxivs))
        entry["normalized_title"] = norm_title(canonical.get("title"))
        entry["title"] = canonical.get("title", "")
        entry["authors"] = canonical.get("authors", "")
        entry["year"] = canonical.get("year", "")
        entry["identity_status"] = identity_status
        entry["identity_basis"] = identity_basis
        entry["last_seen"] = now
        entry["sources_last"] = canonical.get("sources", "")

    record_to_paper = {row["record_id"]: row["paper_id"] for row in rows}

    def finalize_pairs(pairs, kind):
        """同一论文簇内的成员不构成跨论文关系；按论文对去重，避免同一关系重复多行。"""
        kept, seen = [], set()
        for pair in pairs:
            left_pid = record_to_paper.get(pair["left_record"])
            right_pid = record_to_paper.get(pair["right_record"])
            if not left_pid or not right_pid or left_pid == right_pid:
                continue
            key = (kind, pair["type"], tuple(sorted((left_pid, right_pid))))
            if key in seen:
                continue
            seen.add(key)
            pair["left_paper_id"], pair["right_paper_id"] = left_pid, right_pid
            kept.append(pair)
        return kept

    relations = finalize_pairs(relations, "version")
    suspicious = finalize_pairs(suspicious, "suspected")

    def attach(pair, field):
        left_pid = pair["left_paper_id"]
        right_pid = pair["right_paper_id"]
        left = next(paper for paper in papers if paper["paper_id"] == left_pid)
        right = next(paper for paper in papers if paper["paper_id"] == right_pid)
        if right_pid not in left[field].split(";"):
            left[field] = ";".join(filter(None, [left[field], right_pid]))
        if left_pid not in right[field].split(";"):
            right[field] = ";".join(filter(None, [right[field], left_pid]))

    for pair in relations:
        pair["kind"] = "version"
        attach(pair, "version_relations")
    for pair in suspicious:
        pair["kind"] = "suspected"
        attach(pair, "suspected_duplicates")
    return rows, papers, relations, suspicious, registry, conflicts, id_stats


def deduplicate(input_path, config, output_dir, identity_registry=None):
    with Path(input_path).open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    pools = load_reference_pools(config or {})
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    registry_path = Path(identity_registry).resolve() if identity_registry else (out / "paper_identity_registry.csv")
    registry_entries = load_identity_registry(registry_path)
    clustered, papers, relations, suspicious, registry_out, id_conflicts, id_stats = cluster_records(rows, registry_entries)

    history_matches = []
    for paper in papers:
        status, matches = match_pool(paper, pools)
        paper["history_status"] = {"existing": "已有", "suspected": "疑似重复待人工确认", "new": "全新"}[status]
        existing_matches = [item for item in matches if item["match_type"] == "existing_in_pool"]
        existing_pools = {item["pool"] for item in existing_matches}
        paper["in_review_pool"] = "yes" if "review_pool" in existing_pools else "no"
        paper["in_rag_library"] = "yes" if "rag_library" in existing_pools else "no"
        paper["matched_pool_ids"] = ";".join(f"{item['pool']}:{item['pool_id']}" for item in existing_matches)
        paper["history_match_basis"] = ";".join(sorted({item["match_basis"] for item in matches}))
        notes = []
        for item in matches:
            prefix = "" if item["match_type"] == "existing_in_pool" else f"[疑似 {item['pool']}:{item['pool_id']}] "
            notes.append(prefix + "; ".join(filter(None, [item["note"], item["match_basis"]])))
        paper["history_match_note"] = "; ".join(notes)
        for item in matches:
            history_matches.append({"paper_id": paper["paper_id"], "title": paper.get("title", ""), **item})

    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    def ordered_fields(items):
        base = list(RAW_FIELDS) + ["direction", "language", "query_id"] + EXTRA_FIELDS
        extras = []
        for item in items:
            for key in item:
                if key not in base and key not in extras:
                    extras.append(key)
        return list(dict.fromkeys(base + extras))

    write_csv(out / "all_records_clustered.csv", clustered, ordered_fields(clustered))
    write_csv(out / "papers_unique.csv", papers, ordered_fields(papers))
    write_csv(out / "paper_identity_registry.csv", registry_out, IDENTITY_REGISTRY_FIELDS)
    if registry_path != (out / "paper_identity_registry.csv").resolve():
        registry_path.parent.mkdir(parents=True, exist_ok=True)
        write_csv(registry_path, registry_out, IDENTITY_REGISTRY_FIELDS)
    conflict_fields = ["cluster_title", "candidates", "basis", "assigned_paper_id", "note"]
    write_csv(out / "identity_conflicts.csv", id_conflicts, conflict_fields)
    match_fields = ["paper_id", "title", "pool", "pool_label", "pool_id", "pool_title", "pool_year", "pool_doi",
                    "match_type", "match_basis", "similarity", "year_diff", "note"]
    write_csv(out / "history_matches.csv", history_matches, match_fields)
    relation_fields = ["kind", "type", "left_paper_id", "right_paper_id", "left_record", "right_record",
                       "left_title", "right_title", "note"]
    write_csv(out / "relation_flags.csv", relations + suspicious, relation_fields)

    raw_count = len(clustered)
    unique_count = len(papers)
    new_papers = [p for p in papers if p["history_status"] == "全新"]
    existing = [p for p in papers if p["history_status"] == "已有"]
    suspected_papers = [p for p in papers if p["history_status"] == "疑似重复待人工确认"]
    multi_source = [p for p in papers if p["cluster_size"] > 1]
    per_source = Counter(row.get("source", "") for row in clustered)
    per_source_unique = defaultdict(set)
    for row in clustered:
        per_source_unique[row.get("source", "")].add(row.get("paper_id"))

    report = {
        "generated_at": utc_now(),
        "input": str(Path(input_path).resolve()),
        "raw_records": raw_count,
        "unique_papers_including_history": unique_count,
        "within_batch_duplicates": raw_count - unique_count,
        "within_batch_duplicate_ratio": round((raw_count - unique_count) / raw_count, 4) if raw_count else 0,
        "multi_record_clusters": len(multi_source),
        "same_work_multi_source": sum(1 for p in papers if p["duplicate_type"] == "same_work_multi_source"),
        "within_source_duplicate_clusters": sum(1 for p in papers if p["duplicate_type"] == "within_source_duplicate"),
        "new_vs_pools": len(new_papers),
        "existing_in_pools": len(existing),
        "suspected_duplicate_needs_review": len(suspected_papers),
        "in_review_pool": sum(1 for p in papers if p["in_review_pool"] == "yes"),
        "in_rag_library": sum(1 for p in papers if p["in_rag_library"] == "yes"),
        "version_relation_pairs": len(relations),
        "suspected_relation_pairs": len(suspicious),
        "identity_registry": str(registry_path),
        "identity_registry_entries": len(registry_out),
        **id_stats,
        "per_source_raw": dict(per_source),
        "per_source_unique_papers": {key: len(value) for key, value in per_source_unique.items()},
        "pools_loaded": [{"id": pool["spec"]["id"], "label": pool["spec"].get("label", ""), "path": pool["path"],
                          "exists": pool["exists"], "entries": len(pool["entries"])} for pool in pools],
    }
    save_json(out / "dedup_summary.json", report)

    lines = [
        "# 去重与跨批次重复标记报告", "",
        f"- 生成时间：{report['generated_at']}",
        f"- 输入：`{report['input']}`",
        f"- 原始记录：{raw_count} 条；批次内去重后：{unique_count} 篇；批次内重复：{raw_count - unique_count} 条（{report['within_batch_duplicate_ratio']:.2%}）",
        "", "## 历史文献池", "",
    ]
    for pool in report["pools_loaded"]:
        lines.append(f"- {pool['label']}（`{pool['id']}`）：{pool['entries']} 篇；路径存在={pool['exists']}")
    lines += [
        "", "## 去重与标记结果", "",
        "| 指标 | 数量 |", "|---|---:|",
        f"| 批次内原始记录 | {raw_count} |",
        f"| 批次内去重后唯一论文 | {unique_count} |",
        f"| 同论文多数据库记录簇 | {report['same_work_multi_source']} |",
        f"| 同源内重复簇 | {report['within_source_duplicate_clusters']} |",
        f"| 相对历史池/库全新 | {report['new_vs_pools']} |",
        f"| 历史池/库已有 | {report['existing_in_pools']} |",
        f"| 疑似重复待人工确认 | {report['suspected_duplicate_needs_review']} |",
        f"| 同论文不同版本关系对 | {report['version_relation_pairs']} |",
        f"| 疑似冲突关系对 | {report['suspected_relation_pairs']} |",
        "", "## 逐源记录", "",
        "| 来源 | 原始条数 | 本批次关联唯一论文数 |", "|---|---:|---:|",
    ]
    for source in sorted(per_source):
        lines.append(f"| {source} | {per_source[source]} | {len(per_source_unique[source])} |")
    lines += ["", "## 真实案例（同批多源合并）", ""]
    examples = [p for p in papers if p["cluster_size"] > 1][:8]
    if examples:
        lines += ["| paper_id | 题名 | 来源 | 匹配依据 | 记录数 |", "|---|---|---|---|---:|"]
        for p in examples:
            lines.append(f"| {p['paper_id']} | {str(p.get('title', '')).replace('|', '\\|')[:90]} | {p['sources']} | {p['match_basis']} | {p['cluster_size']} |")
    else:
        lines.append("本批次没有多源合并簇。")
    lines += ["", "## 相对历史池/库的匹配案例", ""]
    if history_matches:
        lines += ["| paper_id | 题名 | 池/库 | 池内编号 | 匹配依据 | 类型 | 说明 |", "|---|---|---|---|---|---|---|"]
        for m in history_matches[:20]:
            lines.append(f"| {m['paper_id']} | {str(m['title'])[:70].replace('|', '\\|')} | {m['pool_label']} | {m['pool_id']} | {m['match_basis']} | {m['match_type']} | {m['note']} |")
    else:
        lines.append("没有命中历史文献池或 RAG 库的记录。")
    lines += ["", "## 版本与疑似重复关系", ""]
    for pair in (relations + suspicious)[:20]:
        lines.append(f"- [{pair['kind']}:{pair['type']}] {pair.get('left_paper_id', '')} ↔ {pair.get('right_paper_id', '')}：{pair['note']}（{str(pair['left_title'])[:60]}）")
    if not (relations + suspicious):
        lines.append("未发现跨年份版本对或疑似冲突对。")
    lines += [
        "", "## 方法与边界", "",
        "- 合并顺序：规范化 DOI（非 arXiv）→ 去版本 arXiv ID → 精确规范化题名+年份（相差≤1，且第一作者不冲突）。",
        "- 不同非 arXiv DOI 的强冲突不自动合并；题名一致但年份差>1、题名近似、作者冲突等只标记待人工确认。",
        "- 与历史池/库比对依据：DOI → arXiv ID → 精确题名（年份差>1 记同论文不同版本）。历史池/库文件只读，不修改。",
        "- 中文译名与英文原文题名属于跨语言关系，本脚本不做机器翻译匹配；若池中只有英文题名而新记录为中文译名，可能漏标，需研究者人工核对。",
        "- 稳定身份：编号优先按 `paper_identity_registry.csv` 的规范化 DOI → arXiv ID → 题名+作者+年份(±1) 复用旧 paper_id；新文献使用下一个未占用编号；身份冲突只标记 `待人工核实`，不强行复用/合并。",
        f"- 本次编号状态：复用旧编号 {id_stats['reused_old_ids']} 篇，新编号 {id_stats['new_ids']} 篇，身份冲突待人工核实 {id_stats['pending_manual_id_check']} 篇；登记表共 {len(registry_out)} 条。",
        "- 所有原始记录保存在 `all_records_clustered.csv`，未删除历史记录或旧批次。",
    ]
    (out / "dedup_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def main(argv=None):
    configure_console()
    parser = argparse.ArgumentParser(description="跨源/跨批次保守去重并标记历史池、版本与疑似重复")
    parser.add_argument("--input", required=True, help="合并后的 all_raw.csv")
    parser.add_argument("--config", help="主题配置 JSON（读取 reference_pools）")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--identity-registry", help="稳定身份登记表 CSV 路径；默认 <output-dir>/paper_identity_registry.csv（存在则复用旧编号）")
    args = parser.parse_args(argv)
    config = json.loads(Path(args.config).read_text(encoding="utf-8-sig")) if args.config else {}
    report = deduplicate(args.input, config, args.output_dir, identity_registry=args.identity_registry)
    print(json.dumps({k: report[k] for k in ["raw_records", "unique_papers_including_history", "new_vs_pools", "existing_in_pools", "suspected_duplicate_needs_review"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
