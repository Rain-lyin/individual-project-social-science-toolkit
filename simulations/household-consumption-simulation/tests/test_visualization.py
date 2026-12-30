"""可视化与中文显示测试。"""
from __future__ import annotations

import json
import warnings

import matplotlib
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import pandas as pd
import pytest

from src.visualization import (
    SIM_NOTE,
    configure_chinese_font,
    make_consumption_shares_figure,
    make_network_figure,
)


def test_chinese_font_configuration_has_no_absolute_font_path():
    chosen = configure_chinese_font()
    assert chosen
    assert isinstance(plt.rcParams["font.sans-serif"], list)
    assert plt.rcParams["axes.unicode_minus"] is False
    assert all(":\\" not in str(x) and ":/" not in str(x) for x in plt.rcParams["font.sans-serif"])


def test_network_and_share_figures_return_matplotlib_figures(pipeline):
    root = pipeline["output_root"]
    initial = pd.read_csv(root / "baseline" / "initial_agents.csv", encoding="utf-8-sig")
    edges = pd.read_csv(root / "baseline" / "network_edges.csv", encoding="utf-8-sig")
    metrics = pd.read_csv(root / "baseline" / "round_metrics.csv", encoding="utf-8-sig")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        fig1 = make_network_figure(initial, edges)
        fig3 = make_consumption_shares_figure(metrics)
        assert fig1.axes and fig3.axes
        # 图中应包含中文标题与仿真数据声明
        assert "网络结构" in fig1.axes[0].get_title()
        assert SIM_NOTE[:10] in "".join(t.get_text() for t in fig1.texts)
        plt.close(fig1)
        plt.close(fig3)
    glyph_warnings = [str(w.message) for w in caught if "Glyph" in str(w.message) or "missing from font" in str(w.message)]
    assert glyph_warnings == []


def test_png_dimensions_and_resolution(pipeline):
    root = pipeline["output_root"]
    manifest = json.loads((root / "figures" / "figure_manifest.json").read_text(encoding="utf-8"))
    for item in manifest["figures"]:
        p = root / "figures" / item["file"]
        img = mpimg.imread(p)
        height, width = img.shape[0], img.shape[1]
        # 300dpi 下应达到足够分辨率（宽度至少约 1200 像素）
        assert width >= 1200 and height >= 800
    assert all(int(item["dpi"]) == 300 for item in manifest["figures"])


def test_figure_text_mentions_simulation_data(pipeline):
    root = pipeline["output_root"]
    manifest = json.loads((root / "figures" / "figure_manifest.json").read_text(encoding="utf-8"))
    titles = " ".join(str(x["title"]) for x in manifest["figures"])
    assert "仿真数据" in titles
    assert len(manifest["figures"]) == 7
