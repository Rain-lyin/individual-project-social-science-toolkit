"""研究主题工作流离线测试：配置、跨批次去重、方向化预筛、RIS/BibTeX 导出。

不访问网络，不调用浏览器，不填写人工结论。
"""

import csv
import json
import tempfile
import unittest
from pathlib import Path

from paper_search_common import write_csv
from research_search import load_config, selected_queries
from deduplicate_literature import deduplicate
from screen_literature import screen
from export_literature import export
import my_cnki_search as cnki

SCRIPTS = Path(__file__).resolve().parent
BUNDLED_CONFIG = SCRIPTS.parent / "configs" / "consumption-upgrading-research.json"


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


class ConfigTests(unittest.TestCase):
    def test_bundled_config_loads_and_selects_queries(self):
        config = load_config(BUNDLED_CONFIG)
        self.assertIn("A", config["directions"])
        self.assertIn("B", config["directions"])
        self.assertIn("cnki", config["sources"])
        all_queries = selected_queries(config)
        self.assertGreaterEqual(len(all_queries), 8)
        ids = {q["id"] for q in all_queries}
        self.assertTrue({"A-en-1", "A-zh-1", "B-en-1", "B-zh-1"} <= ids)
        self.assertEqual(len(selected_queries(config, ["A"], ["en"])), 2)
        self.assertEqual(config["criteria"]["min_year"], 2015)
        self.assertEqual({p["id"] for p in config["reference_pools"]}, {"review_pool", "rag_library"})

    def test_cnki_channel_fallback_is_cross_platform(self):
        self.assertEqual(cnki.resolve_channel("chromium")[0], None)
        channel, note = cnki.resolve_channel("definitely-not-a-browser")
        self.assertIsNone(channel)
        self.assertIn("chromium", note)


class DedupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix=".dedup-test-")
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        review = [{"id": "R01", "title": "Income inequality and household consumption structure in China", "authors": "Zhang, San", "year": "2020", "doi": "10.1000/pool.1"}]
        rag = {"papers": {"R04": {"paper_id": "R04", "title": "Household income and consumption structure upgrading: evidence from urban China", "authors": "Li, Si", "year": "2022", "doi": "10.1000/rag.4"}}}
        (self.root / "review.json").write_text(json.dumps(review, ensure_ascii=False), encoding="utf-8")
        (self.root / "rag.json").write_text(json.dumps(rag, ensure_ascii=False), encoding="utf-8")
        self.config = {"reference_pools": [
            {"id": "review_pool", "label": "已有23篇文献池", "path": str(self.root / "review.json"), "format": "list", "id_field": "id"},
            {"id": "rag_library", "label": "RAG专题库8篇", "path": str(self.root / "rag.json"), "format": "dict_papers", "id_field": "paper_id"},
        ]}
        rows = [
            {"record_id": "a1", "source": "openalex", "title": "Digital economy and consumption structure upgrading", "authors": "Chen, Wei", "year": "2022", "doi": "10.1000/dup.1", "abstract": "panel data", "url": "u1", "venue": "V1"},
            {"record_id": "b1", "source": "crossref", "title": "Digital Economy and Consumption Structure Upgrading!", "authors": "Chen, Wei", "year": "2022", "doi": "https://doi.org/10.1000/DUP.1", "abstract": "", "url": "u2", "venue": ""},
            {"record_id": "c1", "source": "arxiv", "title": "Household income shocks and consumption", "authors": "Li, Wei", "year": "2021", "doi": "", "arxiv_id": "2201.00001v2", "url": "", "venue": ""},
            {"record_id": "d1", "source": "scholar", "title": "Household income shocks and consumption", "authors": "Li, Wei", "year": "2021", "doi": "10.1016/j.jde.2021.01.001", "arxiv_id": "2201.00001v1", "url": "", "venue": "JDE"},
            {"record_id": "e1", "source": "openalex", "title": "Carbon emissions and consumption structure upgrading", "authors": "Wang, Bo", "year": "2020", "doi": "10.1000/carbon.1", "url": "", "venue": ""},
            {"record_id": "e2", "source": "wos", "title": "Carbon emissions and consumption structure upgrading", "authors": "Wang, Bo", "year": "2024", "doi": "10.1000/carbon.2", "url": "", "venue": ""},
            {"record_id": "f1", "source": "cnki", "title": "居民收入与消费结构升级研究", "authors": "张三", "year": "2023", "doi": "", "url": "", "venue": ""},
            {"record_id": "g1", "source": "openalex", "title": "Income inequality and household consumption structure in China", "authors": "Zhang, San", "year": "2020", "doi": "10.1000/pool.1", "url": "", "venue": ""},
            {"record_id": "h1", "source": "openalex", "title": "Household income and consumption structure upgrading: evidence from urban Chinese cities", "authors": "Li, Si", "year": "2022", "doi": "10.1000/other.9", "url": "", "venue": ""},
            {"record_id": "i1", "source": "openalex", "title": "Household income and consumption structure upgrading: evidence from urban China", "authors": "Li, Si", "year": "2022", "doi": "", "url": "", "venue": ""},
            {"record_id": "j1", "source": "openalex", "title": "Completely new topic on household savings", "authors": "Zhao, Liu", "year": "2023", "doi": "10.1000/new.1", "url": "", "venue": ""},
        ]
        input_csv = self.root / "all_raw.csv"
        fields = sorted({k for row in rows for k in row})
        write_csv(input_csv, rows, fields)
        self.input_csv = input_csv

    def test_cluster_history_and_flagging(self):
        out = self.root / "dedup"
        report = deduplicate(self.input_csv, self.config, out)
        self.assertEqual(report["raw_records"], 11)
        papers = read_csv(out / "papers_unique.csv")
        self.assertEqual(len(papers), 9)
        by_source_ids = {p["record_ids"]: p for p in papers}
        # DOI 多源合并
        merged = next(p for p in papers if "a1" in p["record_ids"])
        self.assertEqual(merged["cluster_size"], "2")
        self.assertEqual(merged["duplicate_type"], "same_work_multi_source")
        self.assertEqual(merged["match_basis"], "doi")
        # arXiv 版本合并，保留不同来源
        arxiv_paper = next(p for p in papers if "c1" in p["record_ids"])
        self.assertEqual(arxiv_paper["cluster_size"], "2")
        self.assertIn("arxiv_id", arxiv_paper["match_basis"])
        # 同题名不同 DOI、年份相差大：不合并，进入版本/冲突关系
        carbon = [p for p in papers if "carbon emissions" in p["title"].lower()]
        self.assertEqual(len(carbon), 2)
        # 1) 同题名不同 DOI 且年份相差大；2) 近题名同作者同年份（h1 vs i1）疑似重复
        self.assertEqual(report["suspected_relation_pairs"], 2)
        # 历史池与 RAG 库匹配
        status = {p["record_ids"]: p for p in papers}
        pool_hit = next(p for p in papers if "g1" in p["record_ids"])
        self.assertEqual(pool_hit["history_status"], "已有")
        self.assertEqual(pool_hit["in_review_pool"], "yes")
        self.assertEqual(pool_hit["history_match_basis"], "doi")
        rag_hit = next(p for p in papers if "i1" in p["record_ids"])
        self.assertEqual(rag_hit["history_status"], "已有")
        self.assertEqual(rag_hit["in_rag_library"], "yes")
        self.assertIn("rag_library", rag_hit["matched_pool_ids"])
        # 与 RAG 题名近似但 DOI 不同 → 疑似重复待人工确认，不自动合并
        near = next(p for p in papers if "h1" in p["record_ids"])
        self.assertEqual(near["history_status"], "疑似重复待人工确认")
        self.assertEqual(near["in_rag_library"], "no")
        # 全新
        new = next(p for p in papers if "j1" in p["record_ids"])
        self.assertEqual(new["history_status"], "全新")
        # 原始记录全部保留
        clustered = read_csv(out / "all_records_clustered.csv")
        self.assertEqual(len(clustered), 11)
        self.assertEqual(len(read_csv(out / "history_matches.csv")), 3)
        self.assertTrue((out / "dedup_report.md").is_file())


class ScreeningTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix=".screen-test-")
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.config = {
            "id": "test-topic", "confirmed_by_user": True,
            "criteria": {
                "min_year": 2015, "max_year": None, "allow_older_theory": True,
                "excluded_types": ["editorial", "news"],
                "topic_any": ["consumption structure", "consumption upgrading"],
                "topic_any_zh": ["消费结构", "消费结构升级"],
                "topic_context_any": ["household", "consumption", "居民", "消费"],
                "empirical_markers": ["panel", "fixed effects", "empirical", "面板", "实证"],
                "theory_markers": ["engel", "demand system", "expenditure elasticity", "恩格尔"],
                "a_income_terms": ["household income", "disposable income", "居民收入", "可支配收入"],
                "a_consumption_terms": ["consumption structure", "consumption upgrading", "消费结构升级"],
                "b1_education_terms": ["education culture and entertainment", "education, culture and entertainment", "教育文化娱乐"],
                "b1_share_terms": ["share", "proportion", "ratio", "占比", "比重"],
                "b1_upgrade_terms": ["consumption structure upgrading", "consumption upgrading", "消费结构升级", "indicator", "指标"],
                "b2_terms": ["education expenditure", "文化消费", "教育支出"],
                "b3_theory_terms": ["engel", "demand system", "expenditure elasticity", "恩格尔"],
                "b4_composite_terms": ["comprehensive index", "entropy", "综合指标", "熵值法"],
                "offtopic_exclude_markers": ["firm consumption", "企业消费"],
            },
        }
        rows = [
            {"paper_id": "P1", "record_id": "r1", "source": "openalex", "title": "Household income and consumption structure upgrading: evidence from Chinese provincial panel data", "abstract": "Using provincial panel data and two-way fixed effects, we find household income as the core explanatory variable significantly promotes consumption structure upgrading.", "year": "2022", "work_type": "journal-article", "snippet": ""},
            {"paper_id": "P2", "record_id": "r2", "source": "openalex", "title": "Education culture and entertainment and consumption structure upgrading", "abstract": "We use the share of education, culture and entertainment expenditure in total consumption expenditure as the indicator of consumption structure upgrading.", "year": "2023", "work_type": "journal-article", "snippet": ""},
            {"paper_id": "P3", "record_id": "r3", "source": "openalex", "title": "Education expenditure share and consumption structure upgrading", "abstract": "We examine how household education expenditure share relates to consumption structure upgrading using survey data.", "year": "2021", "work_type": "journal-article", "snippet": ""},
            {"paper_id": "P4", "record_id": "r4", "source": "openalex", "title": "Engel's law, demand system and consumption structure: a theoretical analysis", "abstract": "Based on Engel curve and expenditure elasticity, this theoretical study explains consumption structure evolution.", "year": "1992", "work_type": "journal-article", "snippet": ""},
            {"paper_id": "P5", "record_id": "r5", "source": "openalex", "title": "Household income and consumption structure upgrading in China", "abstract": "Using panel data we study household income and consumption structure upgrading.", "year": "2010", "work_type": "journal-article", "snippet": ""},
            {"paper_id": "P6", "record_id": "r6", "source": "openalex", "title": "Firm investment and productivity", "abstract": "We study corporate investment and productivity growth with firm-level data.", "year": "2022", "work_type": "journal-article", "snippet": ""},
            {"paper_id": "P7", "record_id": "r7", "source": "wos", "title": "Some unrelated title", "abstract": "", "year": "2022", "work_type": "journal-article", "snippet": ""},
            {"paper_id": "P8", "record_id": "r8", "source": "cnki", "title": "居民收入对消费结构升级的影响研究", "abstract": "基于省级面板数据，以居民可支配收入为核心解释变量，实证检验其对消费结构升级的影响。", "year": "2023", "work_type": "", "snippet": ""},
            {"paper_id": "P9", "record_id": "r9", "source": "openalex", "title": "A comprehensive index of consumption structure upgrading", "abstract": "We construct a comprehensive index including education, culture and entertainment expenditure to measure consumption structure upgrading.", "year": "2022", "work_type": "journal-article", "snippet": ""},
            {"paper_id": "P10", "record_id": "r10", "source": "openalex", "title": "Household income and consumption structure", "abstract": "Editorial note.", "year": "2022", "work_type": "editorial", "snippet": ""},
        ]
        self.input_csv = self.root / "papers.csv"
        write_csv(self.input_csv, rows, sorted({k for row in rows for k in row}))

    def test_rule_screening_directions_and_b_layers(self):
        out = self.root / "screen"
        summary = screen(self.input_csv, self.config, out)
        rows = {row["paper_id"]: row for row in read_csv(out / "screening_rules.csv")}
        self.assertEqual(rows["P1"]["direction"], "A")
        self.assertEqual(rows["P1"]["proposed_decision"], "拟纳入")
        self.assertEqual(rows["P1"]["income_role"], "核心解释变量(摘要明示)")
        self.assertIn("固定效应", rows["P1"]["method_signal"])
        # B1 候选：句级共现，带引文；但规则阶段不直接称最终 B1
        self.assertEqual(rows["P2"]["b_category"], "B1候选")
        self.assertIn("education, culture and entertainment", rows["P2"]["b_evidence_quote"])
        self.assertEqual(rows["P2"]["evidence_level"], "B(含摘要)")
        self.assertNotIn("B1_sentence_candidate", rows["P3"]["b_flags"])
        self.assertNotEqual(rows["P3"]["b_category"], "B1候选")
        self.assertEqual(rows["P3"]["b_category"], "B2候选")
        # 经典理论不受 2015 下限限制
        self.assertEqual(rows["P4"]["b_category"], "B3理论支持")
        self.assertEqual(rows["P4"]["proposed_decision"], "拟纳入")
        # 实证早于 2015 排除
        self.assertEqual(rows["P5"]["proposed_decision"], "拟排除")
        # 无关摘要排除；仅题录且未匹配主题 → 待定
        self.assertEqual(rows["P6"]["proposed_decision"], "拟排除")
        self.assertEqual(rows["P7"]["proposed_decision"], "待定")
        # 中文方向A
        self.assertEqual(rows["P8"]["direction"], "A")
        self.assertEqual(rows["P8"]["proposed_decision"], "拟纳入")
        # 综合指标含该支出 → B4 候选，不冒充 B1
        self.assertEqual(rows["P9"]["b_category"], "B4候选")
        self.assertNotEqual(rows["P9"]["b_category"], "B1候选")
        # 出版类型排除
        self.assertEqual(rows["P10"]["proposed_decision"], "拟排除")
        # 人工与AI列必须为空
        for row in rows.values():
            self.assertEqual(row["human_decision"], "")
            self.assertEqual(row["ai_assisted"], "")
            self.assertEqual(row["human_reason"], "")
        self.assertEqual(summary["ai_assisted_count"], 0)
        self.assertEqual(summary["human_reviewed_count"], 0)
        self.assertTrue((out / "screening_summary.md").is_file())

    def test_unconfirmed_criteria_marks_everything_pending(self):
        unconfirmed = {**self.config, "confirmed_by_user": False}
        out = self.root / "unconfirmed"
        screen(self.input_csv, unconfirmed, out)
        rows = read_csv(out / "screening_rules.csv")
        self.assertTrue(all(row["proposed_decision"] == "待定" for row in rows))


