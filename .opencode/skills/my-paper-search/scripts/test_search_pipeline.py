"""统一入口的离线功能验收；不调用网络，也不填写人工验收结论。"""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest.mock import patch

import paper_search_common as common
import screen_papers as screening
import search_all
import search_pipeline as pipeline
import search_sources as sources


def row(title="A study of factoryless goods producers", source="arxiv", **kwargs):
    return {"title": title, "source": source, "query": "factoryless", "search_query": "factoryless", "year": "2020", "record_id": source + "-0001", **kwargs}


class PipelineTests(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory(prefix="pipeline-root-")
        self.addCleanup(sandbox.cleanup)
        local_results = patch.object(common, "RESULTS_DIR", Path(sandbox.name))
        local_results.start()
        self.addCleanup(local_results.stop)
        self.temp = tempfile.TemporaryDirectory(prefix=".pipeline-test-", dir=common.RESULTS_DIR)
        self.folder = Path(self.temp.name).resolve()
        assert self.folder.is_relative_to(common.RESULTS_DIR.resolve())
        self.addCleanup(self.temp.cleanup)
        self.output = self.folder / "run"
        self.capture = contextlib.ExitStack()
        self.capture.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.capture.enter_context(contextlib.redirect_stderr(io.StringIO()))
        self.addCleanup(self.capture.close)

    def test_raw_duplicates_are_retained_and_missing_source_is_explicit(self):
        def collect(source, *args):
            if source == "wos":
                return {"status": "skipped_missing_key", "reason": "missing WOS_API_KEY", "rows": []}
            return {"status": "success", "total_reported": 2, "raw_format": "json", "raw": {"api_key": "fixture-secret"}, "rows": [row(source=source, doi="10.1234/a"), row(source=source, doi="10.1234/a")]}
        with patch.object(pipeline, "get_api_key", return_value="fixture-secret"):
            result = pipeline.run_search(self.output, "factoryless", ["arxiv", "wos"], collector=collect)
        self.assertEqual(result["raw_count"], 2)
        self.assertEqual(result["unique_count"], 1)
        self.assertEqual(result["status"], "partial")
        self.assertEqual(len(screening.read_csv(self.output / "arxiv.raw.csv")), 2)
        self.assertFalse((self.output / "wos.raw.csv").exists())
        self.assertNotIn("fixture-secret", (self.output / "raw/arxiv.json").read_text())

    def test_partial_network_failure_preserves_successful_source(self):
        def collect(source, *args):
            if source == "scholar":
                raise ValueError("network failure fixture-secret")
            return {"status": "success", "rows": [row(source=source)]}
        with patch.object(pipeline, "get_api_key", return_value="fixture-secret"):
            result = pipeline.run_search(self.output, "factoryless", ["arxiv", "scholar"], collector=collect)
        self.assertEqual(result["raw_count"], 1)
        self.assertEqual(result["sources"]["scholar"]["status"], "failed")
        self.assertNotIn("fixture-secret", (self.output / "run.json").read_text())

    def test_doi_conflicts_do_not_merge_through_a_missing_doi_bridge(self):
        rows = [row(doi="10.1234/a", record_id="1"), row(source="scholar", record_id="2"), row(doi="10.1234/b", source="openalex", record_id="3")]
        grouped, unique = pipeline.cluster_rows(rows)
        self.assertEqual(len(unique), 2)
        self.assertNotEqual(grouped[0]["paper_id"], grouped[2]["paper_id"])

    def test_arxiv_version_suffix_and_title_variations(self):
        rows = [row(arxiv_id="2401.00001v1", record_id="1"), row("A revised title for the paper", source="scholar", arxiv_id="2401.00001v3", record_id="2")]
        self.assertEqual(len(pipeline.cluster_rows(rows)[1]), 1)

    def test_title_fallback_preserves_distant_years(self):
        rows = [row(year="2012", record_id="1"), row(source="scholar", year="2025", record_id="2")]
        self.assertEqual(len(pipeline.cluster_rows(rows)[1]), 2)

    def test_sanitizes_credentials_in_nested_values_and_urls(self):
        value = {"nested": {"Authorization": "Bearer secret", "url": "https://example.invalid/?token=abc&x=1"}, "value": "fixture-secret"}
        encoded = json.dumps(pipeline.sanitize(value, ["fixture-secret"]))
        for secret in ["Bearer secret", "token=abc", "fixture-secret"]:
            self.assertNotIn(secret, encoded)

    def test_aminer_bucket_remains_separate_from_exact_citations(self):
        payload = {"code": 200, "data": [{"title": "Factoryless producers", "id": "1", "n_citation_bucket": "51-200"}]}
        with patch.object(sources, "get_api_key", return_value="fixture-key"), patch.object(sources.aminer, "fetch_page", return_value=payload):
            result = sources.collect("aminer", "factoryless")
        self.assertEqual(result["rows"][0]["citation_bucket"], "51-200")
        self.assertNotIn("cited_by", result["rows"][0])

    def test_missing_wos_key_makes_no_request(self):
        with patch.object(sources, "get_api_key", return_value=""), patch.object(sources.wos, "fetch_page") as fetch:
            self.assertEqual(sources.collect("wos", "factoryless")["status"], "skipped_missing_key")
        fetch.assert_not_called()

    def test_openalex_abstract_is_reconstructed(self):
        self.assertEqual(sources.reconstruct_abstract({"national": [0], "accounts": [1]}), "national accounts")

    def test_scholar_year_filter_is_sent_to_api(self):
        payload = {"search_metadata": {"status": "Success"}, "organic_results": [{"title": "Factoryless accounting"}]}
        with patch.object(sources, "get_api_key", return_value="fixture-key"), patch.object(sources.scholar, "fetch_json", return_value=payload) as fetch:
            sources.collect("scholar", "factoryless", 20, 2020)
        params = urllib.parse.parse_qs(urllib.parse.urlsplit(fetch.call_args.args[0]).query)
        self.assertEqual(params["as_ylo"], ["2020"])

    def test_arxiv_year_filter_and_total_count(self):
        payload = b'<feed xmlns="http://www.w3.org/2005/Atom" xmlns:op="http://a9.com/-/spec/opensearch/1.1/"><op:totalResults>0</op:totalResults></feed>'
        with patch.object(sources.arxiv, "fetch", return_value=payload) as fetch:
            result = sources.collect("arxiv", "factoryless", 20, 2020)
        params = urllib.parse.parse_qs(urllib.parse.urlsplit(fetch.call_args.args[0]).query)
        self.assertIn("submittedDate:[202001010000 TO", params["search_query"][0])
        self.assertEqual(result["total_reported"], 0)

    def test_short_standard_abbreviations_match_whole_words(self):
        self.assertFalse(screening.contains_term("transnational strategies", "SNA"))
        self.assertTrue(screening.contains_term("2025 sna recording rules", "SNA"))

    def test_unconfirmed_criteria_never_assigns_inclusion(self):
        self.assertEqual(screening.classify(row(abstract="national accounts"), {"confirmed_by_user": False})[0], "待定")

    def test_topic_and_accounting_context_are_both_required(self):
        criteria = {"confirmed_by_user": True, "topic_any": ["factoryless"], "context_any": ["accounting"], "allowed_types": ["preprint"]}
        self.assertEqual(screening.classify(row(abstract="accounting methods"), criteria)[0], "拟纳入")
        self.assertEqual(screening.classify(row(abstract="management strategies"), criteria)[0], "待定")

    def test_human_audit_stays_pending_until_valid_user_entries(self):
        path = self.folder / "audit.csv"
        common.write_csv(path, [{"record_id": "1", "proposed_decision": "拟纳入", "human_decision": ""}], screening.AUDIT_FIELDS)
        result = screening.summarize_audit(path)
        self.assertEqual(result["reviewed"], 0)
        self.assertIsNone(result["agreement_rate"])
        self.assertEqual(result["status"], "pending_human_review")

    def test_does_not_overwrite_a_completed_audit_file(self):
        audit = self.folder / "audit.csv"
        audit.write_text("human work", encoding="utf-8")
        with self.assertRaises(ValueError):
            screening.prepare("unused.csv", "unused.json", self.folder / "screen.csv", audit)
        self.assertEqual(audit.read_text(), "human work")

    def test_screening_does_not_generate_audit_by_default(self):
        source = self.folder / "raw.csv"
        criteria = self.folder / "criteria.json"
        output = self.folder / "screened.csv"
        common.write_csv(source, [row()], pipeline.RAW_FIELDS)
        criteria.write_text('{"confirmed_by_user": false}', encoding="utf-8")
        screening.prepare(source, criteria, output)
        self.assertTrue(output.is_file())
        self.assertEqual(list(self.folder.glob('*audit*')), [])

    def test_credentials_use_environment_before_file_and_tolerate_missing_file(self):
        path = self.folder / "synthetic.env"
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(common.get_api_key("DEMO_KEY", env_file=path), "")
            path.write_text("DEMO_KEY=file-placeholder", encoding="utf-8-sig")
            self.assertEqual(common.get_api_key("DEMO_KEY", env_file=path), "file-placeholder")
            os.environ["DEMO_KEY"] = "env-placeholder"
            self.assertEqual(common.get_api_key("DEMO_KEY", env_file=path), "env-placeholder")

    def test_rejects_existing_batch_directory(self):
        self.output.mkdir()
        with self.assertRaises(FileExistsError):
            pipeline.run_search(self.output, "test", ["arxiv"])

    def test_new_project_without_agents_or_lesson2_can_load_entry(self):
        new_root = self.folder / "other-project"
        scripts = new_root / ".opencode/skills/my-paper-search/scripts"
        scripts.mkdir(parents=True)
        source = Path(__file__).resolve().parent
        for path in source.glob("*.py"):
            if not path.name.startswith("test_"):
                shutil.copy2(path, scripts / path.name)
        result = subprocess.run([sys.executable, str(scripts / "search_all.py"), "--help"], cwd=new_root, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        root_result = subprocess.run([sys.executable, "-c", "import paper_search_common as c; print(c.PROJECT_ROOT); print(c.RESULTS_DIR)"], cwd=scripts, capture_output=True, text=True, encoding="utf-8", timeout=10)
        self.assertIn(str(new_root), root_result.stdout)
        self.assertIn("paper-search-results", root_result.stdout)


if __name__ == "__main__":
    unittest.main()
