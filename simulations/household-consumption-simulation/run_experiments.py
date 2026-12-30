"""一键运行全部实验：基准、A/B 对照、同伴敏感性、固定 seed 复现、多 seed 与图表。

用法（项目根目录）：
    python run_experiments.py --output-root outputs
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.experiment import run_all_experiments  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="运行家庭消费结构仿真全部实验")
    parser.add_argument("--output-root", default=str(PROJECT_ROOT / "outputs"),
                        help="实验输出根目录（默认 outputs）")
    parser.add_argument("--config-dir", default=str(PROJECT_ROOT / "configs"),
                        help="配置目录（默认 configs）")
    parser.add_argument("--overwrite", action="store_true",
                        help="显式允许覆盖已存在的输出根目录（默认拒绝覆盖）")
    args = parser.parse_args()
    try:
        summary = run_all_experiments(
            output_root=args.output_root,
            overwrite=args.overwrite,
            config_dir=args.config_dir,
        )
    except (FileExistsError, FileNotFoundError, ValueError) as exc:
        print(f"运行失败：{exc}", file=sys.stderr)
        return 2

    print("\n全部实验完成：")
    print(f"  输出根目录：{args.output_root}")
    print(f"  基准终值平均升级指数：{summary['baseline_run']['core_metrics']['final']['avg_upgrade_index']:.6f}")
    print(f"  干预终值平均升级指数：{summary['intervention_run']['core_metrics']['final']['avg_upgrade_index']:.6f}")
    print(f"  A/B 初始状态一致：{summary['comparison_summary']['initial_states_identical']}")
    print(f"  固定 seed 可复现：{summary['reproducibility']['reproducible']}")
    ms = summary["multi_seed_summary"]
    print(f"  多 seed（{ms['n_seeds']} 个）平均干预差异：{ms['mean_diff_avg_upgrade_index']:.6f}，"
          f"标准差：{ms['sd_diff_avg_upgrade_index']:.6f}，方向：{ms['direction_consistency']}")
    print(f"  图表数量：{len(summary['figures']['figures'])}")
    print(f"  实验总览：{Path(args.output_root) / 'experiment_summary.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
