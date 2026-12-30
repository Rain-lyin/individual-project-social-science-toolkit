"""pytest 共享夹具：路径、配置、模型与小型完整实验流水线。"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import load_config  # noqa: E402
from src.experiment import run_all_experiments, run_model  # noqa: E402


@pytest.fixture(scope="session")
def project_root() -> Path:
    return PROJECT_ROOT


@pytest.fixture()
def base_config() -> dict:
    return copy.deepcopy(load_config(PROJECT_ROOT / "configs" / "baseline.json"))


@pytest.fixture()
def small_config(base_config) -> dict:
    cfg = copy.deepcopy(base_config)
    cfg["n_agents"] = 20
    cfg["rounds"] = 8
    cfg["name"] = "small_test"
    return cfg


@pytest.fixture(scope="module")
def full_model():
    cfg = load_config(PROJECT_ROOT / "configs" / "baseline.json")
    return run_model(cfg)


@pytest.fixture(scope="module")
def full_intervention_model():
    cfg = load_config(PROJECT_ROOT / "configs" / "intervention.json")
    return run_model(cfg)


@pytest.fixture(scope="module")
def pipeline(tmp_path_factory):
    """小型完整实验流水线（输出、对照、敏感性、复现、多 seed、图表）。"""
    base = tmp_path_factory.mktemp("pipeline")
    cfg_dir = base / "configs"
    cfg_dir.mkdir()
    base_cfg = copy.deepcopy(load_config(PROJECT_ROOT / "configs" / "baseline.json"))
    base_cfg["n_agents"] = 16
    base_cfg["rounds"] = 6
    base_cfg["sensitivity"] = {
        "peer_values": [0.0, 0.3, 0.6],
        "base_seed": 42,
        "multi_seed_count": 3,
        "multi_seed_start": 42,
    }
    (cfg_dir / "baseline.json").write_text(json.dumps(base_cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    (cfg_dir / "intervention.json").write_text(json.dumps({
        "extends": "baseline.json",
        "experiment_name": "intervention",
        "intervention": {
            "enabled": True, "target_group": "low", "subsidy_rate": 0.1,
            "start_round": 3, "basis": "initial_income",
        },
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    (cfg_dir / "sensitivity.json").write_text(json.dumps({
        "extends": "baseline.json",
        "experiment_name": "sensitivity",
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    out_root = base / "outputs"
    summary = run_all_experiments(output_root=out_root, config_dir=cfg_dir)
    return {"base": base, "cfg_dir": cfg_dir, "output_root": out_root, "summary": summary}
