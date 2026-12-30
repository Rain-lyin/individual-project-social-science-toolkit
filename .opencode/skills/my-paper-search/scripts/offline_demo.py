"""Run deduplication, screening and export on bundled synthetic records."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from deduplicate_literature import deduplicate
from export_literature import export
from paper_search_common import configure_console
from screen_literature import screen


def run(out):
    source = Path(__file__).resolve().parents[1] / "examples/offline-demo/input"
    config = json.loads((source / "screening-criteria.json").read_text(encoding="utf-8-sig"))
    if not config.get("synthetic") or config.get("reference_pools") or config.get("identity_registry"):
        raise ValueError("仅允许使用独立的合成案例配置。")
    stats = deduplicate(source / "synthetic-records.csv", config, out / "deduplication")
    screen(out / "deduplication/papers_unique.csv", config, out / "screening")
    with (out / "screening/screening_rules.csv").open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError("筛选表存在重复列名")
        rows = list(reader)
    decisions = Counter(row["proposed_decision"] for row in rows)
    if (stats["raw_records"] != 7 or len({row["paper_id"] for row in rows if row["paper_id"]}) != 6
            or decisions != {"拟纳入": 1, "拟排除": 1, "待定": 4}
            or any(row["human_decision"] for row in rows)):
        raise ValueError(f"合成样例结果异常：{decisions}")
    for prefix, decision, count in [("literature", None, 6), ("included", "拟纳入", 1)]:
        report = export(rows, out / "literature", prefix, decision, title="合成数据 · 仅供演示")
        if report["exported"] != count or any(not (out / "literature" / f"{prefix}.{ext}").stat().st_size
                                              for ext in ("csv", "md", "ris", "bib")):
            raise ValueError("导出不完整")
    print(f"合成演示 | 原始 {stats['raw_records']} 条 → 去重 {len(rows)} 条 | {dict(decisions)}")
    print("CSV、Markdown、RIS、BibTeX 导出通过。未执行实际检索或人工审批。")


if __name__ == "__main__":
    configure_console()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, help="可选，必须指定新目录，默认使用临时目录")
    args = parser.parse_args()
    if args.output_dir:
        try:
            args.output_dir.mkdir(parents=True, exist_ok=False)
        except FileExistsError:
            parser.error("目录已存在，请选择新目录。")
        run(args.output_dir)
        print(args.output_dir.resolve())
    else:
        with TemporaryDirectory() as tmp:
            run(Path(tmp))