class ExportTests(unittest.TestCase):
    def test_export_csv_markdown_ris_bibtex(self):
        tmp = tempfile.TemporaryDirectory(prefix=".export-test-")
        self.addCleanup(tmp.cleanup)
        rows = [
            {"paper_id": "P0001", "title": "Income & consumption structure upgrading: evidence from China", "authors": "Li, Wei; Zhang, San", "year": "2022", "venue": "China Economic Review", "doi": "10.1016/j.chieco.2022.01.001", "url": "https://doi.org/10.1016/j.chieco.2022.01.001", "abstract": "A panel study of 100% samples.", "source": "openalex", "sources": "openalex;crossref", "direction": "A", "b_category": "非B/未识别", "history_status": "全新", "proposed_decision": "拟纳入", "decision_reason": "规则匹配", "work_type": "journal-article", "paper_id_note": ""},
            {"paper_id": "P0002", "title": "居民收入与消费结构升级", "authors": "张三; 李四", "year": "2023", "venue": "消费经济", "doi": "", "url": "", "abstract": "", "source": "cnki", "sources": "cnki", "direction": "A", "b_category": "非B/未识别", "history_status": "全新", "proposed_decision": "待定", "decision_reason": "需人工复核", "work_type": "", "paper_id_note": ""},
        ]
        out = Path(tmp.name) / "out"
        result = export(rows, out, "testlit")
        self.assertEqual(result["exported"], 2)
        ris = (out / "testlit.ris").read_text(encoding="utf-8")
        self.assertEqual(ris.count("TY  - "), 2)
        self.assertIn("DO  - 10.1016/j.chieco.2022.01.001", ris)
        self.assertIn("AU  - 张三", ris)
        bib = (out / "testlit.bib").read_text(encoding="utf-8")
        self.assertEqual(bib.count("@article{"), 2)
        self.assertIn(r"Income \& consumption", bib)
        self.assertNotIn("Ink, Pan", bib)
        md = (out / "testlit.md").read_text(encoding="utf-8")
        self.assertIn("居民收入与消费结构升级", md)
        self.assertIn("共 2 条", md)
        csv_rows = read_csv(out / "testlit.csv")
        self.assertEqual(len(csv_rows), 2)
        # 按建议过滤只导出拟纳入
        out2 = Path(tmp.name) / "out2"
        export(rows, out2, "inc", decisions="拟纳入")
        self.assertEqual(len(read_csv(out2 / "inc.csv")), 1)


if __name__ == "__main__":
    unittest.main()
