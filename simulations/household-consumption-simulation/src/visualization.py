"""真实仿真结果的可视化（中文字体自适应、300dpi PNG）。"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg", force=True)
import matplotlib.pyplot as plt  # noqa: E402
import networkx as nx  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

SIM_NOTE = "注：本图基于合成家庭 Agent 的仿真数据，不代表真实调查数据或因果结论。"
COLORS = {
    "low": "#4C78A8",
    "medium": "#F58518",
    "high": "#54A24B",
    "baseline": "#4C78A8",
    "intervention": "#E45756",
    "survival": "#9E9E9E",
    "development": "#4C78A8",
    "enjoyment": "#F58518",
    "overall": "#222222",
}
GROUP_LABELS = {"low": "低收入组", "medium": "中等收入组", "high": "高收入组"}


def configure_chinese_font() -> str:
    """仅通过字体族名配置中文字体，不写死本机绝对字体路径。"""
    available = {f.name for f in font_manager.fontManager.ttflist}
    candidates = [
        "Microsoft YaHei", "SimHei", "SimSun", "Noto Sans CJK SC",
        "Source Han Sans SC", "WenQuanYi Micro Hei", "Arial Unicode MS", "DejaVu Sans",
    ]
    chosen = next((name for name in candidates if name in available), None)
    family = [chosen] if chosen else ["DejaVu Sans"]
    if chosen and chosen != "DejaVu Sans":
        family.append("DejaVu Sans")
    plt.rcParams["font.sans-serif"] = family
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.facecolor"] = "white"
    plt.rcParams["axes.facecolor"] = "white"
    return chosen or "DejaVu Sans"


def _style_axes(ax, title: str | None = None, xlabel: str | None = None, ylabel: str | None = None) -> None:
    if title:
        ax.set_title(title, fontsize=12, pad=10)
    if xlabel:
        ax.set_xlabel(xlabel)
    if ylabel:
        ax.set_ylabel(ylabel)
    ax.grid(True, linestyle="--", linewidth=0.5, alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def _add_note(fig) -> None:
    # 放在图外下方，配合 bbox_inches="tight"，避免与横轴标签/图例重叠
    fig.text(0.99, -0.06, SIM_NOTE, ha="right", va="top", fontsize=8, color="#666666")


def _save(fig, path: Path, dpi: int = 300) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def make_network_figure(initial_agents: pd.DataFrame, edges: pd.DataFrame):
    configure_chinese_font()
    graph = nx.Graph()
    for _, row in initial_agents.iterrows():
        graph.add_node(int(row["node_id"]), group=str(row["income_group"]))
    for _, row in edges.iterrows():
        graph.add_edge(int(row["source"]), int(row["target"]))
    pos = nx.spring_layout(graph, seed=42, k=0.32, iterations=80)
    fig, ax = plt.subplots(figsize=(8.6, 6.6), layout="constrained")
    nx.draw_networkx_edges(graph, pos, ax=ax, edge_color="#BDBDBD", width=0.7, alpha=0.65)
    for group in ("low", "medium", "high"):
        nodes = [n for n in graph.nodes if graph.nodes[n]["group"] == group]
        nx.draw_networkx_nodes(
            graph, pos, nodelist=nodes, ax=ax,
            node_color=COLORS[group], node_size=58, edgecolors="white", linewidths=0.5,
            label=f"{GROUP_LABELS[group]}（n={len(nodes)}）",
        )
    ax.set_title("图1 家庭社会关系网络结构（小世界网络，仿真数据）", fontsize=12, pad=10)
    ax.axis("off")
    ax.legend(loc="lower left", frameon=False, fontsize=9, markerscale=1.4)
    ax.text(
        0.01, 0.99,
        f"节点数={graph.number_of_nodes()}，边数={graph.number_of_edges()}，平均度={2 * graph.number_of_edges() / graph.number_of_nodes():.2f}",
        transform=ax.transAxes, ha="left", va="top", fontsize=9, color="#444444",
    )
    _add_note(fig)
    return fig


def make_group_upgrade_figure(round_metrics: pd.DataFrame):
    configure_chinese_font()
    fig, ax = plt.subplots(figsize=(8.6, 5.0), layout="constrained")
    x = round_metrics["round"]
    ax.plot(x, round_metrics["group_low_upgrade_index"], marker="o", markersize=3,
            linewidth=1.8, color=COLORS["low"], label="低收入组")
    ax.plot(x, round_metrics["group_medium_upgrade_index"], marker="s", markersize=3,
            linewidth=1.8, color=COLORS["medium"], label="中等收入组")
    ax.plot(x, round_metrics["group_high_upgrade_index"], marker="^", markersize=3,
            linewidth=1.8, color=COLORS["high"], label="高收入组")
    ax.plot(x, round_metrics["avg_upgrade_index"], linestyle="--", linewidth=1.2,
            color=COLORS["overall"], label="全样本平均")
    ax.set_ylim(0, 1)
    _style_axes(ax, "图2 各收入组平均消费结构升级指数变化（仿真数据）", "仿真轮次", "平均消费结构升级指数")
    ax.legend(loc="best", frameon=False, fontsize=9)
    _add_note(fig)
    return fig


def make_consumption_shares_figure(round_metrics: pd.DataFrame):
    configure_chinese_font()
    fig, ax = plt.subplots(figsize=(8.6, 5.0), layout="constrained")
    x = round_metrics["round"]
    ax.plot(x, round_metrics["survival_share"], linewidth=1.8, color=COLORS["survival"], label="生存型消费占比")
    ax.plot(x, round_metrics["development_share"], linewidth=1.8, color=COLORS["development"], label="发展型消费占比")
    ax.plot(x, round_metrics["enjoyment_share"], linewidth=1.8, color=COLORS["enjoyment"], label="享受型消费占比")
    ax.set_ylim(0, 1)
    _style_axes(ax, "图3 三类消费支出占比变化（基准情景，仿真数据）", "仿真轮次", "占总消费比重")
    ax.legend(loc="best", frameon=False, fontsize=9)
    _add_note(fig)
    return fig


def make_policy_comparison_figure(base_metrics: pd.DataFrame, int_metrics: pd.DataFrame, start_round: int):
    configure_chinese_font()
    fig, ax = plt.subplots(figsize=(8.8, 5.0), layout="constrained")
    ax.plot(base_metrics["round"], base_metrics["avg_upgrade_index"], linewidth=1.9,
            color=COLORS["baseline"], label="基准情景（无补贴）")
    ax.plot(int_metrics["round"], int_metrics["avg_upgrade_index"], linewidth=1.9,
            color=COLORS["intervention"], label="干预情景（低收入补贴）")
    ax.axvline(start_round, color="#666666", linestyle=":", linewidth=1.2)
    ax.text(start_round + 0.3, 0.04, f"补贴开始（第 {start_round} 轮）", fontsize=9, color="#444444")
    b_last = float(base_metrics["avg_upgrade_index"].iloc[-1])
    i_last = float(int_metrics["avg_upgrade_index"].iloc[-1])
    ax.annotate(f"终值 {b_last:.4f}", (base_metrics["round"].iloc[-1], b_last),
                xytext=(-85, -20), textcoords="offset points", fontsize=8, color=COLORS["baseline"])
    ax.annotate(f"终值 {i_last:.4f}", (int_metrics["round"].iloc[-1], i_last),
                xytext=(-85, 10), textcoords="offset points", fontsize=8, color=COLORS["intervention"])
    ax.set_ylim(0, 1)
    _style_axes(ax, "图4 基准情景与低收入补贴干预情景消费结构升级指数对比（仿真数据）",
                "仿真轮次", "家庭平均消费结构升级指数")
    ax.legend(loc="lower right", frameon=False, fontsize=9)
    _add_note(fig)
    return fig


def make_group_policy_effect_figure(base_final: dict, int_final: dict):
    configure_chinese_font()
    groups = ["low", "medium", "high"]
    base_vals = [float(base_final[f"group_{g}_upgrade_index"]) for g in groups]
    int_vals = [float(int_final[f"group_{g}_upgrade_index"]) for g in groups]
    x = list(range(len(groups)))
    width = 0.34
    fig, ax = plt.subplots(figsize=(8.6, 5.0), layout="constrained")
    bars1 = ax.bar([i - width / 2 for i in x], base_vals, width, color=COLORS["baseline"], label="基准情景")
    bars2 = ax.bar([i + width / 2 for i in x], int_vals, width, color=COLORS["intervention"], label="干预情景")
    for bars in (bars1, bars2):
        for bar in bars:
            height = bar.get_height()
            ax.annotate(f"{height:.4f}", (bar.get_x() + bar.get_width() / 2, height),
                        xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels([GROUP_LABELS[g] for g in groups])
    ax.set_ylim(0, 1)
    _style_axes(ax, "图5 不同收入群体政策干预效果比较（终值，仿真数据）", "基准收入分组（干预前固定）",
                "家庭平均消费结构升级指数")
    ax.legend(loc="upper right", frameon=False, fontsize=9)
    _add_note(fig)
    return fig


def make_peer_sensitivity_figure(sensitivity_df: pd.DataFrame):
    configure_chinese_font()
    fig, ax = plt.subplots(figsize=(8.6, 5.0), layout="constrained")
    x = sensitivity_df["peer_influence_strength"]
    ax.plot(x, sensitivity_df["final_avg_upgrade_index"], marker="o", linewidth=2.0,
            color=COLORS["overall"], label="全样本平均")
    ax.plot(x, sensitivity_df["group_low_upgrade_index"], marker="s", linewidth=1.6,
            color=COLORS["low"], label="低收入组")
    ax.plot(x, sensitivity_df["group_medium_upgrade_index"], marker="^", linewidth=1.6,
            color=COLORS["medium"], label="中等收入组")
    ax.plot(x, sensitivity_df["group_high_upgrade_index"], marker="D", linewidth=1.6,
            color=COLORS["high"], label="高收入组")
    for xi, yi in zip(x, sensitivity_df["final_avg_upgrade_index"]):
        ax.annotate(f"{yi:.4f}", (xi, yi), xytext=(0, 8), textcoords="offset points",
                    ha="center", fontsize=8)
    ax.set_ylim(0, 1)
    _style_axes(ax, "图6 同伴影响强度参数敏感性分析（仿真数据）", "同伴影响强度（其他参数与随机种子固定）",
                "终值平均消费结构升级指数")
    ax.legend(loc="lower right", frameon=False, fontsize=9, ncol=2)
    _add_note(fig)
    return fig


def make_multi_seed_figure(multi_df: pd.DataFrame):
    configure_chinese_font()
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.6), layout="constrained")
    ax1, ax2 = axes
    ax1.plot(multi_df["seed"], multi_df["baseline_avg_upgrade_index"], marker="o",
             linewidth=1.5, color=COLORS["baseline"], label="基准情景")
    ax1.plot(multi_df["seed"], multi_df["intervention_avg_upgrade_index"], marker="s",
             linewidth=1.5, color=COLORS["intervention"], label="干预情景")
    ax1.set_ylim(0, 1)
    _style_axes(ax1, "按随机种子配对比较", "随机种子", "终值平均消费结构升级指数")
    ax1.legend(loc="best", frameon=False, fontsize=8)
    diffs = multi_df["diff_avg_upgrade_index"].astype(float) * 100.0
    ax2.hist(diffs, bins=min(8, max(3, len(diffs) // 2)), color="#72B7B2", edgecolor="white")
    ax2.axvline(0.0, color="#666666", linestyle="--", linewidth=1.0)
    ax2.axvline(float(diffs.mean()), color=COLORS["intervention"], linestyle="-", linewidth=1.4,
                label=f"均值={diffs.mean():.3f} 百分点")
    ax2.set_xlabel("政策干预差异：升级指数（百分点）")
    ax2.set_ylabel("随机种子个数")
    ax2.set_title("配对差异分布", fontsize=11)
    ax2.grid(True, linestyle="--", linewidth=0.5, alpha=0.35)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(loc="best", frameon=False, fontsize=8)
    fig.suptitle("图7 不同随机种子下的政策干预差异分布（仿真数据）", fontsize=12)
    _add_note(fig)
    return fig


def generate_all_figures(output_root: str | Path, dpi: int = 300) -> dict:
    """从 outputs 中的真实 CSV 生成全部图表并保存。"""
    root = Path(output_root)
    baseline_metrics = pd.read_csv(root / "baseline" / "round_metrics.csv", encoding="utf-8-sig")
    intervention_metrics = pd.read_csv(root / "intervention" / "round_metrics.csv", encoding="utf-8-sig")
    initial_agents = pd.read_csv(root / "baseline" / "initial_agents.csv", encoding="utf-8-sig")
    edges = pd.read_csv(root / "baseline" / "network_edges.csv", encoding="utf-8-sig")
    sensitivity_df = pd.read_csv(root / "sensitivity" / "sensitivity_results.csv", encoding="utf-8-sig")
    multi_df = pd.read_csv(root / "multi_seed_results.csv", encoding="utf-8-sig")
    figure_dir = root / "figures"
    figure_dir.mkdir(parents=True, exist_ok=True)
    intervention_run = json.loads((root / "intervention" / "run.json").read_text(encoding="utf-8"))
    start_round = int(intervention_run["intervention"]["start_round"])

    specs = [
        ("fig1_network.png", "图1 家庭社会关系网络结构（仿真数据）",
         make_network_figure(initial_agents, edges)),
        ("fig2_group_upgrade.png", "图2 各收入组平均消费结构升级指数变化（仿真数据）",
         make_group_upgrade_figure(baseline_metrics)),
        ("fig3_consumption_shares.png", "图3 三类消费支出占比变化（仿真数据）",
         make_consumption_shares_figure(baseline_metrics)),
        ("fig4_policy_comparison.png", "图4 基准与低收入补贴干预情景对比（仿真数据）",
         make_policy_comparison_figure(baseline_metrics, intervention_metrics, start_round)),
        ("fig5_group_policy_effect.png", "图5 不同收入群体政策干预效果比较（仿真数据）",
         make_group_policy_effect_figure(
             baseline_metrics.iloc[-1].to_dict(), intervention_metrics.iloc[-1].to_dict())),
        ("fig6_peer_sensitivity.png", "图6 同伴影响强度参数敏感性分析（仿真数据）",
         make_peer_sensitivity_figure(sensitivity_df)),
        ("fig7_multi_seed_distribution.png", "图7 不同随机种子下政策干预差异分布（仿真数据）",
         make_multi_seed_figure(multi_df)),
    ]
    manifest = {"dpi": dpi, "figures": []}
    for filename, title, fig in specs:
        path = figure_dir / filename
        _save(fig, path, dpi=dpi)
        manifest["figures"].append({
            "file": filename,
            "path": f"figures/{filename}",
            "title": title,
            "dpi": dpi,
            "size_bytes": path.stat().st_size,
        })
    return manifest
