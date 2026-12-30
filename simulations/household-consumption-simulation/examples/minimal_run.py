"""最小可运行示例：10 个家庭 Agent × 3 轮，纯内存运行，不写文件。

用法（项目根目录）：
    python examples/minimal_run.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import load_config, validate_config  # noqa: E402
from src.model import HouseholdConsumptionModel  # noqa: E402


def main() -> int:
    cfg = load_config(PROJECT_ROOT / "configs" / "baseline.json")
    cfg = copy.deepcopy(cfg)
    cfg["n_agents"] = 10
    cfg["rounds"] = 3
    cfg["seed"] = 42
    cfg["name"] = "minimal_example"
    validate_config(cfg)
    model = HouseholdConsumptionModel(cfg).run()
    model.validate_invariants()
    init = model.initial_metrics()
    final = model.final_metrics()
    print("最小运行示例（10 个家庭 Agent × 3 轮，仿真数据）：")
    print(f"  Agent 数：{len(model.agents)}；轮数：{model.round}")
    print(f"  初始平均升级指数：{init['avg_upgrade_index']:.6f}")
    print(f"  终值平均升级指数：{final['avg_upgrade_index']:.6f}")
    print(f"  终值平均收入：{final['mean_income']:.2f}；终值平均消费：{final['mean_total_consumption']:.2f}")
    print("  三类消费占比之和：",
          f"{final['survival_share'] + final['development_share'] + final['enjoyment_share']:.6f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
