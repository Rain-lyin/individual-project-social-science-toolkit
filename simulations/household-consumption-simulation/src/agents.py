"""家庭 Agent 定义与属性记录。"""
from __future__ import annotations

from mesa import Agent

AGENT_RECORD_FIELDS = [
    "round", "household_id", "node_id", "income_group",
    "initial_income", "market_income", "current_income", "subsidy_amount",
    "household_size", "mpc", "savings", "savings_rate",
    "basic_needs", "basic_needs_met", "consumption_preference", "peer_influence",
    "effective_apc", "effective_preference", "peer_weight", "neighbor_avg_upgrade_prev",
    "survival_consumption", "development_consumption", "enjoyment_consumption",
    "total_consumption", "upgrade_index",
    "survival_share", "development_share", "enjoyment_share",
    "food_consumption", "education_consumption", "engel_complement", "education_share",
]


class HouseholdAgent(Agent):
    """一个家庭 Agent：固定收入组、收入、MPC、基本需求与消费结构状态。"""

    def __init__(
        self,
        model,
        household_id: str,
        node_id: int,
        income_group: str,
        initial_income: float,
        household_size: int,
        mpc: float,
        basic_needs: float,
        consumption_preference: float,
        peer_influence: float,
    ):
        super().__init__(model)
        self.household_id = household_id
        self.node_id = int(node_id)
        self.income_group = income_group
        self.initial_income = float(initial_income)
        self.market_income = float(initial_income)
        self.current_income = float(initial_income)
        self.subsidy_amount = 0.0
        self.household_size = int(household_size)
        self.mpc = float(mpc)
        self.savings = 0.0
        self.savings_rate = 0.0
        self.basic_needs = float(basic_needs)
        self.basic_needs_met = False
        self.consumption_preference = float(consumption_preference)
        self.peer_influence = float(peer_influence)
        self.effective_apc = float(mpc)
        self.effective_preference = float(consumption_preference)
        self.peer_weight = 0.0
        self.neighbor_avg_upgrade_prev = 0.0
        self.survival_consumption = 0.0
        self.development_consumption = 0.0
        self.enjoyment_consumption = 0.0
        self.total_consumption = 0.0
        self.upgrade_index = 0.0
        self.survival_share = 0.0
        self.development_share = 0.0
        self.enjoyment_share = 0.0
        self.food_consumption = 0.0
        self.education_consumption = 0.0
        self.engel_complement = 0.0
        self.education_share = 0.0

    def snapshot_state(self) -> dict:
        """返回同步更新所需的上一轮状态快照。"""
        return {
            "household_id": self.household_id,
            "income_group": self.income_group,
            "current_income": self.current_income,
            "market_income": self.market_income,
            "subsidy_amount": self.subsidy_amount,
            "consumption_preference": self.consumption_preference,
            "peer_influence": self.peer_influence,
            "development_consumption": self.development_consumption,
            "enjoyment_consumption": self.enjoyment_consumption,
            "survival_consumption": self.survival_consumption,
            "total_consumption": self.total_consumption,
            "upgrade_index": self.upgrade_index,
            "savings": self.savings,
            "savings_rate": self.savings_rate,
        }

    def apply_update(self, update: dict) -> None:
        """把同步计算得到的下一轮状态写入 Agent。"""
        for key, value in update.items():
            setattr(self, key, value)

    def to_record(self, round_no: int) -> dict:
        record = {"round": int(round_no)}
        for field in AGENT_RECORD_FIELDS:
            if field in ("round",):
                continue
            value = getattr(self, field)
            if isinstance(value, float):
                value = round(value, 8)
            record[field] = value
        return record
