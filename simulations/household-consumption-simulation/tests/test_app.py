"""Streamlit AppTest 无头交互测试。"""
from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_streamlit_app_loads_runs_single_and_ab():
    at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=120)
    at.run()
    assert not at.exception
    assert at.title[0].value == "居民收入与家庭消费结构升级仿真实验平台"
    assert "没有" not in at.title[0].value
    # 第一次点击：开始仿真（默认 100 agents × 30 轮）
    at.sidebar.button[0].click().run(timeout=120)
    assert not at.exception
    assert "single" in at.session_state
    single = at.session_state["single"]
    assert single["n_agents"] == 100 and single["rounds"] == 30
    assert 0 <= single["final_metrics"]["avg_upgrade_index"] <= 1
    # 第二次点击：A/B 对照实验
    at.sidebar.button[1].click().run(timeout=120)
    assert not at.exception
    assert "ab" in at.session_state
    ab = at.session_state["ab"]
    assert ab["comparison_summary"]["initial_states_identical"] is True
    assert ab["comparison_summary"]["pre_intervention_metrics_identical"] is True
    assert len(ab["comparison_df"]) >= 10
    assert not ab["comparison_df"].empty
