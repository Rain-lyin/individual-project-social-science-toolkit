"""宏观与分组指标计算。"""
from __future__ import annotations

from statistics import fmean

from .config import GROUPS


def safe_ratio(numerator: float, denominator: float, default: float = 0.0) -> float:
    """安全比值；分母为 0 时返回默认值（总消费为 0 时占比按 0 处理）。"""
    if denominator is None or abs(denominator) < 1e-15:
        return default
    return numerator / denominator


def _group_metrics(agents: list, group: str) -> dict:
    selected = [a for a in agents if a.income_group == group]
    if not selected:
        return {
            f"group_{group}_n": 0,
            f"group_{group}_upgrade_index": 0.0,
            f"group_{group}_weighted_upgrade_index": 0.0,
            f"group_{group}_mean_income": 0.0,
            f"group_{group}_mean_total_consumption": 0.0,
            f"group_{group}_mean_savings_rate": 0.0,
            f"group_{group}_mean_subsidy": 0.0,
            f"group_{group}_survival_share": 0.0,
        }
    total = sum(a.total_consumption for a in selected)
    survival = sum(a.survival_consumption for a in selected)
    upgraded = sum(a.development_consumption + a.enjoyment_consumption for a in selected)
    return {
        f"group_{group}_n": len(selected),
        f"group_{group}_upgrade_index": fmean(a.upgrade_index for a in selected),
        f"group_{group}_weighted_upgrade_index": safe_ratio(upgraded, total),
        f"group_{group}_mean_income": fmean(a.current_income for a in selected),
        f"group_{group}_mean_total_consumption": fmean(a.total_consumption for a in selected),
        f"group_{group}_mean_savings_rate": fmean(a.savings_rate for a in selected),
        f"group_{group}_mean_subsidy": fmean(a.subsidy_amount for a in selected),
        f"group_{group}_survival_share": safe_ratio(survival, total),
    }


def compute_round_metrics(agents: list, round_no: int) -> dict:
    """计算某一轮的全体与分组指标（均来自 Agent 的真实状态）。

    约定：
    - avg_upgrade_index：家庭级升级指数的算术平均（每个家庭等权）。
    - weighted_upgrade_index：总支出加权占比 (Σ发展+Σ享受)/Σ总消费。
    - survival_share / development_share / enjoyment_share：总支出加权占比。
    - 所有比值在总消费为 0 时返回 0，不产生 NaN。
    """
    agents = list(agents)
    n = len(agents)
    total = sum(a.total_consumption for a in agents)
    survival = sum(a.survival_consumption for a in agents)
    development = sum(a.development_consumption for a in agents)
    enjoyment = sum(a.enjoyment_consumption for a in agents)
    upgraded = development + enjoyment
    metrics = {
        "round": int(round_no),
        "n_agents": n,
        "mean_income": fmean(a.current_income for a in agents),
        "mean_market_income": fmean(a.market_income for a in agents),
        "mean_subsidy": fmean(a.subsidy_amount for a in agents),
        "subsidy_total": sum(a.subsidy_amount for a in agents),
        "mean_total_consumption": fmean(a.total_consumption for a in agents),
        "mean_savings": fmean(a.savings for a in agents),
        "mean_savings_rate": fmean(a.savings_rate for a in agents),
        "survival_share": safe_ratio(survival, total),
        "development_share": safe_ratio(development, total),
        "enjoyment_share": safe_ratio(enjoyment, total),
        "avg_upgrade_index": fmean(a.upgrade_index for a in agents),
        "weighted_upgrade_index": safe_ratio(upgraded, total),
        "mean_engel_complement": fmean(a.engel_complement for a in agents),
        "mean_education_share": fmean(a.education_share for a in agents),
        "mean_survival_consumption": fmean(a.survival_consumption for a in agents),
        "mean_development_consumption": fmean(a.development_consumption for a in agents),
        "mean_enjoyment_consumption": fmean(a.enjoyment_consumption for a in agents),
        "basic_needs_met_rate": fmean(1.0 if a.basic_needs_met else 0.0 for a in agents),
        "unmet_basic_needs_count": sum(0 if a.basic_needs_met else 1 for a in agents),
    }
    for g in GROUPS:
        metrics.update(_group_metrics(agents, g))
    return metrics
