"""Mesa 世界层：家庭收入、预算约束、消费分配与同步同伴互动。"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import random
from statistics import fmean

import pandas as pd
from mesa import Model
from mesa.space import NetworkGrid

from .agents import HouseholdAgent
from .config import GROUPS, validate_config
from .metrics import compute_round_metrics, safe_ratio
from .network import build_network, network_edges, network_info


def _clip(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


class HouseholdConsumptionModel(Model):
    """100 个家庭在固定社会网络中同步更新收入与消费结构的规则型 ABM。"""

    def __init__(self, config: dict, seed: int | None = None):
        cfg = copy.deepcopy(config)
        validate_config(cfg)
        self.seed = int(cfg["seed"] if seed is None else seed)
        if self.seed < 0:
            raise ValueError("seed 不能为负数")
        cfg["seed"] = self.seed
        # Mesa 3.5 使用 rng= 参数（seed= 已弃用）；模型自身随机流由独立 seeded RNG 控制
        super().__init__(rng=self.seed)
        self.config = cfg
        self.model_version = str(cfg.get("model_version", "1.0.0"))
        self.model_name = str(cfg.get("model_name", "household-consumption-simulation"))
        self.n_agents = int(cfg["n_agents"])
        self.rounds = int(cfg["rounds"])
        self.round = 0
        self.intervention = copy.deepcopy(cfg["intervention"])
        self._min_apc = float(cfg["peer"]["min_apc"])
        self._max_apc = float(cfg["peer"]["max_apc"])
        self._pref_min = float(cfg["household"]["preference_min"])
        self._pref_max = float(cfg["household"]["preference_max"])
        self._food_share = float(cfg["measurement"]["food_share_of_survival"])
        self._edu_share = float(cfg["measurement"]["education_share_of_development"])

        self._init_rng = random.Random(self.seed)
        self._shock_rng = random.Random(self.seed + 1_000_003)

        self.network = build_network(self.n_agents, cfg["network"], seed=self.seed)
        self.grid = NetworkGrid(self.network)
        self._edge_records = network_edges(self.network)

        groups = self._assign_groups()
        self._create_agents(groups)
        self._agents_by_id = {a.household_id: a for a in self.agents}
        self._agents_by_node = {a.node_id: a for a in self.agents}

        self.trajectory_records: list[dict] = []
        self.round_metrics_records: list[dict] = []
        self._initialize_round_zero()

    # ------------------------------------------------------------------
    # 初始化
    # ------------------------------------------------------------------
    def _assign_groups(self) -> list[str]:
        shares = self.config["income"]["group_shares"]
        n = self.n_agents
        counts = {g: int(round(n * float(shares[g]))) for g in GROUPS}
        diff = n - sum(counts.values())
        # 余数归入中收入组（若中收入组为 0 则归入第一组），保证总数等于 n
        adjust_group = "medium" if counts["medium"] > 0 else GROUPS[0]
        counts[adjust_group] += diff
        if any(v < 0 for v in counts.values()):  # 极小 n 的保护
            counts = {g: 1 for g in GROUPS}
            while sum(counts.values()) < n:
                counts["medium"] += 1
            while sum(counts.values()) > n:
                for g in ("high", "low", "medium"):
                    if counts[g] > 0 and sum(counts.values()) > n:
                        counts[g] -= 1
        labels = []
        for g in GROUPS:
            labels.extend([g] * counts[g])
        self._init_rng.shuffle(labels)
        return labels

    def _create_agents(self, groups: list[str]) -> None:
        inc = self.config["income"]
        hh = self.config["household"]
        for node_id, group in enumerate(groups):
            lo, hi = inc["group_ranges"][group]
            initial_income = self._init_rng.uniform(float(lo), float(hi))
            household_size = self._init_rng.randint(int(hh["size_min"]), int(hh["size_max"]))
            base_mpc = float(inc["mpc_by_group"][group])
            noise = self._init_rng.uniform(-float(inc["mpc_noise"]), float(inc["mpc_noise"]))
            mpc = _clip(base_mpc + noise, float(inc["min_mpc"]), float(inc["max_mpc"]))
            base_pref = float(hh["preference_by_group"][group])
            pnoise = self._init_rng.uniform(-float(hh["preference_noise"]), float(hh["preference_noise"]))
            preference = _clip(base_pref + pnoise, self._pref_min, self._pref_max)
            susceptibility = self._init_rng.uniform(
                float(hh["peer_susceptibility_min"]), float(hh["peer_susceptibility_max"])
            )
            basic_needs = (
                float(hh["basic_need_per_capita"])
                * household_size
                * float(hh["basic_need_group_multiplier"][group])
            )
            agent = HouseholdAgent(
                self,
                household_id=f"H{node_id + 1:03d}",
                node_id=node_id,
                income_group=group,
                initial_income=initial_income,
                household_size=household_size,
                mpc=mpc,
                basic_needs=basic_needs,
                consumption_preference=preference,
                peer_influence=susceptibility,
            )
            self.grid.place_agent(agent, node_id)
            agent.pos = node_id

    def _initialize_round_zero(self) -> None:
        """第 0 轮：不启用同伴效应，按初始收入与自身 MPC/偏好分配消费。"""
        for agent in sorted(self.agents, key=lambda a: a.household_id):
            apc = _clip(agent.mpc, self._min_apc, self._max_apc)
            pref = _clip(agent.consumption_preference, self._pref_min, self._pref_max)
            update = self._allocate_consumption(
                current_income=agent.current_income,
                market_income=agent.market_income,
                subsidy_amount=0.0,
                apc=apc,
                preference=pref,
                basic_needs=agent.basic_needs,
            )
            update.update({
                "effective_apc": apc,
                "effective_preference": pref,
                "peer_weight": 0.0,
                "neighbor_avg_upgrade_prev": 0.0,
            })
            agent.apply_update(update)
        self.round = 0
        self._record_round(0)

    # ------------------------------------------------------------------
    # 预算约束与消费分配
    # ------------------------------------------------------------------
    def _allocate_consumption(
        self,
        current_income: float,
        market_income: float,
        subsidy_amount: float,
        apc: float,
        preference: float,
        basic_needs: float,
    ) -> dict:
        """在预算约束内分配生存型、发展型、享受型消费。

        规则：
        1. 消费预算 = min(当前收入, max(当前收入 × 有效 APC, min(当前收入, 基本需求))).
        2. 收入不足以覆盖基本需求时，全部收入用于生存型消费，发展与享受型为 0，基本需求部分未满足；
        3. 收入足以覆盖基本需求时，先满足基本需求（生存型），剩余预算按有效偏好分配给发展型与享受型；
        4. 总消费 ≤ 当前收入，储蓄 = 收入 − 总消费 ≥ 0。
        """
        current_income = max(0.0, float(current_income))
        basic_needs = max(0.0, float(basic_needs))
        if current_income <= 0.0:
            survival = development = enjoyment = 0.0
            total = 0.0
            basic_needs_met = False
            savings = 0.0
            savings_rate = 0.0
        else:
            target_budget = current_income * apc
            floor_budget = min(current_income, basic_needs)
            budget = min(current_income, max(target_budget, floor_budget))
            budget = max(0.0, budget)
            if current_income < basic_needs:
                survival = budget
                development = 0.0
                enjoyment = 0.0
                basic_needs_met = False
            else:
                survival = basic_needs
                discretionary = max(0.0, budget - survival)
                development = discretionary * preference
                enjoyment = discretionary - development
                basic_needs_met = True
            total = survival + development + enjoyment
            # 防止浮点舍入导致总消费略超收入
            if total > current_income:
                scale = current_income / total if total > 0 else 0.0
                survival *= scale
                development *= scale
                enjoyment *= scale
                total = survival + development + enjoyment
            savings = max(0.0, current_income - total)
            savings_rate = safe_ratio(savings, current_income)

        survival_share = safe_ratio(survival, total)
        development_share = safe_ratio(development, total)
        enjoyment_share = safe_ratio(enjoyment, total)
        upgrade_index = safe_ratio(development + enjoyment, total)
        food = survival * self._food_share
        education = development * self._edu_share
        engel_complement = 1.0 - safe_ratio(food, total) if total > 0 else 0.0
        engel_complement = _clip(engel_complement, 0.0, 1.0)
        education_measure = safe_ratio(education, total)

        return {
            "market_income": float(market_income),
            "subsidy_amount": float(subsidy_amount),
            "current_income": current_income,
            "savings": float(savings),
            "savings_rate": float(savings_rate),
            "basic_needs_met": bool(basic_needs_met),
            "survival_consumption": float(survival),
            "development_consumption": float(development),
            "enjoyment_consumption": float(enjoyment),
            "total_consumption": float(total),
            "upgrade_index": float(upgrade_index),
            "survival_share": float(survival_share),
            "development_share": float(development_share),
            "enjoyment_share": float(enjoyment_share),
            "food_consumption": float(food),
            "education_consumption": float(education),
            "engel_complement": float(engel_complement),
            "education_share": float(education_measure),
        }

    # ------------------------------------------------------------------
    # 单轮同步更新
    # ------------------------------------------------------------------
    def _neighbor_ids(self, agent: HouseholdAgent) -> list[str]:
        neighbors = self.grid.get_neighbors(agent.node_id, include_center=False)
        return sorted(str(n.household_id) for n in neighbors)

    def _compute_next_state(
        self,
        agent: HouseholdAgent,
        round_no: int,
        prev_states: dict,
        shock: float,
    ) -> dict:
        """依据上一轮状态快照计算某 Agent 的下一轮完整状态（不读取本轮已更新状态）。"""
        inc = self.config["income"]
        peer_cfg = self.config["peer"]
        growth = float(inc["growth_rate_per_round"])
        shock_factor = max(0.0, 1.0 + float(shock))
        market_income = max(0.0, agent.market_income * (1.0 + growth) * shock_factor)

        intervention = self.config["intervention"]
        subsidy = 0.0
        if (
            intervention["enabled"]
            and round_no >= int(intervention["start_round"])
            and agent.income_group == intervention["target_group"]
        ):
            subsidy = float(intervention["subsidy_rate"]) * agent.initial_income
        current_income = max(0.0, market_income + subsidy)

        own_prev = prev_states[agent.household_id]
        neighbor_ids = self._neighbor_ids(agent)
        own_prev_dev_share = safe_ratio(
            own_prev["development_consumption"],
            own_prev["development_consumption"] + own_prev["enjoyment_consumption"],
            default=own_prev["consumption_preference"],
        )
        if neighbor_ids:
            neighbor_prev = [prev_states[nid] for nid in neighbor_ids]
            neighbor_upgrade = fmean(p["upgrade_index"] for p in neighbor_prev)
            neighbor_dev_share = fmean(
                safe_ratio(
                    p["development_consumption"],
                    p["development_consumption"] + p["enjoyment_consumption"],
                    default=p["consumption_preference"],
                )
                for p in neighbor_prev
            )
            weight = min(
                float(peer_cfg["max_weight"]),
                float(peer_cfg["influence_strength"]) * float(agent.peer_influence),
            )
            weight = max(0.0, weight)
        else:
            neighbor_upgrade = own_prev["upgrade_index"]
            neighbor_dev_share = own_prev_dev_share
            weight = 0.0

        upgrade_gap = neighbor_upgrade - own_prev["upgrade_index"]
        apc = _clip(
            agent.mpc + weight * float(peer_cfg["apc_gain"]) * upgrade_gap,
            self._min_apc,
            self._max_apc,
        )
        preference = _clip(
            (1.0 - weight) * agent.consumption_preference + weight * neighbor_dev_share,
            self._pref_min,
            self._pref_max,
        )
        update = self._allocate_consumption(
            current_income=current_income,
            market_income=market_income,
            subsidy_amount=subsidy,
            apc=apc,
            preference=preference,
            basic_needs=agent.basic_needs,
        )
        update.update({
            "effective_apc": float(apc),
            "effective_preference": float(preference),
            "peer_weight": float(weight),
            "neighbor_avg_upgrade_prev": float(neighbor_upgrade),
        })
        return update

    def step(self) -> None:
        """推进一轮：先保存上一轮快照，再对全部 Agent 同步计算并统一写回。"""
        round_no = self.round + 1
        ordered = sorted(self.agents, key=lambda a: a.household_id)
        prev_states = {a.household_id: a.snapshot_state() for a in ordered}
        sigma = float(self.config["income"]["shock_sigma"])
        shocks = {
            a.household_id: (self._shock_rng.gauss(0.0, sigma) if sigma > 0 else 0.0)
            for a in ordered
        }
        pending = {
            a.household_id: self._compute_next_state(a, round_no, prev_states, shocks[a.household_id])
            for a in ordered
        }
        # 第二轮循环统一写回：任何 Agent 计算时都只读取 prev_states，避免循环顺序制造伪同伴效应
        for agent in ordered:
            agent.apply_update(pending[agent.household_id])
        self.round = round_no
        self._record_round(round_no)

    def run(self) -> "HouseholdConsumptionModel":
        """从当前轮运行至配置的 rounds 轮。"""
        while self.round < self.rounds:
            self.step()
        return self

    # ------------------------------------------------------------------
    # 记录与导出
    # ------------------------------------------------------------------
    def _record_round(self, round_no: int) -> None:
        ordered = sorted(self.agents, key=lambda a: a.household_id)
        for agent in ordered:
            self.trajectory_records.append(agent.to_record(round_no))
        self.round_metrics_records.append(compute_round_metrics(ordered, round_no))

    def trajectory_dataframe(self) -> pd.DataFrame:
        return pd.DataFrame(self.trajectory_records)

    def round_metrics_dataframe(self) -> pd.DataFrame:
        return pd.DataFrame(self.round_metrics_records)

    def initial_agents_dataframe(self) -> pd.DataFrame:
        return pd.DataFrame([r for r in self.trajectory_records if r["round"] == 0])

    def final_agents_dataframe(self) -> pd.DataFrame:
        return pd.DataFrame([r for r in self.trajectory_records if r["round"] == self.round])

    def network_edges(self) -> list[dict]:
        """返回当前网络的排序边列表。"""
        return [dict(edge) for edge in self._edge_records]

    def network_edges_dataframe(self) -> pd.DataFrame:
        return pd.DataFrame(self._edge_records, columns=["source", "target"])

    def network_info(self) -> dict:
        info = network_info(self.network, self.config["network"])
        groups = {a.node_id: a.income_group for a in self.agents}
        edges = list(self.network.edges())
        if edges:
            cross = sum(1 for u, v in edges if groups.get(u) != groups.get(v))
            info["cross_income_group_edge_ratio"] = round(cross / len(edges), 6)
        else:
            info["cross_income_group_edge_ratio"] = 0.0
        return info

    def initial_metrics(self) -> dict:
        return copy.deepcopy(self.round_metrics_records[0])

    def final_metrics(self) -> dict:
        return copy.deepcopy(self.round_metrics_records[-1])

    def canonical_data(self) -> dict:
        """用于跨运行复现比较的模型数据（不含时间戳、耗时、路径等元信息）。"""
        return {
            "trajectories": self.trajectory_records,
            "round_metrics": self.round_metrics_records,
        }

    def data_sha256(self) -> str:
        payload = json.dumps(
            self.canonical_data(),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def validate_invariants(self, tolerance: float = 1e-6) -> None:
        """对当前 Agent 状态做硬性经济逻辑检查；不满足时抛出 AssertionError。"""
        for a in self.agents:
            numeric = [
                a.initial_income, a.market_income, a.current_income, a.subsidy_amount,
                a.savings, a.savings_rate, a.survival_consumption,
                a.development_consumption, a.enjoyment_consumption,
                a.total_consumption, a.upgrade_index, a.food_consumption,
                a.education_consumption, a.engel_complement, a.education_share,
            ]
            assert all(math.isfinite(float(v)) for v in numeric), f"{a.household_id} 存在非有限数值"
            assert a.current_income >= -tolerance, "收入为负"
            assert a.savings >= -tolerance, "储蓄为负"
            assert a.survival_consumption >= -tolerance, "生存型消费为负"
            assert a.development_consumption >= -tolerance, "发展型消费为负"
            assert a.enjoyment_consumption >= -tolerance, "享受型消费为负"
            assert a.total_consumption >= -tolerance, "总消费为负"
            assert a.total_consumption <= a.current_income + tolerance, "总消费超过可用预算"
            parts = a.survival_consumption + a.development_consumption + a.enjoyment_consumption
            assert abs(parts - a.total_consumption) <= tolerance, "三类消费之和与总消费不一致"
            assert -tolerance <= a.upgrade_index <= 1.0 + tolerance, "升级指数超出 [0,1]"
            if a.total_consumption > tolerance:
                share_sum = a.survival_share + a.development_share + a.enjoyment_share
                assert abs(share_sum - 1.0) <= tolerance, "消费占比之和不等于 1"
            else:
                assert a.survival_share == a.development_share == a.enjoyment_share == 0.0
