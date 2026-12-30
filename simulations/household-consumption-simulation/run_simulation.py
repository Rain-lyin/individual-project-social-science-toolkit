"""运行单次家庭消费结构仿真并保存完整运行工件。

用法（项目根目录）：
    python run_simulation.py --config configs/baseline.json --output-dir outputs/baseline
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import load_config, validate_config  # noqa: E402
from src.experiment import run_and_save  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="居民收入与家庭消费结构升级多智能体仿真（单次运行）")
    parser.add_argument("--config", default=str(PROJECT_ROOT / "configs" / "baseline.json"),
                        help="配置文件路径（默认 configs/baseline.json）")
    parser.add_argument("--output-dir", default=str(PROJECT_ROOT / "outputs" / "baseline"),
                        help="输出目录（默认 outputs/baseline）")
    parser.add_argument("--seed", type=int, default=None, help="覆盖配置中的随机种子")
    parser.add_argument("--rounds", type=int, default=None, help="覆盖配置中的仿真轮数")
    parser.add_argument("--overwrite", action="store_true",
                        help="显式允许覆盖已存在的输出目录（默认拒绝覆盖）")
    args = parser.parse_args()

    try:
        cfg = load_config(args.config)
        if args.seed is not None:
            cfg["seed"] = args.seed
        if args.rounds is not None:
            cfg["rounds"] = args.rounds
        validate_config(cfg)
        result = run_and_save(cfg, args.output_dir, overwrite=args.overwrite)
    except (FileExistsError, FileNotFoundError, ValueError) as exc:
        print(f"运行失败：{exc}", file=sys.stderr)
        return 2

    run = result["run"]
    final = run["core_metrics"]["final"]
    print("仿真完成：")
    print(f"  实验名称：{run['experiment_name']}")
    print(f"  输出目录：{result['output_dir']}")
    print(f"  种子：{run['seed']}；Agent 数：{run['n_agents']}；轮数：{run['rounds']}")
    print(f"  终值全样本平均升级指数：{final['avg_upgrade_index']:.6f}")
    print(f"  终值总支出加权升级指数：{final['weighted_upgrade_index']:.6f}")
    print(f"  终值平均收入：{final['mean_income']:.2f}；平均总消费：{final['mean_total_consumption']:.2f}")
    print("  LLM/API 调用：0（纯规则型仿真，费用 0）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
