"""统一 API 检索入口；CNKI 继续使用独立的可见浏览器工作流。"""

import argparse
from datetime import datetime

from paper_search_common import RESULTS_DIR, configure_console
from search_pipeline import run_search
from search_sources import SOURCES


def main(argv=None):
    configure_console()
    parser = argparse.ArgumentParser(description="多源检索：保存未去重记录、去重清单和实测对比表")
    parser.add_argument("--query", required=True)
    parser.add_argument("--sources", default="arxiv,scholar,wos", help="逗号分隔：" + ",".join(SOURCES))
    parser.add_argument("--limit", type=int, default=20, help="每源取一页，最多 1-20 条，默认 20")
    parser.add_argument("--from-year", type=int, help="可选起始年份；各源日期字段并不完全等价")
    parser.add_argument("--output-dir", help="新的批次目录；已存在的目录不会被覆盖")
    args = parser.parse_args(argv)
    sources = list(dict.fromkeys(item.strip().lower() for item in args.sources.split(",") if item.strip()))
    if not args.query.strip() or not sources or any(source not in SOURCES for source in sources):
        parser.error("query 不能为空，sources 必须来自：" + ",".join(SOURCES))
    if not 1 <= args.limit <= 20:
        parser.error("--limit 必须在 1 到 20 之间")
    if args.from_year is not None and not 1 <= args.from_year <= datetime.now().year:
        parser.error("--from-year 超出有效范围")
    folder = args.output_dir or RESULTS_DIR / "paper-search-runs" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    try:
        result = run_search(folder, args.query.strip(), sources, args.limit, args.from_year)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"保存 {result['raw_count']} 条原始记录，初步去重后 {result['unique_count']} 篇；批次状态：{result['status']}")
    print(f"输出目录：{folder}")
    # 缺密钥明确记为 partial；至少一个来源成功即可保留阶段成果。
    if not any(item["status"] == "success" for item in result["sources"].values()):
        return 1
    return 2 if any(item["status"] == "failed" for item in result["sources"].values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
