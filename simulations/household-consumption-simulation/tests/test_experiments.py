"""实验输出、A/B、敏感性、复现、多 seed 与命令行测试。"""
from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.config import load_config
from src.experiment import (
    build_experiment_comparison,
    paired_multi_seed,
    run_all_experiments,
    run_and_save,
    run_model,
    run_reproducibility_check,
    run_sensitivity,
)


def test_run_and_save_structure_and_no_silent_overwrite(tmp_path, small_config):
    out = tmp_path / "one_run"
    result = run_and_save(small_config, out, experiment_name="unit_test")
    for fname in ["agent_trajectories.csv", "round_metrics.csv", "initial_agents.csv",
                  "final_agents.csv", "network_edges.csv", "run.json"]:
        assert (out / fname).is_file()
    run = json.loads((out / "run.json").read_text(encoding="utf-8"))
    for key in ["experiment_name", "model_version", "started_at", "finished_at", "elapsed_seconds",
                "seed", "n_agents", "rounds", "config", "network", "intervention",
                "initial_state", "trajectory", "core_metrics", "model_calls",
                "success", "output_files"]:
        assert key in run
    assert run["success"] is True and run["status"] == "success"
    assert run["n_agents"] == 20 and run["rounds"] == 8 and run["seed"] == 42
    assert run["model_calls"]["llm_calls"] == 0
    assert run["model_calls"]["api_calls"] == 0
    assert run["model_calls"]["cost_usd"] == 0.0
    assert run["model_calls"]["llm_used"] is False
    assert run["trajectory"]["agent_trajectory_rows"] == 20 * 9
    assert run["trajectory"]["round_metrics_rows"] == 9
    df = pd.read_csv(out / "agent_trajectories.csv", encoding="utf-8-sig")
    assert len(df) == 180 and list(df.columns[:3]) == ["round", "household_id", "node_id"]
    assert not df.select_dtypes(include=[np.number]).isna().any().any()
    metrics = pd.read_csv(out / "round_metrics.csv", encoding="utf-8-sig")
    assert len(metrics) == 9 and "avg_upgrade_index" in metrics.columns
    assert np.isfinite(metrics.select_dtypes(include=[np.number]).to_numpy(dtype=float)).all()

    with pytest.raises(FileExistsError):
        run_and_save(small_config, out, experiment_name="should_not_overwrite")
    # 显式 overwrite 才允许
    result2 = run_and_save(small_config, out, experiment_name="unit_test_overwrite", overwrite=True)
    assert result2["run"]["experiment_name"] == "unit_test_overwrite"


def test_comparison_and_initial_equality(small_config):
    base_cfg = copy.deepcopy(small_config)
    base_cfg["intervention"].update({"enabled": False, "start_round": 3})
    int_cfg = copy.deepcopy(small_config)
    int_cfg["intervention"].update({"enabled": True, "subsidy_rate": 0.1, "start_round": 3})
    base = run_model(base_cfg)
    inter = run_model(int_cfg)
    df, summary = build_experiment_comparison(base, inter)
    assert summary["initial_states_identical"] is True
    assert summary["pre_intervention_metrics_identical"] is True
    assert summary["pre_intervention_rounds_compared"] == 3
    assert summary["baseline_data_sha256"] != summary["intervention_data_sha256"]
    assert set(["metric", "baseline_value", "intervention_value", "absolute_difference",
                "relative_difference_pct"]).issubset(df.columns)
    row = df.loc[df["metric"] == "avg_upgrade_index"].iloc[0]
    assert abs(row["baseline_value"] - base.final_metrics()["avg_upgrade_index"]) <= 1e-8
    assert abs(row["intervention_value"] - inter.final_metrics()["avg_upgrade_index"]) <= 1e-8
    assert abs(row["absolute_difference"] - (row["intervention_value"] - row["baseline_value"])) <= 1e-8
    subsidy_row = df.loc[df["metric"] == "mean_subsidy"].iloc[0]
    assert subsidy_row["relative_difference_pct"] == "不适用"


def test_reproducibility_check(small_config):
    res = run_reproducibility_check(small_config)
    assert res["reproducible"] is True
    assert res["hashes_equal"] is True
    assert res["trajectories_equal"] is True
    assert res["round_metrics_equal"] is True
    assert res["first_run_sha256"] == res["second_run_sha256"]
    assert res["max_abs_difference"] == 0.0
    assert res["records_compared"] == 20 * 9 + 9


def test_sensitivity_only_changes_peer_strength(tmp_path, small_config):
    cfg = copy.deepcopy(small_config)
    cfg["sensitivity"]["base_seed"] = 42
    cfg["sensitivity"]["peer_values"] = [0.0, 0.6]
    root = tmp_path / "sens_root"
    root.mkdir()
    df, runs = run_sensitivity(cfg, root)
    assert list(df["peer_influence_strength"]) == [0.0, 0.6]
    assert len(runs) == 2
    assert (root / "sensitivity" / "peer_0.0" / "run.json").is_file()
    assert (root / "sensitivity" / "peer_0.6" / "run.json").is_file()
    assert df["initial_avg_upgrade_index"].nunique() == 1
    assert df["final_avg_upgrade_index"].nunique() == 2
    run0 = json.loads((root / "sensitivity" / "peer_0.0" / "run.json").read_text(encoding="utf-8"))
    run6 = json.loads((root / "sensitivity" / "peer_0.6" / "run.json").read_text(encoding="utf-8"))
    assert run0["config"]["peer"]["influence_strength"] == 0.0
    assert run6["config"]["peer"]["influence_strength"] == 0.6
    # 除敏感性参数外，两份解析配置保持一致
    c0 = copy.deepcopy(run0["config"]); c6 = copy.deepcopy(run6["config"])
    c0["peer"]["influence_strength"] = c6["peer"]["influence_strength"] = None
    assert c0 == c6


