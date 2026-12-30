"""按用户确认的结构化标准做元数据预筛，生成待人工复核的 CSV。"""

import argparse
import csv
import json
import random
import re
from pathlib import Path

from paper_search_common import configure_console, write_csv
from search_pipeline import RAW_FIELDS, save_json

DECISIONS = {"拟纳入", "拟排除", "待定"}
SCREEN_FIELDS = RAW_FIELDS + ["criteria_id", "proposed_decision", "decision_reason", "decision_basis", "human_decision", "human_reason", "human_reviewed_at"]
AUDIT_FIELDS = ["record_id", "paper_id", "title", "source", "proposed_decision", "decision_reason", "human_decision", "human_reason", "human_reviewed_at"]


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def infer_publication_type(row):
    kind = (row.get("work_type") or "").lower()
    if row.get("source") == "arxiv" or "10.48550/arxiv." in row.get("doi", "").lower() or "arxiv.org/abs/" in row.get("url", ""):
        return "preprint"
    return kind


def contains_term(evidence, term):
    term = term.casefold()
    if term.isascii() and term.isalpha() and len(term) <= 4:
        return re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", evidence) is not None
    return term in evidence


def classify(row, criteria):
    if not criteria.get("confirmed_by_user"):
        return "待定", "用户尚未确认研究主题和纳排标准。"
    year = str(row.get("year") or "")
    minimum = criteria.get("min_year")
    maximum = criteria.get("max_year")
    if (minimum or maximum) and not year.isdigit():
        return "待定", "缺少可核验的发表年份，需要查看论文原页。"
    if minimum and int(year) < minimum:
        return "拟排除", f"元数据年份 {year} 早于纳入下限 {minimum}。"
    if maximum and int(year) > maximum:
        return "拟排除", f"元数据年份 {year} 晚于纳入上限 {maximum}。"
    kind = infer_publication_type(row)
    if kind in criteria.get("excluded_types", []):
        return "拟排除", f"元数据类型为 {kind}，不属于本次纳入范围。"
    evidence = (row.get("title", "") + " " + row.get("abstract", "")).casefold()
    matches = [term for term in criteria.get("topic_any", []) if contains_term(evidence, term)]
    if not matches:
        return "待定", "标题与完整摘要未明确匹配主题词；检索片段不足以作排除依据。"
    context = criteria.get("context_any", [])
    if context and not any(contains_term(evidence, term) for term in context):
        labels = "、".join(str(term) for term in context[:3])
        return "待定", f"匹配主题词，但元数据尚未明确显示与限定语境（{labels}）的关联，需要阅读原文。"
    allowed = criteria.get("allowed_types", [])
    if allowed and kind not in allowed:
        return "待定", f"主题词匹配，但出版类型 {kind or '未提供'} 需在原页核对。"
    return "拟纳入", "标题/摘要匹配主题词 " + ", ".join(matches[:3]) + "；年份和已提供的出版类型符合元数据规则，仍需人工确认直接相关性与质量。"


def prepare(input_path, criteria_path, output, audit_output=None):
    if Path(output).exists() or (audit_output and Path(audit_output).exists()):
        raise ValueError("筛选或抽查文件已存在，请使用新输出路径以保留人工复核记录。")
    rows = read_csv(input_path)
    criteria = json.loads(Path(criteria_path).read_text(encoding="utf-8-sig"))
    decisions = []
    for row in rows:
        decision, reason = classify(row, criteria)
        decisions.append({**{key: row.get(key, "") for key in RAW_FIELDS},
                          "criteria_id": criteria.get("id", "unconfirmed"),
                          "proposed_decision": decision, "decision_reason": reason,
                          "decision_basis": "标题、完整摘要、年份和出版类型的确定性元数据规则；未核查全文", 
                          "human_decision": "", "human_reason": "", "human_reviewed_at": ""})
    write_csv(output, decisions, SCREEN_FIELDS)
    # 仅在明确指定抽查输出时生成样本；默认只输出文献预筛库。
    if audit_output:
        sample = random.Random(20261201).sample(decisions, min(10, len(decisions)))
        write_csv(audit_output, [{key: row.get(key, "") for key in AUDIT_FIELDS} for row in sample], AUDIT_FIELDS)
    return {label: sum(row["proposed_decision"] == label for row in decisions) for label in sorted(DECISIONS)}


def summarize_audit(input_path):
    rows = read_csv(input_path)
    completed = [row for row in rows if row.get("human_decision") in DECISIONS and row.get("human_reason", "").strip() and row.get("human_reviewed_at", "").strip()]
    agrees = sum(row["human_decision"] == row["proposed_decision"] for row in completed)
    return {"sample_size": len(rows), "reviewed": len(completed), "agreed": agrees,
            "agreement_rate": agrees / len(completed) if completed else None,
            "status": "complete" if len(rows) >= 10 and len(completed) == len(rows) else "pending_human_review"}


def main(argv=None):
    configure_console()
    parser = argparse.ArgumentParser(description="生成元数据预筛和人工抽查表；不代替研究者定稿")
    commands = parser.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("prepare")
    prep.add_argument("--input", required=True, help="批次 all_raw.csv")
    prep.add_argument("--criteria", required=True, help="用户确认的 JSON 标准，未确认时全部标待定")
    prep.add_argument("--output", required=True)
    prep.add_argument("--audit-output", help="可选；只有明确需要十条抽查时才指定")
    audit = commands.add_parser("summarize-audit")
    audit.add_argument("--input", required=True)
    audit.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            print(json.dumps(prepare(args.input, args.criteria, args.output, args.audit_output), ensure_ascii=False))
        else:
            result = summarize_audit(args.input)
            save_json(args.output, result)
            print(json.dumps(result, ensure_ascii=False))
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
