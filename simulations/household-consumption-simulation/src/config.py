"""配置加载、继承合并与参数校验。"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

GROUPS = ("low", "medium", "high")
TOPOLOGIES = ("small_world", "random", "scale_free")


def deep_merge(base: dict, override: dict) -> dict:
    """递归合并两个配置字典；override 中的值优先。"""
    result = copy.deepcopy(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def load_config(path: str | Path) -> dict:
    """读取 JSON 配置，支持 extends 相对继承并返回解析后的完整配置。"""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"配置文件不存在：{path}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("配置文件根节点必须是 JSON 对象")
    if "extends" in raw:
        parent_path = (path.parent / raw["extends"]).resolve()
        if parent_path == path.resolve():
            raise ValueError("配置 extends 不能指向自身")
        parent = load_config(parent_path)
        child = {k: v for k, v in raw.items() if k != "extends"}
        merged = deep_merge(parent, child)
    else:
        merged = raw
    validate_config(merged)
    return merged


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_config(config: dict) -> None:
    """对仿真配置进行严格校验；非法参数抛出 ValueError。"""
    _require(isinstance(config, dict), "配置必须是 dict")
    for key in ("n_agents", "rounds", "seed", "network", "income", "household", "peer", "measurement", "intervention"):
        _require(key in config, f"缺少配置项：{key}")

    n = config["n_agents"]
    _require(isinstance(n, int) and not isinstance(n, bool) and 2 <= n <= 1000,
             "n_agents 必须是 2–1000 的整数")
    rounds = config["rounds"]
    _require(isinstance(rounds, int) and not isinstance(rounds, bool) and 1 <= rounds <= 500,
             "rounds 必须是 1–500 的整数")
    seed = config["seed"]
    _require(isinstance(seed, int) and not isinstance(seed, bool) and seed >= 0,
             "seed 必须是非负整数")

    net = config["network"]
    _require(isinstance(net, dict) and net.get("topology") in TOPOLOGIES,
             f"network.topology 必须是 {TOPOLOGIES} 之一")
    topo = net["topology"]
    if topo == "small_world":
        k = net.get("k")
        _require(isinstance(k, int) and not isinstance(k, bool) and k >= 2 and k % 2 == 0 and k < n,
                 "small_world 的 k 必须是小于 n_agents 的正偶数")
        p = net.get("rewire_probability")
        _require(_is_number(p) and 0.0 <= p <= 1.0, "rewire_probability 必须在 [0,1]")
    elif topo == "random":
        p = net.get("p", net.get("rewire_probability"))
        _require(_is_number(p) and 0.0 <= p <= 1.0, "random 网络的 p 必须在 [0,1]")
    elif topo == "scale_free":
        m = net.get("m")
        _require(isinstance(m, int) and not isinstance(m, bool) and 1 <= m < n,
                 "scale_free 的 m 必须是 1 到 n_agents-1 的整数")

    inc = config["income"]
    _require(isinstance(inc, dict), "income 必须是对象")
    rate = inc.get("growth_rate_per_round")
    _require(_is_number(rate) and 0.0 <= rate <= 1.0, "growth_rate_per_round 必须在 [0,1]")
    sigma = inc.get("shock_sigma")
    _require(_is_number(sigma) and 0.0 <= sigma <= 1.0, "shock_sigma 必须在 [0,1]")
    shares = inc.get("group_shares")
    _require(isinstance(shares, dict) and set(shares) == set(GROUPS), "group_shares 必须包含 low/medium/high")
    _require(all(_is_number(v) and v > 0 for v in shares.values()), "group_shares 各组份额必须为正数")
    _require(abs(sum(shares.values()) - 1.0) < 1e-6, "group_shares 之和必须为 1")
    ranges = inc.get("group_ranges")
    _require(isinstance(ranges, dict) and set(ranges) == set(GROUPS), "group_ranges 必须包含 low/medium/high")
    for g, pair in ranges.items():
        _require(isinstance(pair, (list, tuple)) and len(pair) == 2, f"group_ranges[{g}] 必须是 [lo, hi]")
        _require(_is_number(pair[0]) and _is_number(pair[1]) and 0 <= pair[0] <= pair[1],
                 f"group_ranges[{g}] 必须满足 0 <= lo <= hi")
    mpc = inc.get("mpc_by_group")
    _require(isinstance(mpc, dict) and set(mpc) == set(GROUPS), "mpc_by_group 必须包含 low/medium/high")
    _require(all(_is_number(v) and 0 < v <= 1 for v in mpc.values()), "mpc_by_group 各组 MPC 必须在 (0,1]")
    for key in ("mpc_noise",):
        v = inc.get(key)
        _require(_is_number(v) and v >= 0, f"{key} 必须是非负数")
    for key in ("min_mpc", "max_mpc"):
        v = inc.get(key)
        _require(_is_number(v) and 0 < v <= 1, f"{key} 必须在 (0,1]")
    _require(inc["min_mpc"] <= inc["max_mpc"], "min_mpc 不能大于 max_mpc")

    hh = config["household"]
    _require(isinstance(hh, dict), "household 必须是对象")
    smin, smax = hh.get("size_min"), hh.get("size_max")
    _require(isinstance(smin, int) and isinstance(smax, int) and not isinstance(smin, bool)
             and not isinstance(smax, bool) and 1 <= smin <= smax, "household size_min/size_max 非法")
    _require(_is_number(hh.get("basic_need_per_capita")) and hh["basic_need_per_capita"] > 0,
             "basic_need_per_capita 必须为正数")
    mult = hh.get("basic_need_group_multiplier")
    _require(isinstance(mult, dict) and set(mult) == set(GROUPS)
             and all(_is_number(v) and v > 0 for v in mult.values()),
             "basic_need_group_multiplier 必须为三组正数")
    pref = hh.get("preference_by_group")
    _require(isinstance(pref, dict) and set(pref) == set(GROUPS)
             and all(_is_number(v) and 0 <= v <= 1 for v in pref.values()),
             "preference_by_group 必须为三组 [0,1] 数值")
    _require(_is_number(hh.get("preference_noise")) and hh["preference_noise"] >= 0,
             "preference_noise 必须是非负数")
    _require(_is_number(hh.get("preference_min")) and _is_number(hh.get("preference_max"))
             and 0 <= hh["preference_min"] <= hh["preference_max"] <= 1,
             "preference_min/max 必须在 [0,1] 且 min<=max")
    _require(_is_number(hh.get("peer_susceptibility_min")) and _is_number(hh.get("peer_susceptibility_max"))
             and 0 <= hh["peer_susceptibility_min"] <= hh["peer_susceptibility_max"],
             "peer_susceptibility_min/max 非法")

    peer = config["peer"]
    _require(isinstance(peer, dict), "peer 必须是对象")
    _require(_is_number(peer.get("influence_strength")) and 0 <= peer["influence_strength"] <= 1,
             "peer.influence_strength 必须在 [0,1]")
    _require(_is_number(peer.get("apc_gain")) and peer["apc_gain"] >= 0, "peer.apc_gain 必须非负")
    _require(_is_number(peer.get("max_weight")) and 0 <= peer["max_weight"] <= 1,
             "peer.max_weight 必须在 [0,1]")
    _require(_is_number(peer.get("min_apc")) and _is_number(peer.get("max_apc"))
             and 0 < peer["min_apc"] <= peer["max_apc"] <= 1, "peer min_apc/max_apc 非法")

    meas = config["measurement"]
    _require(isinstance(meas, dict), "measurement 必须是对象")
    _require(_is_number(meas.get("food_share_of_survival")) and 0 <= meas["food_share_of_survival"] <= 1,
             "measurement.food_share_of_survival 必须在 [0,1]")
    _require(_is_number(meas.get("education_share_of_development"))
             and 0 <= meas["education_share_of_development"] <= 1,
             "measurement.education_share_of_development 必须在 [0,1]")

    interv = config["intervention"]
    _require(isinstance(interv, dict), "intervention 必须是对象")
    _require(isinstance(interv.get("enabled"), bool), "intervention.enabled 必须是布尔值")
    _require(interv.get("target_group") in GROUPS, "intervention.target_group 必须是 low/medium/high")
    _require(_is_number(interv.get("subsidy_rate")) and 0 <= interv["subsidy_rate"] <= 1,
             "intervention.subsidy_rate 必须在 [0,1]")
    start = interv.get("start_round")
    _require(isinstance(start, int) and not isinstance(start, bool) and start >= 1,
             "intervention.start_round 必须是正整数")
    if interv.get("enabled") is True:
        _require(start <= rounds, "启用干预时 intervention.start_round 不能超过 rounds")
    _require(interv.get("basis") == "initial_income", "intervention.basis 仅支持 initial_income")

    if "sensitivity" in config:
        sens = config["sensitivity"]
        _require(isinstance(sens, dict), "sensitivity 必须是对象")
        if "peer_values" in sens:
            vals = sens["peer_values"]
            _require(isinstance(vals, list) and len(vals) > 0
                     and all(_is_number(v) and 0 <= v <= 1 for v in vals),
                     "sensitivity.peer_values 必须是 [0,1] 数值列表")
        if "base_seed" in sens:
            _require(isinstance(sens["base_seed"], int) and sens["base_seed"] >= 0,
                     "sensitivity.base_seed 必须是非负整数")
        if "multi_seed_count" in sens:
            _require(isinstance(sens["multi_seed_count"], int) and sens["multi_seed_count"] >= 1,
                     "sensitivity.multi_seed_count 必须是正整数")
        if "multi_seed_start" in sens:
            _require(isinstance(sens["multi_seed_start"], int) and sens["multi_seed_start"] >= 0,
                     "sensitivity.multi_seed_start 必须是非负整数")
    if "output" in config:
        _require(isinstance(config["output"], dict), "output 必须是对象")
        if "figures_dpi" in config["output"]:
            dpi = config["output"]["figures_dpi"]
            _require(isinstance(dpi, int) and not isinstance(dpi, bool) and dpi >= 72,
                     "output.figures_dpi 必须是不小于 72 的整数")
