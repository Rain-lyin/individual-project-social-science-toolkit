# -*- coding: utf-8 -*-
"""1.8.1 回归测试：方向A细分 A1–A5、B1–B4 严格口径、语义混淆、稳定身份编号。

全部使用独立构造的边界案例（非真实五篇案例标题），不访问网络。
"""
import csv
import json
import tempfile
import unittest
from pathlib import Path

from deduplicate_literature import IDENTITY_REGISTRY_FIELDS, deduplicate
from paper_search_common import write_csv
from screen_literature import RULE_VERSION, screen

SCRIPTS = Path(__file__).resolve().parent
BUNDLED_CONFIG = SCRIPTS.parent / "configs" / "consumption-upgrading-research.json"


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


SYNTHETIC_ROWS = [
    {"paper_id": "T01", "record_id": "t01", "source": "test", "work_type": "journal-article", "year": "2023",
     "title": "居民收入水平对消费结构升级的影响研究", "abstract": "基于省级面板数据，以居民可支配收入为核心解释变量，实证检验其对消费结构升级的影响。"},
    {"paper_id": "T02", "record_id": "t02", "source": "test", "work_type": "journal-article", "year": "2023",
     "title": "家庭收入构成与消费升级：基于CFPS的实证研究", "abstract": "考察工资性收入、经营性收入、财产性收入和转移性收入占家庭总收入比重对家庭消费结构升级的影响。"},
    {"paper_id": "T03", "record_id": "t03", "source": "test", "work_type": "journal-article", "year": "2023",
     "title": "数字乡村建设与农户消费结构升级", "abstract": "机制检验表明，数字乡村通过提高农户收入促进消费结构升级，收入增长是重要中介路径。"},
    {"paper_id": "T04", "record_id": "t04", "source": "test", "work_type": "journal-article", "year": "2023",
     "title": "金融服务可及性与居民消费结构升级", "abstract": "基于省级面板数据，将居民收入水平作为控制变量，并按不同收入组进行异质性分析。"},
    {"paper_id": "T05", "record_id": "t05", "source": "test", "work_type": "journal-article", "year": "2023",
     "title": "收入差距、城乡居民消费结构研究", "abstract": "分析收入差距与城乡居民消费结构之间的关系。"},
    {"paper_id": "T06", "record_id": "t06", "source": "test", "work_type": "journal-article", "year": "2023",
     "title": "教育文化娱乐支出占比与消费结构升级研究", "abstract": "以教育文化娱乐支出占居民消费总支出的比重作为消费结构升级的衡量指标。"},
    {"paper_id": "T07", "record_id": "t07", "source": "test", "work_type": "journal-article", "year": "2023",
     "title": "居民服务消费结构与消费升级研究", "abstract": "采用（教育文化娱乐支出+医疗保健支出）占居民消费总支出的比重衡量消费升级。"},
    {"paper_id": "T08", "record_id": "t08", "source": "test", "work_type": "journal-article", "year": "2023",
     "title": "城镇居民消费结构升级的特征分析", "abstract": "八大类消费支出中，食品、衣着占比下降，教育文化娱乐、医疗保健、居住支出占比上升，消费结构升级明显。"},
    {"paper_id": "T09", "record_id": "t09", "source": "test", "work_type": "journal-article", "year": "2023",
     "title": "居民消费升级与收入分配研究", "abstract": "教育文化娱乐支出占可支配收入的比重提高，反映消费升级。"},
    {"paper_id": "T10", "record_id": "t10", "source": "test", "work_type": "journal-article", "year": "2018",
     "title": "消费结构升级的理论与实证研究", "abstract": "基于恩格尔定律与需求层次理论，构建支出弹性模型分析消费结构升级。"},
    {"paper_id": "T11", "record_id": "t11", "source": "test", "work_type": "journal-article", "year": "2023",
     "title": "收入结构、消费升级指数与居民消费", "abstract": "构建消费升级指数，考察收入结构对消费升级指数的影响，消费升级表现为发展型与享受型消费。"},
    {"paper_id": "T12", "record_id": "t12", "source": "test", "work_type": "journal-article", "year": "2023",
     "title": "高校文化设施投资对学生学习结果的影响", "abstract": "高等教育机构文化消费设施投资影响学生层面结果。"},
    {"paper_id": "T13", "record_id": "t13", "source": "test", "work_type": "journal-article", "year": "2023",
     "title": "财政教育支出对居民消费升级的影响研究", "abstract": "地方政府教育财政支出增加促进居民消费结构升级。"},
    {"paper_id": "T14", "record_id": "t14", "source": "test", "work_type": "journal-article", "year": "2023",
     "title": "消费结构升级测度与综合评价", "abstract": "构建包含教育文化娱乐支出权重的熵值法综合指数测度消费结构升级。"},
    {"paper_id": "T15", "record_id": "t15", "source": "test", "work_type": "journal-article", "year": "2021",
     "title": "企业营业收入与居民消费结构研究", "abstract": "使用企业营业收入数据，考察企业消费行为与居民消费结构的关系。"},
]


