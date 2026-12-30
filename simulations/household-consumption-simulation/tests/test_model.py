"""模型核心逻辑与经济约束测试。"""
from __future__ import annotations

import copy
import math

import numpy as np
import pytest

from src.config import validate_config
from src.experiment import run_model
from src.model import HouseholdConsumptionModel

REQUIRED_AGENT_ATTRS = [
    "household_id", "initial_income", "current_income", "income_group",
    "household_size", "savings_rate", "basic_needs", "consumption_preference",
    "peer_influence", "survival_consumption", "development_consumption",
    "enjoyment_consumption", "total_consumption", "upgrade_index",
]


def test_agent_count_and_rounds_full(full_model):
    assert len(full_model.agents) == 100
    assert full_model.round == 30
    assert len(full_model.round_metrics_records) == 31  # 第 0 轮 + 30 轮
    assert len(full_model.trajectory_records) == 100 * 31


def test_seed_reproducibility_and_initialization(small_config):
    m1 = run_model(small_config)
    m2 = run_model(small_config)
    assert m1.data_sha256() == m2.data_sha256()
    assert m1.initial_agents_dataframe().equals(m2.initial_agents_dataframe())
    assert m1.trajectory_records == m2.trajectory_records
    assert m1.round_metrics_records == m2.round_metrics_records


def test_income_consumption_savings_nonnegative_and_budget(full_model):
    tol = 1e-6
    for r in full_model.trajectory_records:
        assert r["current_income"] >= -tol
        assert r["savings"] >= -tol
        assert r["survival_consumption"] >= -tol
        assert r["development_consumption"] >= -tol
        assert r["enjoyment_consumption"] >= -tol
        assert r["total_consumption"] >= -tol
        assert r["total_consumption"] <= r["current_income"] + tol
        parts = r["survival_consumption"] + r["development_consumption"] + r["enjoyment_consumption"]
        assert abs(parts - r["total_consumption"]) <= tol
        assert abs((r["current_income"] - r["total_consumption"]) - r["savings"]) <= 1e-4


def test_shares_and_upgrade_index_bounds(full_model):
    tol = 1e-6
    for r in full_model.trajectory_records:
        assert -tol <= r["upgrade_index"] <= 1 + tol
        expected = (
            (r["development_consumption"] + r["enjoyment_consumption"]) / r["total_consumption"]
            if r["total_consumption"] > tol else 0.0
        )
        assert abs(r["upgrade_index"] - expected) <= tol
        if r["total_consumption"] > tol:
            share_sum = r["survival_share"] + r["development_share"] + r["enjoyment_share"]
            assert abs(share_sum - 1.0) <= tol
            assert all(-tol <= r[k] <= 1 + tol for k in ("survival_share", "development_share", "enjoyment_share"))
        else:
            assert r["survival_share"] == r["development_share"] == r["enjoyment_share"] == 0.0
    for m in full_model.round_metrics_records:
        if "survival_share" in m:
            assert abs(m["survival_share"] + m["development_share"] + m["enjoyment_share"] - 1.0) <= 1e-6
        assert abs(m["weighted_upgrade_index"] - (m["development_share"] + m["enjoyment_share"])) <= 1e-6


def test_zero_income_handling(full_model):
    out = full_model._allocate_consumption(
        current_income=0.0, market_income=0.0, subsidy_amount=0.0,
        apc=0.8, preference=0.5, basic_needs=3000.0,
    )
    assert out["total_consumption"] == 0.0
    assert out["survival_consumption"] == 0.0
    assert out["development_consumption"] == 0.0
    assert out["enjoyment_consumption"] == 0.0
    assert out["savings"] == 0.0
    assert out["upgrade_index"] == 0.0
    assert out["survival_share"] == out["development_share"] == out["enjoyment_share"] == 0.0
    assert out["basic_needs_met"] is False
    assert all(math.isfinite(v) for v in out.values() if isinstance(v, (int, float)))


def test_network_nodes_match_agents_and_connected(full_model):
    info = full_model.network_info()
    assert info["nodes"] == len(full_model.agents) == 100
    assert info["edges"] == 200
    assert info["connected"] is True
    assert set(full_model.network.nodes()) == {a.node_id for a in full_model.agents}
    assert all(0 <= a.pos < 100 for a in full_model.agents)
    assert len(full_model.network_edges()) == 200


def test_subsidy_only_target_group_and_timing(small_config):
    cfg = copy.deepcopy(small_config)
    cfg["n_agents"] = 20
    cfg["rounds"] = 8
    cfg["intervention"] = {
        "enabled": True, "target_group": "low", "subsidy_rate": 0.1,
        "start_round": 5, "basis": "initial_income",
    }
    m = run_model(cfg)
    start = 5
    for r in m.trajectory_records:
        if r["round"] < start:
            assert r["subsidy_amount"] == 0.0
        elif r["income_group"] == "low":
            assert abs(r["subsidy_amount"] - 0.1 * r["initial_income"]) <= 1e-6
        else:
            assert r["subsidy_amount"] == 0.0
    # 补贴不改变固定收入组
    assert set(m.initial_agents_dataframe()["income_group"]) == set(m.final_agents_dataframe()["income_group"])
    base = run_model({**copy.deepcopy(small_config), "intervention": {**small_config["intervention"], "enabled": False}})
    assert m.initial_agents_dataframe()["income_group"].equals(base.initial_agents_dataframe()["income_group"])


