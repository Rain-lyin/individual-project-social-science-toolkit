"""实验编排：单次运行留痕、A/B 对照、敏感性、复现与多 seed 稳健性。"""
from __future__ import annotations

import copy
import hashlib
import json
import shutil
import time
from datetime import datetime
from pathlib import Path
from statistics import fmean, median, stdev

import pandas as pd

from .config import load_config, validate_config
from .model import HouseholdConsumptionModel

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = PROJECT_ROOT / "configs"

COMPARISON_METRICS = [
    "mean_income",
    "mean_total_consumption",
    "mean_savings_rate",
    "survival_share",
    "development_share",
    "enjoyment_share",
    "avg_upgrade_index",
    "weighted_upgrade_index",
    "mean_engel_complement",
    "mean_education_share",
    "group_low_upgrade_index",
    "group_medium_upgrade_index",
    "group_high_upgrade_index",
    "group_low_mean_income",
    "group_low_mean_total_consumption",
    "mean_subsidy",
]


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _json_dump(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False),
        encoding="utf-8",
    )


def _records_sha256(records: list[dict]) -> str:
    payload = json.dumps(records, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def prepare_output_dir(path: str | Path, overwrite: bool = False) -> Path:
    """准备输出目录；默认拒绝覆盖已有非空目录，显式 overwrite=True 才清空重建。"""
    path = Path(path)
    if path.exists():
        if any(path.iterdir()):
            if not overwrite:
                raise FileExistsError(
                    f"输出目录已存在且非空：{path}。为避免覆盖已有实验成果，"
                    "请使用新的输出目录，或显式传入 overwrite=True / --overwrite。"
                )
            shutil.rmtree(path)
        else:
            shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def check_output_root(path: str | Path, overwrite: bool = False) -> Path:
    """检查输出根目录；非空且未授权覆盖时直接拒绝。"""
    path = Path(path)
    if path.exists() and any(path.iterdir()) and not overwrite:
        raise FileExistsError(
            f"输出根目录已存在且非空：{path}。为避免覆盖已有实验成果，"
            "请使用新的 --output-root，或显式传入 --overwrite。"
        )
    if path.exists() and overwrite:
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def run_model(config: dict, seed: int | None = None) -> HouseholdConsumptionModel:
    cfg = copy.deepcopy(config)
    validate_config(cfg)
    model = HouseholdConsumptionModel(cfg, seed=seed)
    model.run()
    model.validate_invariants()
    return model


def _initial_summary(model: HouseholdConsumptionModel) -> dict:
    init = model.initial_metrics()
    keys = [
        "n_agents", "mean_income", "mean_total_consumption", "mean_savings_rate",
        "survival_share", "development_share", "enjoyment_share",
        "avg_upgrade_index", "weighted_upgrade_index",
        "group_low_upgrade_index", "group_medium_upgrade_index", "group_high_upgrade_index",
    ]
    return {k: init[k] for k in keys if k in init}


def run_and_save(
    config: dict,
    output_dir: str | Path,
    experiment_name: str | None = None,
    overwrite: bool = False,
    seed: int | None = None,
) -> dict:
    """运行一次仿真并把完整配置、轨迹、指标、run.json 保存到目录。"""
    cfg = copy.deepcopy(config)
    validate_config(cfg)
    out = prepare_output_dir(output_dir, overwrite=overwrite)
    started_at = _now_iso()
    t0 = time.perf_counter()
    model = run_model(cfg, seed=seed)
    elapsed = time.perf_counter() - t0
    finished_at = _now_iso()

    traj_df = model.trajectory_dataframe()
    metrics_df = model.round_metrics_dataframe()
    initial_df = model.initial_agents_dataframe()
    final_df = model.final_agents_dataframe()
    edges_df = model.network_edges_dataframe()

    traj_df.to_csv(out / "agent_trajectories.csv", index=False, encoding="utf-8-sig")
    metrics_df.to_csv(out / "round_metrics.csv", index=False, encoding="utf-8-sig")
    initial_df.to_csv(out / "initial_agents.csv", index=False, encoding="utf-8-sig")
    final_df.to_csv(out / "final_agents.csv", index=False, encoding="utf-8-sig")
    edges_df.to_csv(out / "network_edges.csv", index=False, encoding="utf-8-sig")

    initial_records = initial_df.to_dict(orient="records")
    init_metrics = model.initial_metrics()
    final_metrics = model.final_metrics()
    net_info = model.network_info()
    output_files = [
        "agent_trajectories.csv", "round_metrics.csv", "initial_agents.csv",
        "final_agents.csv", "network_edges.csv", "run.json",
    ]
    run_doc = {
        "experiment_name": experiment_name or cfg.get("experiment_name", "run"),
        "model_name": model.model_name,
        "model_version": model.model_version,
        "status": "success",
        "success": True,
        "started_at": started_at,
        "finished_at": finished_at,
        "elapsed_seconds": round(elapsed, 6),
        "seed": model.seed,
        "n_agents": model.n_agents,
        "rounds": model.rounds,
        "config": model.config,
        "network": {**net_info, "edges_file": "network_edges.csv"},
        "intervention": model.config["intervention"],
        "initial_state": {
            "summary": _initial_summary(model),
            "initial_agents_file": "initial_agents.csv",
            "initial_state_sha256": _records_sha256(initial_records),
        },
        "final_state": {
            "summary": {k: final_metrics[k] for k in COMPARISON_METRICS if k in final_metrics},
            "final_agents_file": "final_agents.csv",
        },
        "trajectory": {
            "agent_trajectories_file": "agent_trajectories.csv",
            "agent_trajectory_rows": len(model.trajectory_records),
            "round_metrics_file": "round_metrics.csv",
            "round_metrics_rows": len(model.round_metrics_records),
        },
        "core_metrics": {
            "initial": init_metrics,
            "final": final_metrics,
            "change_avg_upgrade_index": final_metrics["avg_upgrade_index"] - init_metrics["avg_upgrade_index"],
        },
        "model_data_sha256": model.data_sha256(),
        "model_calls": {
            "llm_used": False,
            "backend": "rule-based-mock (Mesa 3.x)",
            "llm_calls": 0,
            "api_calls": 0,
            "tokens": 0,
            "cost_usd": 0.0,
            "note": "纯规则型仿真，未调用真实 LLM、付费 API 或任何外部模型服务。",
        },
        "output_files": output_files,
    }
    _json_dump(out / "run.json", run_doc)
    return {
        "model": model,
        "run": run_doc,
        "output_dir": str(out),
        "metrics_df": metrics_df,
        "trajectory_df": traj_df,
    }


def build_experiment_comparison(
    base_model: HouseholdConsumptionModel,
    int_model: HouseholdConsumptionModel,
) -> tuple[pd.DataFrame, dict]:
    """比较基准与干预的终值指标，并核对初始状态与政策前轨迹一致性。"""
    start_round = int(base_model.intervention["start_round"])
    base_init = base_model.initial_agents_dataframe()
    int_init = int_model.initial_agents_dataframe()
    initial_identical = bool(base_init.equals(int_init))
    base_metrics = base_model.round_metrics_dataframe()
    int_metrics = int_model.round_metrics_dataframe()
    pre = min(start_round, len(base_metrics), len(int_metrics))
    pre_identical = bool(base_metrics.iloc[:pre].equals(int_metrics.iloc[:pre]))
    base_final = base_model.final_metrics()
    int_final = int_model.final_metrics()
    rows = []
    for metric in COMPARISON_METRICS:
        if metric not in base_final or metric not in int_final:
            continue
        b = float(base_final[metric])
        i = float(int_final[metric])
        diff = i - b
        rel = (diff / abs(b) * 100.0) if abs(b) > 1e-12 else "不适用"
        rows.append({
            "metric": metric,
            "baseline_value": round(b, 8),
            "intervention_value": round(i, 8),
            "absolute_difference": round(diff, 8),
            "relative_difference_pct": round(rel, 6) if isinstance(rel, float) else rel,
        })
    comparison_df = pd.DataFrame(rows)
    summary = {
        "baseline_experiment": "baseline",
        "intervention_experiment": "intervention",
        "intervention_start_round": start_round,
        "initial_states_identical": initial_identical,
        "pre_intervention_rounds_compared": pre,
        "pre_intervention_metrics_identical": pre_identical,
        "baseline_data_sha256": base_model.data_sha256(),
        "intervention_data_sha256": int_model.data_sha256(),
        "final_avg_upgrade_baseline": base_final["avg_upgrade_index"],
        "final_avg_upgrade_intervention": int_final["avg_upgrade_index"],
        "final_avg_upgrade_difference": int_final["avg_upgrade_index"] - base_final["avg_upgrade_index"],
        "final_low_group_upgrade_difference": (
            int_final["group_low_upgrade_index"] - base_final["group_low_upgrade_index"]
        ),
        "note": "相对差异为 (干预-基准)/|基准|*100%；基准为 0 时记为“不适用”。仿真结果不代表真实总体因果效应。",
    }
    return comparison_df, summary


def run_sensitivity(base_config: dict, output_root: Path) -> tuple[pd.DataFrame, list[dict]]:
    """仅改变同伴影响强度，其余配置、seed、初始家庭与网络保持一致。"""
    sens = base_config.get("sensitivity", {})
    peer_values = sens.get("peer_values", [0.0, 0.2, 0.4, 0.6])
    seed = int(sens.get("base_seed", base_config["seed"]))
    rows = []
    runs = []
    for value in peer_values:
        cfg = copy.deepcopy(base_config)
        cfg["peer"]["influence_strength"] = float(value)
        cfg["seed"] = seed
        validate_config(cfg)
        name = f"peer_{float(value):.1f}"
        result = run_and_save(
            cfg, output_root / "sensitivity" / name,
            experiment_name=f"sensitivity_{name}", overwrite=True, seed=seed,
        )
        model = result["model"]
        final = model.final_metrics()
        initial = model.initial_metrics()
        rows.append({
            "peer_influence_strength": float(value),
            "seed": seed,
            "initial_avg_upgrade_index": initial["avg_upgrade_index"],
            "final_avg_upgrade_index": final["avg_upgrade_index"],
            "delta_avg_upgrade_index": final["avg_upgrade_index"] - initial["avg_upgrade_index"],
            "final_weighted_upgrade_index": final["weighted_upgrade_index"],
            "group_low_upgrade_index": final["group_low_upgrade_index"],
            "group_medium_upgrade_index": final["group_medium_upgrade_index"],
            "group_high_upgrade_index": final["group_high_upgrade_index"],
            "mean_savings_rate": final["mean_savings_rate"],
            "final_mean_income": final["mean_income"],
            "model_data_sha256": model.data_sha256(),
            "run_directory": f"sensitivity/{name}",
        })
        runs.append({"peer_value": float(value), "name": name, "run": result["run"]})
    df = pd.DataFrame(rows)
    return df, runs


def run_reproducibility_check(config: dict) -> dict:
    """同配置、同 seed 独立运行两次，逐项比较轨迹与指标并计算 SHA-256。"""
    m1 = run_model(config)
    m2 = run_model(config)
    d1 = json.dumps(m1.canonical_data(), ensure_ascii=False, sort_keys=True, allow_nan=False)
    d2 = json.dumps(m2.canonical_data(), ensure_ascii=False, sort_keys=True, allow_nan=False)
    equal = d1 == d2
    return {
        "seed": m1.seed,
        "n_agents": m1.n_agents,
        "rounds": m1.rounds,
        "first_run_sha256": m1.data_sha256(),
        "second_run_sha256": m2.data_sha256(),
        "hashes_equal": m1.data_sha256() == m2.data_sha256(),
        "trajectories_equal": m1.trajectory_records == m2.trajectory_records,
        "round_metrics_equal": m1.round_metrics_records == m2.round_metrics_records,
        "full_canonical_data_equal": equal,
        "records_compared": len(m1.trajectory_records) + len(m1.round_metrics_records),
        "max_abs_difference": 0.0 if equal else None,
        "excluded_from_comparison": [
            "started_at", "finished_at", "elapsed_seconds", "output paths",
            "run metadata", "timestamps",
        ],
        "note": "仅比较模型产生的轨迹与逐轮指标；时间戳、耗时、输出路径不参与一致性判定。",
        "reproducible": bool(equal),
    }


def paired_multi_seed(
    base_config: dict,
    intervention_config: dict,
    seeds: list[int] | None = None,
) -> tuple[pd.DataFrame, dict]:
    """对基准组与干预组做配对多 seed 稳健性运行。"""
    sens = base_config.get("sensitivity", {})
    if seeds is None:
        count = int(sens.get("multi_seed_count", 10))
        start = int(sens.get("multi_seed_start", base_config["seed"]))
        seeds = [start + i for i in range(count)]
    rows = []
    for seed in seeds:
        base_model = run_model(base_config, seed=seed)
        int_model = run_model(intervention_config, seed=seed)
        bf, inf_ = base_model.final_metrics(), int_model.final_metrics()
        rows.append({
            "seed": int(seed),
            "baseline_avg_upgrade_index": bf["avg_upgrade_index"],
            "intervention_avg_upgrade_index": inf_["avg_upgrade_index"],
            "diff_avg_upgrade_index": inf_["avg_upgrade_index"] - bf["avg_upgrade_index"],
            "baseline_weighted_upgrade_index": bf["weighted_upgrade_index"],
            "intervention_weighted_upgrade_index": inf_["weighted_upgrade_index"],
            "diff_weighted_upgrade_index": inf_["weighted_upgrade_index"] - bf["weighted_upgrade_index"],
            "baseline_low_upgrade_index": bf["group_low_upgrade_index"],
            "intervention_low_upgrade_index": inf_["group_low_upgrade_index"],
            "diff_low_upgrade_index": inf_["group_low_upgrade_index"] - bf["group_low_upgrade_index"],
            "baseline_mean_income": bf["mean_income"],
            "intervention_mean_income": inf_["mean_income"],
            "diff_mean_income": inf_["mean_income"] - bf["mean_income"],
            "baseline_mean_savings_rate": bf["mean_savings_rate"],
            "intervention_mean_savings_rate": inf_["mean_savings_rate"],
            "diff_mean_savings_rate": inf_["mean_savings_rate"] - bf["mean_savings_rate"],
        })
    df = pd.DataFrame(rows)
    diffs = [float(x) for x in df["diff_avg_upgrade_index"]]
    low_diffs = [float(x) for x in df["diff_low_upgrade_index"]]
    positive = sum(1 for d in diffs if d > 1e-12)
    negative = sum(1 for d in diffs if d < -1e-12)
    zero = len(diffs) - positive - negative
    mean_diff = fmean(diffs)
    sd_diff = stdev(diffs) if len(diffs) > 1 else 0.0
    summary = {
        "n_seeds": len(seeds),
        "seeds": [int(s) for s in seeds],
        "mean_baseline_avg_upgrade_index": fmean(df["baseline_avg_upgrade_index"]),
        "mean_intervention_avg_upgrade_index": fmean(df["intervention_avg_upgrade_index"]),
        "mean_diff_avg_upgrade_index": mean_diff,
        "sd_diff_avg_upgrade_index": sd_diff,
        "min_diff_avg_upgrade_index": min(diffs),
        "median_diff_avg_upgrade_index": median(diffs),
        "max_diff_avg_upgrade_index": max(diffs),
        "positive_count": positive,
        "negative_count": negative,
        "zero_count": zero,
        "direction_consistency": (
            "all_positive" if positive == len(diffs) else
            "all_negative" if negative == len(diffs) else
            "all_zero" if zero == len(diffs) else "mixed"
        ),
        "mean_diff_low_group_upgrade_index": fmean(low_diffs),
        "sd_diff_low_group_upgrade_index": stdev(low_diffs) if len(low_diffs) > 1 else 0.0,
        "positive_count_low_group": sum(1 for d in low_diffs if d > 1e-12),
        "note": "多 seed 配对仿真用于检查结果方向稳健性，不等同于真实总体的统计推断或因果识别。",
    }
    return df, summary


def run_all_experiments(
    output_root: str | Path = "outputs",
    overwrite: bool = False,
    config_dir: str | Path | None = None,
) -> dict:
    """运行基准、A/B、敏感性、复现、多 seed 与全部图表，返回汇总信息。"""
    root = check_output_root(output_root, overwrite=overwrite)
    cfg_dir = Path(config_dir) if config_dir else CONFIG_DIR
    base_cfg = load_config(cfg_dir / "baseline.json")
    int_cfg = load_config(cfg_dir / "intervention.json")
    # 敏感性配置用于确认 peer_values 等参数（与 baseline 相同基线基础上）
    sens_cfg = load_config(cfg_dir / "sensitivity.json")

    print("[1/7] 运行基准情景……")
    baseline = run_and_save(base_cfg, root / "baseline", experiment_name="baseline")
    print("[2/7] 运行低收入补贴干预情景与 A/B 对照……")
    intervention = run_and_save(int_cfg, root / "intervention", experiment_name="intervention")
    comparison_df, comparison_summary = build_experiment_comparison(
        baseline["model"], intervention["model"]
    )
    comp_dir = root / "comparison"
    comp_dir.mkdir(parents=True, exist_ok=True)
    comparison_df.to_csv(comp_dir / "experiment_comparison.csv", index=False, encoding="utf-8-sig")
    _json_dump(comp_dir / "comparison_summary.json", comparison_summary)

    print("[3/7] 运行同伴影响强度参数敏感性实验……")
    sensitivity_df, sensitivity_runs = run_sensitivity(base_cfg, root)
    sensitivity_df.to_csv(root / "sensitivity" / "sensitivity_results.csv", index=False, encoding="utf-8-sig")
    _json_dump(root / "sensitivity" / "sensitivity_summary.json", {
        "peer_values": [float(x) for x in sens_cfg["sensitivity"]["peer_values"]],
        "seed": int(sens_cfg["sensitivity"].get("base_seed", base_cfg["seed"])),
        "results": sensitivity_df.to_dict(orient="records"),
    })

    print("[4/7] 运行固定 seed 复现检查……")
    repro = run_reproducibility_check(base_cfg)
    _json_dump(root / "reproducibility_check.json", repro)

    print("[5/7] 运行 10 个随机种子的配对稳健性实验……")
    multi_df, multi_summary = paired_multi_seed(base_cfg, int_cfg)
    multi_df.to_csv(root / "multi_seed_results.csv", index=False, encoding="utf-8-sig")
    _json_dump(root / "multi_seed_summary.json", multi_summary)

    print("[6/7] 生成图表……")
    from .visualization import generate_all_figures
    figure_manifest = generate_all_figures(root, dpi=int(base_cfg.get("output", {}).get("figures_dpi", 300)))
    _json_dump(root / "figures" / "figure_manifest.json", figure_manifest)

    print("[7/7] 写入实验总览……")
    summary = {
        "experiment_suite": "household_consumption_simulation",
        "model_version": base_cfg.get("model_version", "1.0.0"),
        "generated_at": _now_iso(),
        "output_root_name": Path(root).name,
        "baseline_run": baseline["run"],
        "intervention_run": intervention["run"],
        "comparison_summary": comparison_summary,
        "sensitivity_summary": {
            "peer_values": [float(x) for x in sens_cfg["sensitivity"]["peer_values"]],
            "seed": int(sens_cfg["sensitivity"].get("base_seed", base_cfg["seed"])),
            "final_avg_upgrade_by_peer": {
                f"{row['peer_influence_strength']:.1f}": row["final_avg_upgrade_index"]
                for row in sensitivity_df.to_dict(orient="records")
            },
        },
        "reproducibility": repro,
        "multi_seed_summary": multi_summary,
        "figures": figure_manifest,
        "files": {
            "baseline_run": "baseline/run.json",
            "intervention_run": "intervention/run.json",
            "experiment_comparison": "comparison/experiment_comparison.csv",
            "comparison_summary": "comparison/comparison_summary.json",
            "sensitivity_results": "sensitivity/sensitivity_results.csv",
            "multi_seed_results": "multi_seed_results.csv",
            "multi_seed_summary": "multi_seed_summary.json",
            "reproducibility_check": "reproducibility_check.json",
            "figures_dir": "figures/",
        },
        "success": True,
    }
    _json_dump(root / "experiment_summary.json", summary)
    return summary
