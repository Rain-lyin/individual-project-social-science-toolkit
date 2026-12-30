"""社会网络生成与网络统计。"""
from __future__ import annotations

import networkx as nx


def build_network(n_agents: int, network_cfg: dict, seed: int) -> nx.Graph:
    """按配置生成确定性的家庭社会网络，并保证连通。"""
    topo = network_cfg["topology"]
    if topo == "small_world":
        k = int(network_cfg["k"])
        p = float(network_cfg["rewire_probability"])
        graph = nx.watts_strogatz_graph(n_agents, k, p, seed=seed)
    elif topo == "random":
        p = float(network_cfg.get("p", network_cfg.get("rewire_probability", 0.1)))
        graph = nx.gnp_random_graph(n_agents, p, seed=seed, directed=False)
    elif topo == "scale_free":
        m = int(network_cfg["m"])
        graph = nx.barabasi_albert_graph(n_agents, m, seed=seed)
    else:  # pragma: no cover - validate_config 已拦截
        raise ValueError(f"不支持的网络拓扑：{topo}")

    graph = nx.Graph(graph)
    graph.remove_edges_from(nx.selfloop_edges(graph))
    _ensure_connected(graph)
    # 统一节点标签为 0..n-1，便于与 Agent 的 node_id 对应
    mapping = {old: i for i, old in enumerate(sorted(graph.nodes()))}
    graph = nx.relabel_nodes(graph, mapping)
    return graph


def _ensure_connected(graph: nx.Graph) -> None:
    """若随机生成导致不连通，用确定性方式连接各连通分量。"""
    components = [sorted(c) for c in nx.connected_components(graph)]
    if len(components) <= 1:
        return
    components.sort(key=lambda c: c[0])
    anchor = components[0][0]
    for comp in components[1:]:
        graph.add_edge(anchor, comp[0])


def network_info(graph: nx.Graph, network_cfg: dict) -> dict:
    n = graph.number_of_nodes()
    e = graph.number_of_edges()
    degrees = [d for _, d in graph.degree()]
    return {
        "topology": network_cfg["topology"],
        "params": {k: v for k, v in network_cfg.items() if k != "topology"},
        "nodes": n,
        "edges": e,
        "connected": bool(nx.is_connected(graph)) if n > 0 else True,
        "average_degree": round(sum(degrees) / n, 6) if n else 0.0,
        "density": round(nx.density(graph), 6) if n > 1 else 0.0,
    }


def network_edges(graph: nx.Graph) -> list[dict]:
    """返回排序后的无向边列表，便于保存和跨运行核对。"""
    edges = []
    for u, v in sorted((min(a, b), max(a, b)) for a, b in graph.edges()):
        edges.append({"source": int(u), "target": int(v)})
    return edges