def test_policy_disabled_equals_baseline(small_config):
    cfg_off = copy.deepcopy(small_config)
    cfg_off["intervention"]["enabled"] = False
    m1 = run_model(small_config)
    m2 = run_model(cfg_off)
    assert m1.data_sha256() == m2.data_sha256()
    assert m1.trajectory_records == m2.trajectory_records


def test_ab_initial_and_prepolicy_equal_and_final_diff(full_model, full_intervention_model):
    base, inter = full_model, full_intervention_model
    assert base.initial_agents_dataframe().equals(inter.initial_agents_dataframe())
    start = int(inter.config["intervention"]["start_round"])
    assert base.round_metrics_dataframe().iloc[:start].equals(inter.round_metrics_dataframe().iloc[:start])
    assert base.data_sha256() != inter.data_sha256()
    assert inter.final_metrics()["mean_subsidy"] > 0
    # 干预组低收入家庭的平均补贴 > 0，非目标组为 0
    final = inter.final_agents_dataframe()
    assert final.loc[final["income_group"] == "low", "subsidy_amount"].mean() > 0
    assert final.loc[final["income_group"] != "low", "subsidy_amount"].abs().max() == 0


def test_peer_effect_actually_changes_outcomes(small_config):
    cfg0 = copy.deepcopy(small_config)
    cfg0["peer"]["influence_strength"] = 0.0
    cfg6 = copy.deepcopy(small_config)
    cfg6["peer"]["influence_strength"] = 0.6
    m0 = run_model(cfg0)
    m6 = run_model(cfg6)
    assert m0.initial_agents_dataframe().equals(m6.initial_agents_dataframe())
    assert m0.data_sha256() != m6.data_sha256()
    records0 = m0.trajectory_records
    records6 = m6.trajectory_records
    # 关闭同伴影响时权重均为 0；开启时确实存在非零同伴权重并改变状态
    assert all(r["peer_weight"] == 0.0 for r in records0)
    assert any(r["peer_weight"] > 0 for r in records6 if r["round"] >= 1)
    diffs = [
        abs(a["upgrade_index"] - b["upgrade_index"])
        for a, b in zip(records0, records6) if a["round"] >= 1
    ]
    assert max(diffs) > 1e-6


def test_synchronous_update_uses_previous_round_states(small_config):
    cfg = copy.deepcopy(small_config)
    cfg["income"]["shock_sigma"] = 0.0
    cfg["rounds"] = 3
    model = HouseholdConsumptionModel(cfg)
    ordered = sorted(model.agents, key=lambda a: a.household_id)
    prev = {a.household_id: a.snapshot_state() for a in ordered}
    sample = ordered[0]
    expected = model._compute_next_state(sample, 1, prev, 0.0)
    model.step()
    actual = sample.snapshot_state()
    for key in ("current_income", "market_income", "total_consumption", "upgrade_index",
                "development_consumption", "enjoyment_consumption", "savings"):
        assert abs(actual[key] - expected[key]) <= 1e-8


def test_invalid_parameters_rejected(small_config):
    cases = []
    c = copy.deepcopy(small_config); c["n_agents"] = 1; cases.append(c)
    c = copy.deepcopy(small_config); c["rounds"] = 0; cases.append(c)
    c = copy.deepcopy(small_config); c["seed"] = -1; cases.append(c)
    c = copy.deepcopy(small_config); c["peer"]["influence_strength"] = 1.5; cases.append(c)
    c = copy.deepcopy(small_config); c["intervention"]["subsidy_rate"] = 1.2; cases.append(c)
    c = copy.deepcopy(small_config); c["intervention"]["enabled"] = True; c["intervention"]["start_round"] = 999; cases.append(c)
    c = copy.deepcopy(small_config); c["network"] = {"topology": "unknown"}; cases.append(c)
    c = copy.deepcopy(small_config); c["network"]["k"] = 3; cases.append(c)
    c = copy.deepcopy(small_config); c["income"]["group_shares"] = {"low": 0.5, "medium": 0.5, "high": 0.5}; cases.append(c)
    c = copy.deepcopy(small_config); c["income"]["mpc_by_group"]["low"] = 1.5; cases.append(c)
    c = copy.deepcopy(small_config); c["measurement"]["food_share_of_survival"] = -0.1; cases.append(c)
    for idx, cfg in enumerate(cases):
        with pytest.raises(ValueError):
            validate_config(cfg)
    with pytest.raises(ValueError):
        HouseholdConsumptionModel(cases[0])


