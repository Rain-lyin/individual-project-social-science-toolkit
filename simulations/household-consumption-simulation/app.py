"""Streamlit 交互界面：居民收入与家庭消费结构升级仿真实验平台。"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import load_config, validate_config  # noqa: E402
from src.experiment import build_experiment_comparison, run_model  # noqa: E402
from src.visualization import (  # noqa: E402
    make_consumption_shares_figure,
    make_group_policy_effect_figure,
    make_group_upgrade_figure,
    make_network_figure,
    make_policy_comparison_figure,
)

st.set_page_config(page_title="居民收入与家庭消费结构升级仿真实验平台", layout="wide")


def build_ui_config(n_agents, rounds, seed, growth_rate, peer_strength,
                    subsidy_enabled, subsidy_rate, subsidy_start) -> dict:
    cfg = copy.deepcopy(load_config(PROJECT_ROOT / "configs" / "baseline.json"))
    cfg["n_agents"] = int(n_agents)
    cfg["rounds"] = int(rounds)
    cfg["seed"] = int(seed)
    cfg["income"]["growth_rate_per_round"] = float(growth_rate)
    cfg["peer"]["influence_strength"] = float(peer_strength)
    cfg["intervention"] = {
        "enabled": bool(subsidy_enabled),
        "target_group": "low",
        "subsidy_rate": float(subsidy_rate),
        "start_round": int(subsidy_start),
        "basis": "initial_income",
    }
    validate_config(cfg)
    return cfg


def _show_fig(fig) -> None:
    st.pyplot(fig)
    import matplotlib.pyplot as plt
    plt.close(fig)


def _result_from_model(model) -> dict:
    return {
        "n_agents": model.n_agents,
        "rounds": model.rounds,
        "seed": model.seed,
        "initial_metrics": model.initial_metrics(),
        "final_metrics": model.final_metrics(),
        "round_metrics": model.round_metrics_dataframe(),
        "trajectory": model.trajectory_dataframe(),
        "initial_agents": model.initial_agents_dataframe(),
        "final_agents": model.final_agents_dataframe(),
        "edges": model.network_edges_dataframe(),
        "network_info": model.network_info(),
        "config": model.config,
    }


def _render_single(res: dict) -> None:
    final = res["final_metrics"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("终值家庭平均升级指数", f"{final['avg_upgrade_index']:.4f}")
    c2.metric("终值总支出加权升级指数", f"{final['weighted_upgrade_index']:.4f}")
    c3.metric("终值平均收入（元/期）", f"{final['mean_income']:.2f}")
    c4.metric("终值平均总消费（元/期）", f"{final['mean_total_consumption']:.2f}")
    st.caption(
        f"实验参数：Agent {res['n_agents']} 个，轮数 {res['rounds']}，seed={res['seed']}，"
        f"同伴影响强度={res['config']['peer']['influence_strength']}，"
        f"补贴={'开启' if res['config']['intervention']['enabled'] else '关闭'}。"
    )


def _render_network(res: dict) -> None:
    st.subheader("家庭社会关系网络结构（仿真数据）")
    info = res["network_info"]
    st.write(
        f"拓扑：{info['topology']}；节点 {info['nodes']}；边 {info['edges']}；"
        f"平均度 {info['average_degree']}；连通：{info['connected']}"
    )
    _show_fig(make_network_figure(res["initial_agents"], res["edges"]))


def _render_trends(res: dict) -> None:
    st.subheader("各收入组消费结构升级指数变化（仿真数据）")
    _show_fig(make_group_upgrade_figure(res["round_metrics"]))
    st.subheader("三类消费支出占比变化（仿真数据）")
    _show_fig(make_consumption_shares_figure(res["round_metrics"]))
    st.caption(
        "消费结构升级指数 =（发展型消费 + 享受型消费）/ 总消费；"
        "图中为家庭平均升级指数，CSV 同时给出总支出加权指标。"
    )


def _render_comparison(ab: dict) -> None:
    base_final = ab["base_final"]
    int_final = ab["int_final"]
    summary = ab["comparison_summary"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("基准终值平均升级指数", f"{base_final['avg_upgrade_index']:.4f}")
    c2.metric("干预终值平均升级指数", f"{int_final['avg_upgrade_index']:.4f}")
    c3.metric("全样本差异（百分点）",
              f"{(int_final['avg_upgrade_index'] - base_final['avg_upgrade_index']) * 100:.2f}")
    c4.metric("低收入组差异（百分点）",
              f"{(int_final['group_low_upgrade_index'] - base_final['group_low_upgrade_index']) * 100:.2f}")
    st.write(
        f"初始状态完全一致：**{summary['initial_states_identical']}**；"
        f"政策前 {summary['pre_intervention_rounds_compared']} 轮指标完全一致："
        f"**{summary['pre_intervention_metrics_identical']}**；"
        f"补贴开始轮次：第 {summary['intervention_start_round']} 轮。"
    )
    _show_fig(make_policy_comparison_figure(
        ab["base_round_metrics"], ab["int_round_metrics"], summary["intervention_start_round"]))
    _show_fig(make_group_policy_effect_figure(base_final, int_final))
    st.subheader("A/B 指标对照表（仿真数据）")
    st.dataframe(ab["comparison_df"], hide_index=True)
    st.caption(
        "补贴目标群体按干预前基准收入组固定为低收入组；"
        "补贴为初始收入的固定比例，自指定轮次起发放。仿真差异不是真实总体因果效应。"
    )


def _render_downloads(res: dict, ab: dict | None) -> None:
    st.subheader("实验数据下载")
    st.download_button(
        "下载逐轮指标 CSV（当前结果）",
        data=res["round_metrics"].to_csv(index=False).encode("utf-8-sig"),
        file_name="round_metrics.csv",
        mime="text/csv",
    )
    st.download_button(
        "下载最终家庭状态 CSV（当前结果）",
        data=res["final_agents"].to_csv(index=False).encode("utf-8-sig"),
        file_name="final_agents.csv",
        mime="text/csv",
    )
    if ab is not None:
        st.download_button(
            "下载 A/B 对照表 CSV",
            data=ab["comparison_df"].to_csv(index=False).encode("utf-8-sig"),
            file_name="experiment_comparison.csv",
            mime="text/csv",
        )


st.title("居民收入与家庭消费结构升级仿真实验平台")
st.caption(
    "规则型多智能体仿真（Mesa 3 + networkx）；使用合成家庭数据，不调用真实 LLM、"
    "付费 API 或真实调查数据库。所有图表均由当前参数实时计算生成。"
)

with st.sidebar:
    st.header("仿真参数设置")
    n_agents = st.slider("家庭 Agent 数量", min_value=10, max_value=300, value=100, step=10)
    rounds = st.slider("仿真轮数", min_value=5, max_value=60, value=30, step=1)
    seed = st.number_input("随机种子", min_value=0, max_value=999999, value=42, step=1)
    growth_rate = st.slider("每轮收入增长率", min_value=0.0, max_value=0.03, value=0.008,
                            step=0.001, format="%.3f")
    peer_strength = st.slider("同伴影响强度", min_value=0.0, max_value=0.8, value=0.4, step=0.1)
    st.divider()
    subsidy_enabled = st.checkbox("对低收入家庭实施收入补贴", value=False)
    subsidy_rate = st.slider("补贴比例（占初始收入）", min_value=0.0, max_value=0.30,
                             value=0.10, step=0.01, format="%.2f")
    subsidy_start = st.slider("补贴开始轮次", min_value=1, max_value=int(rounds),
                              value=min(5, int(rounds)), step=1)
    st.divider()
    run_button = st.button("开始仿真", type="primary")
    ab_button = st.button("运行 A/B 对照实验")
    st.caption("说明：点击按钮后才会运行模型；更改左侧参数会重置当前显示，请重新点击运行。")

if run_button:
    try:
        cfg = build_ui_config(n_agents, rounds, seed, growth_rate, peer_strength,
                              subsidy_enabled, subsidy_rate, subsidy_start)
        model = run_model(cfg)
        st.session_state["single"] = _result_from_model(model)
        st.session_state["active"] = "single"
        st.success("单次仿真运行完成。")
    except Exception as exc:  # noqa: BLE001
        st.error(f"仿真运行失败：{exc}")

if ab_button:
    try:
        base_cfg = build_ui_config(n_agents, rounds, seed, growth_rate, peer_strength,
                                   False, subsidy_rate, subsidy_start)
        int_cfg = build_ui_config(n_agents, rounds, seed, growth_rate, peer_strength,
                                  True, subsidy_rate, subsidy_start)
        base_model = run_model(base_cfg)
        int_model = run_model(int_cfg)
        comparison_df, comparison_summary = build_experiment_comparison(base_model, int_model)
        st.session_state["ab"] = {
            "base_result": _result_from_model(base_model),
            "int_result": _result_from_model(int_model),
            "base_round_metrics": base_model.round_metrics_dataframe(),
            "int_round_metrics": int_model.round_metrics_dataframe(),
            "base_final": base_model.final_metrics(),
            "int_final": int_model.final_metrics(),
            "comparison_df": comparison_df,
            "comparison_summary": comparison_summary,
            "seed": int(seed),
        }
        st.session_state["active"] = "ab"
        st.success("A/B 对照实验运行完成。")
    except Exception as exc:  # noqa: BLE001
        st.error(f"A/B 对照运行失败：{exc}")

single = st.session_state.get("single")
ab = st.session_state.get("ab")
active = st.session_state.get("active")
if single is None and ab is None:
    st.info("请在左侧设置参数后点击“开始仿真”或“运行 A/B 对照实验”。")
else:
    if active == "ab" and ab is not None:
        current = ab["base_result"]
        st.subheader("A/B 对照实验结果（低收入家庭补贴 vs 基准）")
        _render_comparison(ab)
    else:
        current = single if single is not None else ab["base_result"]
        st.subheader("单次仿真结果")
        _render_single(current)

    tab_network, tab_trends, tab_download, tab_info = st.tabs(
        ["网络结构", "收入组与消费结构趋势", "数据下载", "模型假设与研究局限"]
    )
    with tab_network:
        _render_network(current)
    with tab_trends:
        _render_trends(current)
    with tab_download:
        _render_downloads(current, ab if active == "ab" else None)
    with tab_info:
        st.markdown(
            """
            **模型假设（人为设定，不是真实调查结论）**
            - 家庭按初始收入分为低收入、中等收入、高收入三组；分组在仿真过程中固定。
            - 每轮收入按固定增长率增长并叠加同 seed 下相同的外生随机冲击；低收入补贴自指定轮次起按初始收入固定比例发放。
            - 消费分为生存型、发展型、享受型三类简化类别；先满足基本需求，剩余预算按发展/享受偏好分配。
            - 同伴效应使用上一轮邻居的收入组平均升级指数与消费结构，通过同步更新影响家庭消费倾向与发展偏好，不由循环顺序制造。
            - 消费预算受收入约束，消费、储蓄非负；总消费不超过可用预算。

            **指标口径**
            - 消费结构升级指数 =（发展型消费 + 享受型消费）/ 总消费；取值 0–1。
            - 页面主指标为家庭等权平均升级指数；CSV 同时报告总支出加权升级指数，两者含义不同。
            - 辅助模拟口径：1−模拟恩格尔系数、模拟教育文化娱乐支出占比；仅为简化指标，不等同于真实统计分类。

            **研究局限与边界**
            - 本平台使用合成家庭数据与规则型 Agent，结果不是 CFPS/CHFS 等真实调查数据的实证结果，也不能直接外推真实总体。
            - 未调用真实 LLM、付费 API 或外部模型服务；无 API 费用。
            - 模型用于课程仿真方法训练与机制演示，不构成因果识别或政策效果评估。
            """
        )