def test_multi_seed_paired(small_config):
    base_cfg = copy.deepcopy(small_config)
    base_cfg["intervention"]["enabled"] = False
    int_cfg = copy.deepcopy(small_config)
    int_cfg["intervention"].update({"enabled": True, "subsidy_rate": 0.1, "start_round": 3})
    df, summary = paired_multi_seed(base_cfg, int_cfg, seeds=[42, 43, 44])
    assert len(df) == 3
    assert summary["n_seeds"] == 3
    assert summary["seeds"] == [42, 43, 44]
    assert abs(summary["mean_diff_avg_upgrade_index"] - df["diff_avg_upgrade_index"].mean()) <= 1e-12
    assert summary["positive_count"] + summary["negative_count"] + summary["zero_count"] == 3
    assert summary["direction_consistency"] in {"all_positive", "all_negative", "all_zero", "mixed"}
    assert np.isfinite(df.select_dtypes(include=[np.number]).to_numpy(dtype=float)).all()
    for key in ("mean_baseline_avg_upgrade_index", "mean_intervention_avg_upgrade_index",
                "sd_diff_avg_upgrade_index", "min_diff_avg_upgrade_index", "max_diff_avg_upgrade_index"):
        assert np.isfinite(float(summary[key]))


def test_full_pipeline_outputs_and_figures(pipeline):
    root = pipeline["output_root"]
    summary = pipeline["summary"]
    assert summary["success"] is True
    expected_files = [
        "baseline/run.json", "baseline/agent_trajectories.csv", "baseline/round_metrics.csv",
        "baseline/initial_agents.csv", "baseline/final_agents.csv", "baseline/network_edges.csv",
        "intervention/run.json", "intervention/agent_trajectories.csv", "intervention/round_metrics.csv",
        "comparison/experiment_comparison.csv", "comparison/comparison_summary.json",
        "sensitivity/sensitivity_results.csv", "sensitivity/sensitivity_summary.json",
        "reproducibility_check.json", "multi_seed_results.csv", "multi_seed_summary.json",
        "experiment_summary.json", "figures/figure_manifest.json",
    ]
    for f in expected_files:
        assert (root / f).is_file(), f"缺少输出文件：{f}"
    for f in ["fig1_network.png", "fig2_group_upgrade.png", "fig3_consumption_shares.png",
              "fig4_policy_comparison.png", "fig5_group_policy_effect.png",
              "fig6_peer_sensitivity.png", "fig7_multi_seed_distribution.png"]:
        p = root / "figures" / f
        assert p.is_file() and p.stat().st_size > 10_000
        assert p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    manifest = json.loads((root / "figures" / "figure_manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["figures"]) == 7
    assert all(item["size_bytes"] > 10_000 for item in manifest["figures"])
    comp = pd.read_csv(root / "comparison" / "experiment_comparison.csv", encoding="utf-8-sig")
    assert len(comp) >= 10
    # 报告口径一致：终值指标与 CSV 一致
    base_run = json.loads((root / "baseline" / "run.json").read_text(encoding="utf-8"))
    base_metrics = pd.read_csv(root / "baseline" / "round_metrics.csv", encoding="utf-8-sig")
    assert abs(base_run["core_metrics"]["final"]["avg_upgrade_index"]
               - float(base_metrics["avg_upgrade_index"].iloc[-1])) <= 1e-9
    # 所有输出中不含本机项目绝对路径或个人目录标识
    for p in root.rglob("*"):
        if p.is_file() and p.suffix in {".json", ".csv"}:
            text = p.read_text(encoding="utf-8-sig", errors="ignore")
            assert "AICLASS" not in text and "Users\\" not in text and "Users/" not in text


def test_pipeline_refuses_overwrite_without_flag(tmp_path):
    root = tmp_path / "existing"
    root.mkdir()
    (root / "old.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(FileExistsError):
        run_all_experiments(output_root=root, overwrite=False)
    assert (root / "old.txt").read_text(encoding="utf-8") == "keep"


def test_cli_run_simulation_and_minimal_example(tmp_path, project_root):
    cfg = load_config(project_root / "configs" / "baseline.json")
    cfg = copy.deepcopy(cfg)
    cfg["n_agents"] = 10
    cfg["rounds"] = 3
    cfg_path = tmp_path / "small.json"
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    out = tmp_path / "cli-out"
    # 子进程强制 UTF-8 输出，避免 Windows 非 UTF-8 控制台编码导致断言误判
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run(
        [sys.executable, "-X", "utf8", "-B", str(project_root / "run_simulation.py"),
         "--config", str(cfg_path), "--output-dir", str(out)],
        cwd=str(project_root), capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=120, env=env,
    )
    assert proc.returncode == 0, proc.stderr
    assert (out / "run.json").is_file()
    run = json.loads((out / "run.json").read_text(encoding="utf-8"))
    assert run["n_agents"] == 10 and run["rounds"] == 3
    # 再次运行到同一目录必须拒绝（非零退出并保留原结果）
    proc2 = subprocess.run(
        [sys.executable, "-X", "utf8", "-B", str(project_root / "run_simulation.py"),
         "--config", str(cfg_path), "--output-dir", str(out)],
        cwd=str(project_root), capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=120, env=env,
    )
    assert proc2.returncode == 2
    assert "避免覆盖" in proc2.stderr

    ex = subprocess.run(
        [sys.executable, "-X", "utf8", "-B", str(project_root / "examples" / "minimal_run.py")],
        cwd=str(project_root), capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=120, env=env,
    )
    assert ex.returncode == 0, ex.stderr
    assert "最小运行示例" in ex.stdout and "3" in ex.stdout