class Screening181Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix=".screen181-test-")
        cls.root = Path(cls.tmp.name)
        cls.config = json.loads(BUNDLED_CONFIG.read_text(encoding="utf-8-sig"))
        cls.input_csv = cls.root / "papers.csv"
        write_csv(cls.input_csv, SYNTHETIC_ROWS, sorted({k for row in SYNTHETIC_ROWS for k in row}))
        cls.out = cls.root / "screen"
        cls.summary = screen(cls.input_csv, cls.config, cls.out)
        cls.rows = {row["paper_id"]: row for row in read_csv(cls.out / "screening_rules.csv")}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_rule_version_and_columns(self):
        self.assertEqual(RULE_VERSION, "1.8.1")
        self.assertEqual(self.summary["rule_version"], "1.8.1")
        sample = self.rows["T01"]
        for col in ["a_subtype", "a_subtype_basis", "b_hit_keywords", "b_evidence_quote", "b_category_reason"]:
            self.assertIn(col, sample)
        self.assertEqual(sample["ai_assisted"], "")
        self.assertEqual(sample["human_decision"], "")
        self.assertEqual(self.summary["ai_assisted_count"], 0)

    def test_a_subtypes_a1_to_a5(self):
        self.assertEqual(self.rows["T01"]["direction"], "A")
        self.assertEqual(self.rows["T01"]["a_subtype"], "A1")
        self.assertEqual(self.rows["T01"]["proposed_decision"], "拟纳入")
        self.assertEqual(self.rows["T02"]["direction"], "A")
        self.assertEqual(self.rows["T02"]["a_subtype"], "A2")
        self.assertEqual(self.rows["T03"]["direction"], "A")
        self.assertEqual(self.rows["T03"]["a_subtype"], "A3")
        self.assertEqual(self.rows["T04"]["a_subtype"], "A4")
        self.assertEqual(self.rows["T04"]["proposed_decision"], "待定")
        self.assertEqual(self.rows["T05"]["a_subtype"], "A5")
        self.assertEqual(self.rows["T05"]["proposed_decision"], "待定")

    def test_b1_strict_positive_candidate_keeps_quote(self):
        row = self.rows["T06"]
        self.assertEqual(row["b_category"], "B1候选")
        self.assertEqual(row["direction"], "B")
        self.assertEqual(row["proposed_decision"], "拟纳入")
        self.assertIn("B1_sentence_candidate", row["b_flags"])
        self.assertIn("教育文化娱乐", row["b_evidence_quote"])
        self.assertIn("total", self.config["criteria"]["b1_total_consumption_terms"][0])

    def test_b1_combined_numerator_downgraded_to_b2(self):
        row = self.rows["T07"]
        self.assertEqual(row["b_category"], "B2候选")
        self.assertIn("B2_combined_numerator", row["b_flags"])
        self.assertNotEqual(row["b_category"], "B1候选")

    def test_b1_multi_category_descriptive_downgraded_to_b2(self):
        row = self.rows["T08"]
        self.assertEqual(row["b_category"], "B2候选")
        self.assertIn("B2_multi_category", row["b_flags"])
        self.assertNotEqual(row["b_category"], "B1候选")

    def test_b1_income_denominator_not_b1(self):
        row = self.rows["T09"]
        self.assertNotEqual(row["b_category"], "B1候选")
        self.assertEqual(row["b_category"], "B2候选")
        self.assertIn("B2_income_denominator", row["b_flags"])

    def test_b3_requires_substantive_theory_not_generic_upgrading_index(self):
        self.assertEqual(self.rows["T10"]["b_category"], "B3理论支持")
        self.assertIn("B3_theory_terms", self.rows["T10"]["b_flags"])
        self.assertNotEqual(self.rows["T11"]["b_category"], "B3理论支持")
        self.assertEqual(self.rows["T11"]["direction"], "A")
        self.assertEqual(self.rows["T11"]["a_subtype"], "A2")

    def test_semantic_confusion_higher_education_excluded(self):
        row = self.rows["T12"]
        self.assertEqual(row["direction"], "")
        self.assertEqual(row["b_category"], "非B/未识别")
        self.assertEqual(row["proposed_decision"], "拟排除")
        self.assertIn("semantic_nonhousehold_education", row["b_flags"])

    def test_government_education_fiscal_not_b2_b3(self):
        row = self.rows["T13"]
        self.assertEqual(row["b_category"], "非B/未识别")
        self.assertIn("semantic_government_education_fiscal", row["b_flags"])
        self.assertEqual(row["direction"], "")
        self.assertNotEqual(row["proposed_decision"], "拟纳入")

    def test_b4_composite_index_with_education_component(self):
        row = self.rows["T14"]
        self.assertEqual(row["b_category"], "B4候选")
        self.assertIn("B4_composite_with_education", row["b_flags"])
        self.assertNotEqual(row["b_category"], "B1候选")

    def test_firm_revenue_not_treated_as_household_income_a(self):
        row = self.rows["T15"]
        self.assertNotIn("A", row["direction"])
        self.assertEqual(row["a_subtype"], "")


class StableIdentityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix=".identity-test-")
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def _write_registry(self, entries):
        path = self.root / "registry.csv"
        with path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=IDENTITY_REGISTRY_FIELDS)
            writer.writeheader()
            for entry in entries:
                row = {field: "" for field in IDENTITY_REGISTRY_FIELDS}
                row.update(entry)
                writer.writerow(row)
        return path

    def _run(self, rows, registry_path):
        input_csv = self.root / "all_raw.csv"
        write_csv(input_csv, rows, sorted({k for row in rows for k in row}))
        out = self.root / ("out_" + str(len(list(self.root.glob("out_*")))))
        report = deduplicate(input_csv, {}, out, identity_registry=registry_path)
        return out, report

    def test_reuses_old_ids_and_allocates_next_id(self):
        registry = self._write_registry([
            {"paper_id": "P0001", "doi": "10.1000/a", "title": "Stable identity A", "authors": "Wang, Wei", "year": "2020", "normalized_title": "stableidentitya"},
            {"paper_id": "P0002", "title": "稳定身份测试：居民收入与消费结构", "authors": "张三", "year": "2020", "normalized_title": "稳定身份测试居民收入与消费结构"},
        ])
        rows = [
            {"record_id": "a", "source": "openalex", "title": "Stable Identity A (new format)", "authors": "Wang, Wei", "year": "2020", "doi": "https://doi.org/10.1000/A"},
            {"record_id": "b", "source": "cnki", "title": "稳定身份测试: 居民收入与消费结构", "authors": "张三", "year": "2021", "doi": ""},
            {"record_id": "c", "source": "openalex", "title": "Brand New Paper", "authors": "Li, Si", "year": "2022", "doi": "10.1000/new"},
        ]
        out, report = self._run(rows, registry)
        papers = {r["title"]: r for r in read_csv(out / "papers_unique.csv")}
        ids = {r["paper_id"] for r in papers.values()}
        self.assertEqual(ids, {"P0001", "P0002", "P0003"})
        self.assertEqual(report["reused_old_ids"], 2)
        self.assertEqual(report["new_ids"], 1)
        self.assertEqual(report["pending_manual_id_check"], 0)
        reg = read_csv(out / "paper_identity_registry.csv")
        self.assertEqual(len(reg), 3)

    def test_conflicting_identity_candidates_are_flagged_not_forced(self):
        registry = self._write_registry([
            {"paper_id": "P0001", "doi": "10.1000/x", "title": "同一标题测试研究", "authors": "李四", "year": "2020", "normalized_title": "同一标题测试研究"},
            {"paper_id": "P0002", "doi": "10.1000/y", "title": "同一标题测试研究", "authors": "李四", "year": "2021", "normalized_title": "同一标题测试研究"},
        ])
        rows = [{"record_id": "r1", "source": "cnki", "title": "同一标题测试研究", "authors": "李四", "year": "2020", "doi": ""}]
        out, report = self._run(rows, registry)
        papers = read_csv(out / "papers_unique.csv")
        self.assertEqual(len(papers), 1)
        self.assertEqual(papers[0]["paper_id"], "P0003")
        self.assertEqual(papers[0]["identity_status"], "待人工核实")
        self.assertIn("conflict", papers[0]["identity_basis"])
        conflicts = read_csv(out / "identity_conflicts.csv")
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(report["pending_manual_id_check"], 1)
        self.assertNotIn(papers[0]["paper_id"], {"P0001", "P0002"})


if __name__ == "__main__":
    unittest.main()
