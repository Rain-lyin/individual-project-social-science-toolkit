"""知网检索脚本的本地模拟测试：不访问知网站点。

运行：.venv\\Scripts\\python.exe -m unittest .opencode/skills/my-paper-search/scripts/test_my_cnki_search.py -v
（先 cd 到项目根目录；或用 discover -s 指定 scripts 目录。）
"""

import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from cnki_pdf_check import build_sample_pdf, verify_pdf  # noqa: E402
from my_cnki_search import MOCK_DIR, detect_block, extract_detail, extract_rows, main  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

CHANNEL = "msedge" if Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe").is_file() else None


class BrowserTestCase(unittest.TestCase):
    def setUp(self):
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(channel=CHANNEL, headless=True)
        self.page = self.browser.new_page()

    def tearDown(self):
        self.browser.close()
        self.playwright.stop()


class TestParsing(BrowserTestCase):
    def test_extract_rows_and_paging(self):
        self.page.goto((MOCK_DIR / "results_p1.html").as_uri())
        rows = extract_rows(self.page)
        self.assertEqual(len(rows), 3)
        record = rows[0][0]
        self.assertEqual(record["title"], "数字金融与企业创新：机制与证据")
        self.assertEqual(record["authors"], "张三; 李四")
        self.assertEqual(record["year"], "2024")
        self.assertEqual(record["venue"], "金融研究")
        self.assertEqual(record["source_id"], "TEST2026001")
        self.assertIn("detail_1.html", record["url"])

        self.page.locator("a#nxt").click()
        second = extract_rows(self.page)
        self.assertEqual(len(second), 2)
        self.assertEqual(second[0][0]["year"], "2021")

    def test_detail_extraction(self):
        self.page.goto((MOCK_DIR / "detail_1.html").as_uri())
        record = {"title": "数字金融与企业创新：机制与证据", "year": "", "venue": "", "doi": "", "abstract": ""}
        extract_detail(self.page, record)
        self.assertIn("融资约束", record["abstract"])
        self.assertEqual(record["doi"], "10.1234/cnki.2024.001")
        self.assertEqual(record["year"], "2024")
        self.assertEqual(record["venue"], "金融研究")

    def test_block_detection(self):
        self.page.goto((MOCK_DIR / "blocked.html").as_uri())
        self.assertEqual(detect_block(self.page), "验证码")
        self.page.goto((MOCK_DIR / "home.html").as_uri())
        self.assertEqual(detect_block(self.page), "")


class TestPdfCheck(unittest.TestCase):
    def test_verify_pdf_with_xml_tail(self):
        with tempfile.TemporaryDirectory() as directory:
            path = build_sample_pdf(Path(directory) / "sample.pdf", "数字金融与企业创新：机制与证据")
            report = verify_pdf(path, "数字金融与企业创新：机制与证据")
            self.assertTrue(report["ok"], report)
            self.assertEqual(report["pages"], 1)
            self.assertTrue(report["header_ok"])
            self.assertTrue(report["xml_tail"])
            self.assertGreaterEqual(report["title_overlap"], 0.6)

            bad = Path(directory) / "bad.pdf"
            bad.write_bytes(b"not a pdf")
            bad_report = verify_pdf(bad, "任意标题")
            self.assertFalse(bad_report["ok"])
            self.assertFalse(bad_report["header_ok"])


class TestEndToEndMock(unittest.TestCase):
    def test_mock_full_run(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            csv_path = root / "my_cnki.csv"
            status_path = root / "my_cnki_status.json"
            pdf_dir = root / "pdfs"
            code = main([
                "--mock", "--query", "数字金融与企业创新", "--limit", "5", "--pages", "2",
                "--download", "1", "--detail", "all", "--delay", "0",
                "--manual-timeout", "2", "--keep-open-seconds", "0", "--headless",
                "--output", str(csv_path), "--status-file", str(status_path),
                "--pdf-dir", str(pdf_dir), "--user-data-dir", str(root / "profile"),
            ])
            self.assertEqual(code, 0)
            with csv_path.open(encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 5)
            self.assertEqual(rows[0]["source"], "cnki")
            self.assertEqual(rows[0]["search_query"], "SU=数字金融与企业创新")
            self.assertTrue(rows[0]["abstract"])
            self.assertEqual(rows[0]["doi"], "10.1234/cnki.2024.001")
            status = json.loads(status_path.read_text(encoding="utf-8"))
            self.assertEqual(status["status"], "ok")
            self.assertEqual(status["counts"]["details"], 5)
            self.assertEqual(len(status["downloads"]), 1)
            self.assertTrue(status["downloads"][0]["ok"])
            self.assertEqual(status["downloads"][0]["verify"]["pages"], 1)
            self.assertTrue(any((pdf_dir / name).suffix == ".pdf" for name in __import__("os").listdir(pdf_dir)))


if __name__ == "__main__":
    unittest.main()