def test_no_nan_or_inf_anywhere(small_config):
    m = run_model(small_config)
    df = m.round_metrics_dataframe()
    num = df.select_dtypes(include=[np.number])
    assert np.isfinite(num.to_numpy(dtype=float)).all()
    tdf = m.trajectory_dataframe()
    tnum = tdf.select_dtypes(include=[np.number])
    assert np.isfinite(tnum.to_numpy(dtype=float)).all()
    for rec in m.round_metrics_records:
        for k, v in rec.items():
            if isinstance(v, (int, float)):
                assert math.isfinite(float(v))


def test_required_agent_attributes_and_heterogeneity(full_model):
    for attr in REQUIRED_AGENT_ATTRS:
        assert all(hasattr(a, attr) for a in full_model.agents)
    init = full_model.initial_agents_dataframe()
    assert set(init["income_group"]) == {"low", "medium", "high"}
    means = init.groupby("income_group")["initial_income"].mean().to_dict()
    assert means["low"] < means["medium"] < means["high"]
    mpc_means = init.groupby("income_group")["mpc"].mean().to_dict()
    assert mpc_means["low"] > mpc_means["medium"] > mpc_means["high"]
    assert init["household_size"].between(1, 5).all()
    assert (init["basic_needs"] > 0).all()
    assert init["consumption_preference"].between(0.1, 0.9).all()
    assert init["peer_influence"].between(0.6, 1.4).all()


def test_alternative_measure_bounds_and_consistency(full_model):
    for r in full_model.trajectory_records:
        assert 0.0 <= r["engel_complement"] <= 1.0
        assert 0.0 <= r["education_share"] <= 1.0
        if r["total_consumption"] > 1e-9:
            expected_engel = 1.0 - r["food_consumption"] / r["total_consumption"]
            assert abs(r["engel_complement"] - expected_engel) <= 1e-6
            assert abs(r["education_share"] - r["education_consumption"] / r["total_consumption"]) <= 1e-6
    final = full_model.final_metrics()
    init = full_model.initial_metrics()
    assert 0 <= init["avg_upgrade_index"] <= 1 and 0 <= final["avg_upgrade_index"] <= 1
    assert final["avg_upgrade_index"] != init["avg_upgrade_index"]


def test_subsidy_metric_denominators_and_ab_market_income(full_model, full_intervention_model):
    """补贴统计口径回归：全样本户均(÷100) vs 受补贴低收入组户均(÷30)，且 A/B 市场收入逐轮相同。"""
    base, inter = full_model, full_intervention_model
    start = int(inter.config["intervention"]["start_round"])
    mi = inter.round_metrics_dataframe()
    mb = base.round_metrics_dataframe()
    assert (mi.loc[mi["round"] < start, "mean_subsidy"] == 0.0).all()
    assert (mb["mean_subsidy"] == 0.0).all()

    final_round = int(inter.round)
    row_i = mi.loc[mi["round"] == final_round].iloc[0]
    row_b = mb.loc[mb["round"] == final_round].iloc[0]
    traj_i = inter.trajectory_dataframe()
    traj_b = base.trajectory_dataframe()
    last = traj_i[traj_i["round"] == final_round]

    n_all = len(last)
    low = last[last["income_group"] == "low"]
    recipients = last[last["subsidy_amount"] > 0]
    assert n_all == 100
    assert len(low) == 30
    assert len(recipients) == 30
    assert set(recipients["income_group"]) == {"low"}
    assert last.loc[last["income_group"] != "low", "subsidy_amount"].abs().max() == 0.0

    total = float(last["subsidy_amount"].sum())
    assert total > 0
    # 口径一：全样本 100 户户均补贴 = 补贴总额 / 100
    assert abs(row_i["mean_subsidy"] - total / n_all) <= 1e-9
    assert abs(row_i["subsidy_total"] - total) <= 1e-6
    # 口径二：受补贴的低收入组 30 户户均补贴 = 补贴总额 / 30（不是全样本口径）
    assert abs(row_i["group_low_mean_subsidy"] - total / len(low)) <= 1e-9
    assert row_i["group_low_mean_subsidy"] > row_i["mean_subsidy"]
    assert abs(row_i["mean_subsidy"] * n_all - row_i["group_low_mean_subsidy"] * len(low)) <= 1e-6

    # A/B 市场收入（含相同外生冲击）逐轮逐户完全相同；收入差完全来自补贴
    merged = traj_i.merge(traj_b, on=["round", "household_id"], suffixes=("_i", "_b"))
    assert len(merged) == len(traj_i) == len(traj_b)
    assert (merged["market_income_i"] - merged["market_income_b"]).abs().max() <= 1e-9
    assert abs((row_i["mean_income"] - row_b["mean_income"]) - row_i["mean_subsidy"]) <= 1e-9
    assert abs((row_i["group_low_mean_income"] - row_b["group_low_mean_income"]) - row_i["group_low_mean_subsidy"]) <= 1e-9
    assert abs(
        (row_i["group_low_mean_income"] - row_b["group_low_mean_income"])
        - 0.1 * (last.loc[last["income_group"] == "low", "initial_income"].mean())
    ) <= 1e-6
