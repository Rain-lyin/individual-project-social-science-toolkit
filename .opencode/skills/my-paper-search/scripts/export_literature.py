"""导出筛选后的文献：CSV、Markdown、RIS、BibTeX。不编造缺失字段，不自动导入 Zotero/RAG。

用法：
    python export_literature.py --input screening_rules.csv --output-dir out/ [--decisions 拟纳入,待定] [--prefix literature]
"""

import argparse
import csv
import re
from pathlib import Path

from paper_search_common import configure_console, write_csv

MARKDOWN_COLUMNS = [
    ("paper_id", "编号"), ("title", "标题"), ("authors", "作者"), ("year", "年份"),
    ("venue", "期刊/来源"), ("doi", "DOI"), ("sources", "数据库"), ("source", "主记录来源"),
    ("direction", "方向"), ("b_category", "B分类"), ("history_status", "历史池状态"),
    ("proposed_decision", "规则建议"), ("decision_reason", "依据/理由"),
]


def latex_escape(value):
    text = str(value or "")
    replacements = {
        "\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
        "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
    }
    return "".join(replacements.get(ch, ch) for ch in text)


def bib_key(row, used):
    authors = str(row.get("authors") or "").strip()
    first = re.split(r"[;；,，\s]+", authors)[0] if authors else ""
    ascii_first = re.sub(r"[^A-Za-z]", "", first).lower() or "cn"
    year = re.sub(r"\D", "", str(row.get("year") or "")) or "nd"
    title = str(row.get("title") or "")
    words = re.findall(r"[A-Za-z0-9]+", title)
    word = next((w.lower() for w in words if len(w) > 3), words[0].lower() if words else "paper")
    base = f"{ascii_first}{year}{word}"[:40]
    key, n = base, 0
    while key in used:
        n += 1
        key = f"{base}{chr(ord('a') + n - 1)}" if n <= 26 else f"{base}_{n}"
    used.add(key)
    return key


def to_ris(rows):
    blocks = []
    for row in rows:
        lines = ["TY  - JOUR" if str(row.get("work_type", "")).lower() in ("", "article", "journal-article") else "TY  - GEN"]
        for author in re.split(r"[;；]", str(row.get("authors") or "")):
            author = author.strip()
            if author:
                lines.append(f"AU  - {author}")
        mapping = [("title", "TI"), ("venue", "JO"), ("year", "PY"), ("doi", "DO"), ("url", "UR"),
                   ("abstract", "AB"), ("arxiv_id", "AN")]
        for field, tag in mapping:
            value = str(row.get(field) or "").strip()
            if value:
                lines.append(f"{tag}  - {' '.join(value.split())}")
        if row.get("paper_id"):
            lines.append(f"ID  - {row['paper_id']}")
        lines.append("ER  - ")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def to_bibtex(rows, used_keys):
    entries = []
    for row in rows:
        key = bib_key(row, used_keys)
        fields = []
        title = str(row.get("title") or "").strip()
        if title:
            fields.append(f"  title = {{{latex_escape(title)}}}")
        authors = [a.strip() for a in re.split(r"[;；]", str(row.get("authors") or "")) if a.strip()]
        if authors:
            fields.append("  author = {" + " and ".join(latex_escape(a) for a in authors) + "}")
        if row.get("venue"):
            fields.append(f"  journal = {{{latex_escape(row['venue'])}}}")
        if row.get("year"):
            fields.append(f"  year = {{{latex_escape(row['year'])}}}")
        if row.get("doi"):
            fields.append(f"  doi = {{{latex_escape(row['doi'])}}}")
        if row.get("url"):
            fields.append(f"  url = {{{row['url']}}}")
        if row.get("abstract"):
            fields.append(f"  abstract = {{{latex_escape(' '.join(str(row['abstract']).split()))}}}")
        note = f"source={row.get('source', '')}; paper_id={row.get('paper_id', '')}; direction={row.get('direction', '')}; b_category={row.get('b_category', '')}"
        fields.append(f"  note = {{{latex_escape(note)}}}")
        entries.append(f"@article{{{key},\n" + ",\n".join(fields) + "\n}")
    return "\n\n".join(entries) + ("\n" if entries else "")


def to_markdown(rows, title):
    lines = [f"# {title}", "", "| " + " | ".join(label for _, label in MARKDOWN_COLUMNS) + " |",
             "|" + "|".join("---" for _ in MARKDOWN_COLUMNS) + "|"]
    for row in rows:
        cells = []
        for field, _ in MARKDOWN_COLUMNS:
            value = str(row.get(field) or "").replace("|", "\\|").replace("\n", " ")
            cells.append(value)
        lines.append("| " + " | ".join(cells) + " |")
    lines += ["", f"共 {len(rows)} 条。缺失字段保持为空，未编造；规则建议非最终纳排结论。", ""]
    return "\n".join(lines)


def export(rows, output_dir, prefix="literature", decisions=None, title="文献导出表"):
    if decisions:
        allowed = {d.strip() for d in (decisions.split(",") if isinstance(decisions, str) else decisions) if d.strip()}
        rows = [row for row in rows if row.get("proposed_decision") in allowed]
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0].keys()) if rows else None
    write_csv(out / f"{prefix}.csv", rows, fields)
    (out / f"{prefix}.md").write_text(to_markdown(rows, title), encoding="utf-8")
    (out / f"{prefix}.ris").write_text(to_ris(rows), encoding="utf-8")
    (out / f"{prefix}.bib").write_text(to_bibtex(rows, set()), encoding="utf-8")
    return {"exported": len(rows), "files": [f"{prefix}.csv", f"{prefix}.md", f"{prefix}.ris", f"{prefix}.bib"]}


def main(argv=None):
    configure_console()
    parser = argparse.ArgumentParser(description="导出筛选文献为 CSV / Markdown / RIS / BibTeX")
    parser.add_argument("--input", required=True, help="screening_rules.csv 或 papers_unique.csv")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--prefix", default="literature")
    parser.add_argument("--decisions", help="逗号分隔的规则建议过滤，例如 拟纳入,待定；默认全部")
    parser.add_argument("--title", default="文献导出表")
    args = parser.parse_args(argv)
    with Path(args.input).open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    result = export(rows, args.output_dir, args.prefix, args.decisions.split(",") if args.decisions else None, args.title)
    print(f"导出 {result['exported']} 条到 {Path(args.output_dir).resolve()}：{', '.join(result['files'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
