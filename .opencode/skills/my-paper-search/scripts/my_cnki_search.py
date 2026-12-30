"""知网 CNKI 检索：可见浏览器模拟检索、统一题录导出、运行状态留痕、PDF 下载与校验。

本地无网络测试用 --mock（读取 tests/fixtures/mock_cnki 下的页面）；
真实检索默认打开可见的 Edge 浏览器，遇到登录/验证码时保留浏览器等待人工处理。
"""

import argparse
import json
import re
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlparse

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

from cnki_pdf_check import build_sample_pdf, verify_pdf
from paper_search_common import (
    CSV_FIELDS, RESULTS_DIR, SearchError, add_provenance, clean_text,
    configure_console, deduplicate, normalize_doi, utc_now, write_csv,
)

SKILL_DIR = Path(__file__).resolve().parents[1]
MOCK_DIR = SKILL_DIR / "tests" / "fixtures" / "mock_cnki"
DEBUG_DIR = RESULTS_DIR / "my_cnki_debug"
CNKI_HOME = "https://www.cnki.net/"
_BROWSER_CANDIDATES = {
    "msedge": [
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
        Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
        Path("/usr/bin/microsoft-edge"),
    ],
    "chrome": [
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
        Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        Path("/usr/bin/google-chrome"),
    ],
}
EDGE_PATH = _BROWSER_CANDIDATES["msedge"][0]
CHROME_PATH = _BROWSER_CANDIDATES["chrome"][0]
DEFAULT_PROFILE = RESULTS_DIR / ".cnki_browser_profile"


def resolve_channel(browser):
    """跨平台发现浏览器通道；找不到时回退 Playwright 自带 chromium。"""
    if browser == "chromium":
        return None, "使用 Playwright chromium"
    candidates = _BROWSER_CANDIDATES.get(browser, [])
    for candidate in candidates:
        if candidate.is_file():
            return browser, f"使用本机 {browser}"
    if browser == "auto":
        for name in ("msedge", "chrome"):
            for candidate in _BROWSER_CANDIDATES[name]:
                if candidate.is_file():
                    return name, f"自动选择本机 {name}"
    return None, f"未找到本机 {browser}，回退 Playwright chromium"

DEFAULT_LIMIT = 5
LIMIT_MAX = 50
WAIT_MS = 20000
MANUAL_TIMEOUT = 600
KEEP_OPEN_SECONDS = 300

SEARCH_INPUTS = (
    "#txt_SearchText", "textarea.search-input", "#txtSearch", "input[name='kw']",
    "input#searchInput", "input[placeholder*='检索']", "input[placeholder*='搜索']",
    "textarea[placeholder*='检索']", "input[type='text']",
)
SEARCH_BUTTONS = (
    ".search-btn", "div.search-btn", "#btnSearch", "button:has-text('检索')",
    "button:has-text('搜索')", "input[type='submit']", "a:has-text('检索')",
)
ROW_SELECTORS = (
    "table.result-table-list tbody tr", ".result-table-list tr",
    "ul.result-list li", ".ResultItem", "div.result-item",
)
TITLE_LINKS = (
    "td.name a", "td.title a", ".result-table-list td.name a", "a.fz14",
    "a[href*='detail']", "a[href*='dbcode']", ".title a", "h3 a",
)
NEXT_SELECTORS = (
    "a#nxt", "a.next", "a:has-text('下一页')", "button:has-text('下一页')",
    ".pagination a:has-text('>')",
)
ABSTRACT_SELECTORS = (
    ".abstract", "#abstract", ".abstract-text", ".abstract-content",
    "[class*='abstract']", ".see",
)
DOWNLOAD_SELECTORS = (
    "a:has-text('PDF下载')", "a:has-text('下载PDF')", "a:has-text('下载')",
    "a[href*='download']", "button:has-text('下载')",
)
BLOCK_PHRASES = (
    (("请完成安全验证", "安全验证", "请输入验证码", "滑动验证", "图形验证码", "拖动滑块"), "验证码"),
    (("登录后方可", "登录后查看", "登录后下载", "请登录后再", "扫码登录", "账号登录"), "登录"),
    (("IP未授权", "IP 未授权", "无访问权限", "访问受限", "未授权访问", "机构未订购", "尚无权", "暂无权限", "请通过机构登录"), "机构访问"),
)
DOI_RE = re.compile(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+")
YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def start_mock_server():
    """在本地 HTTP 上提供模拟页面，确保 download 属性触发真实下载事件。"""
    handler = lambda *args, **kwargs: _QuietHandler(*args, directory=str(MOCK_DIR), **kwargs)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}/"


def first_visible(root, selectors):
    """在给定页面或元素内返回第一个可见匹配元素。"""
    for selector in selectors:
        try:
            locator = root.locator(selector).first
            if locator.count() and locator.is_visible(timeout=1500):
                return locator
        except PlaywrightError:
            continue
    return None


def detect_block(page):
    """只识别可见的阻断文案；知网结果页藏有不可见的验证码模板文本，不能用 body.innerText。"""
    for phrases, label in BLOCK_PHRASES:
        for phrase in phrases:
            try:
                locator = page.get_by_text(phrase, exact=False).first
                if locator.count() and locator.is_visible(timeout=1000):
                    return label
            except PlaywrightError:
                continue
    try:
        captcha = page.locator("input[placeholder*='验证码'], img[src*='captcha' i]").first
        if captcha.count() and captcha.is_visible(timeout=1000):
            return "验证码"
    except PlaywrightError:
        pass
    return ""


def save_status(path, status):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def debug_screenshot(page, label):
    DEBUG_DIR.mkdir(parents=True, exist_ok=True)
    filename = DEBUG_DIR / f"{label}_{int(time.time())}.png"
    try:
        page.screenshot(path=str(filename), full_page=False)
        return str(filename)
    except PlaywrightError:
        return ""


def wait_for_manual(page, status, timeout, keep_open_seconds):
    """保留可见浏览器等待人工登录/验证；页面恢复后自动继续。"""
    reason = detect_block(page) or "人工处理"
    try:
        page.bring_to_front()
    except PlaywrightError:
        pass
    screenshot = debug_screenshot(page, "blocked")
    event = {"reason": reason, "at": utc_now(), "screenshot": screenshot, "resolved": False}
    status["manual_interventions"].append(event)
    save_status(status["status_file"], status)

    deadline = time.time() + max(0, timeout)
    last_print = 0.0
    while time.time() < deadline:
        now = time.time()
        if now - last_print >= 10:
            remaining = int(deadline - now)
            print(
                f"\n检测到「{reason}」阻断。请在已置前的浏览器窗口中完成登录/机构认证/验证码；"
                f"脚本会每 1.5 秒自动检测并继续（最多再等待 {remaining} 秒）。"
                f"\n页面标题：{page.title()}；页面地址：{page.url[:160]}",
                flush=True,
            )
            last_print = now
        page.wait_for_timeout(1500)
        if not detect_block(page):
            event["resolved"] = True
            event["resolved_at"] = utc_now()
            print("检测到阻断已解除，继续检索。", flush=True)
            save_status(status["status_file"], status)
            return True

    extra_deadline = time.time() + max(0, keep_open_seconds)
    if extra_deadline > time.time():
        print(
            f"仍检测到阻断；浏览器继续保持打开 {keep_open_seconds} 秒，处理完成后会自动继续。",
            flush=True,
        )
        while time.time() < extra_deadline:
            page.wait_for_timeout(1500)
            if not detect_block(page):
                event["resolved"] = True
                event["resolved_at"] = utc_now()
                print("检测到阻断已解除，继续检索。", flush=True)
                save_status(status["status_file"], status)
                return True
    status["notes"].append(f"人工处理超时：{reason}")
    save_status(status["status_file"], status)
    return False


def ensure_unblocked(page, status, args):
    if not detect_block(page):
        return True
    return wait_for_manual(page, status, args.manual_timeout, args.keep_open_seconds)


def open_search_page(page, args, status):
    url = args.mock_base_url + "home.html" if args.mock else CNKI_HOME
    page.goto(url, wait_until="domcontentloaded", timeout=WAIT_MS)
    page.wait_for_timeout(800)
    if not ensure_unblocked(page, status, args):
        return False

    search_input = first_visible(page, SEARCH_INPUTS)
    if search_input is None:
        debug_screenshot(page, "no_search_box")
        raise SearchError("未找到知网检索输入框；页面结构可能已变化，请查看 my_cnki_debug 截图")

    search_input.fill(args.query)
    button = first_visible(page, SEARCH_BUTTONS)
    if button is not None:
        button.click()
    else:
        search_input.press("Enter")
    page.wait_for_timeout(1200)
    if not ensure_unblocked(page, status, args):
        return False

    try:
        page.wait_for_selector(", ".join(ROW_SELECTORS), timeout=WAIT_MS)
    except PlaywrightTimeoutError:
        if not ensure_unblocked(page, status, args):
            return False
        debug_screenshot(page, "no_results")
        raise SearchError("检索后未找到结果列表；可能是检索词无命中、页面结构变化或被反爬拦截")
    body = page.locator("body").inner_text(timeout=3000)
    match = re.search(r"共(?:找到|检索到|计)\s*([\d,]+)\s*(?:条|篇|篇文献)", body)
    status["total_hint"] = match.group(1) if match else ""
    return True


def extract_rows(page):
    """从检索结果页提取题录；缺失字段留空，返回 (题录, 标题链接) 列表。"""
    found = []
    seen = set()
    for selector in ROW_SELECTORS:
        rows = page.locator(selector)
        count = rows.count()
        if not count:
            continue
        for index in range(count):
            row = rows.nth(index)
            link = first_visible(row, TITLE_LINKS)
            if link is None:
                continue
            title = clean_text(link.inner_text(timeout=2000))
            if not title:
                continue
            href = clean_text(link.get_attribute("href") or "")
            url = urljoin(page.url, href) if href and not href.startswith("javascript") else ""
            row_text = clean_text(row.inner_text(timeout=2000))
            author_locator = first_visible(row, ("td.author", ".author", "[class*='author']"))
            source_locator = first_visible(row, ("td.source", ".source", "td.journal", "[class*='journal']"))
            date_locator = first_visible(row, ("td.date", ".date", "td.year", "[class*='year']"))
            authors = clean_text(author_locator.inner_text(timeout=1500)) if author_locator else ""
            venue = clean_text(source_locator.inner_text(timeout=1500)) if source_locator else ""
            date_text = clean_text(date_locator.inner_text(timeout=1500)) if date_locator else row_text
            year_match = YEAR_RE.search(date_text)
            doi_match = DOI_RE.search(row_text)
            parsed = parse_qs(urlparse(url).query)
            source_id = clean_text(
                (parsed.get("filename") or parsed.get("id") or parsed.get("dbcode") or [""])[0]
            )
            record = {field: "" for field in CSV_FIELDS}
            record.update({
                "title": title,
                "authors": "; ".join(part.strip() for part in re.split(r"[;；]", authors) if part.strip()),
                "year": year_match.group(0) if year_match else "",
                "venue": venue,
                "doi": normalize_doi(doi_match.group(0)) if doi_match else "",
                "source_id": source_id,
                "url": url,
                "snippet": row_text[:500],
            })
            key = record["url"] or record["title"]
            if key in seen:
                continue
            seen.add(key)
            found.append((record, link))
        if found:
            break
    return found


def extract_detail(detail, record):
    """在详情页补充摘要、DOI、年份与期刊，字段缺失时保持为空。"""
    body = clean_text(detail.locator("body").inner_text(timeout=5000))
    abstract_locator = first_visible(detail, ABSTRACT_SELECTORS)
    if abstract_locator is not None:
        abstract = clean_text(abstract_locator.inner_text(timeout=2000))
        abstract = re.sub(r"^\s*摘\s*要\s*[:：]?\s*", "", abstract)
    else:
        match = re.search(r"摘\s*要\s*[:：]?\s*(.{20,2000}?)(?:关\s*键\s*词|DOI|中图分类号|收\s*稿|作者简\s*介|$)", body, re.S)
        abstract = clean_text(match.group(1)) if match else ""
    record["abstract"] = abstract

    doi_match = DOI_RE.search(body)
    if doi_match:
        record["doi"] = normalize_doi(doi_match.group(0))
    if not record["year"]:
        year_match = YEAR_RE.search(body)
        if year_match:
            record["year"] = year_match.group(0)
    if not record["venue"]:
        venue_match = re.search(r"(?:刊\s*名|期\s*刊|来\s*源|出\s*版\s*源)\s*[:：]\s*([^\s；;，,]{2,80})", body)
        if venue_match:
            record["venue"] = clean_text(venue_match.group(1))
    return record


def open_detail(context, results_page, link):
    """点击题名链接，兼容新标签页打开与当前页跳转。"""
    try:
        with context.expect_page(timeout=2500) as popup:
            link.click(timeout=8000)
        return popup.value, True
    except PlaywrightTimeoutError:
        return results_page, False
    except PlaywrightError:
        try:
            link.click(timeout=8000)
        except PlaywrightError:
            pass
        return results_page, False


def safe_filename(value, limit=80):
    cleaned = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", clean_text(value)).strip(" .")
    return (cleaned or "cnki_paper")[:limit]


def attempt_download(detail_page, record, args, status):
    """点击详情页的下载按钮，保存并校验 PDF；返回可写入状态文件的字典。"""
    report = {"index": args.download, "title": record["title"], "ok": False, "error": ""}
    status["downloads"].append(report)
    if not ensure_unblocked(detail_page, status, args):
        report["error"] = "人工处理未完成，未能点击下载按钮"
        save_status(status["status_file"], status)
        return report

    button = first_visible(detail_page, DOWNLOAD_SELECTORS)
    if button is None:
        report["error"] = "详情页未找到 PDF 下载按钮（可能需要登录/机构权限）"
        save_status(status["status_file"], status)
        return report

    args.pdf_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{safe_filename(record['title'])}_{safe_filename(record['source_id'], 30)}.pdf"
    target = args.pdf_dir / filename
    for attempt in range(2):
        try:
            with detail_page.expect_download(timeout=15000) as download_info:
                button.click(timeout=8000)
            download = download_info.value
            download.save_as(str(target))
            report["download_name"] = download.suggested_filename
            report["path"] = str(target)
            report["verify"] = verify_pdf(target, record["title"])
            report["ok"] = bool(report["verify"]["ok"])
            if not report["ok"]:
                report["error"] = "PDF 校验未通过，详见 verify 字段"
            break
        except PlaywrightTimeoutError:
            if not ensure_unblocked(detail_page, status, args):
                report["error"] = "下载被登录/验证码阻断，人工处理未完成"
                break
            if attempt == 1:
                report["error"] = "点击下载后未触发文件下载；可能无权限或按钮需要登录"
        except (PlaywrightError, OSError) as exc:
            report["error"] = f"下载或保存失败：{type(exc).__name__}: {exc}"
            break
    if "verify" in report:
        Path(str(target) + ".verify.json").write_text(
            json.dumps(report["verify"], ensure_ascii=False, indent=2), encoding="utf-8"
        )
    save_status(status["status_file"], status)
    return report


def build_status(args, search_query):
    return {
        "source": "cnki",
        "mode": "mock" if args.mock else "live",
        "status": "running",
        "query": args.query,
        "search_query": search_query,
        "field": args.field,
        "limit": args.limit,
        "pages": args.pages,
        "browser": args.browser,
        "headless": args.headless,
        "year_filter": {
            "from_year": args.from_year,
            "to_year": args.to_year,
            "applied": "client_side_after_extraction" if (args.from_year or args.to_year) else "none",
        },
        "started_at": utc_now(),
        "finished_at": "",
        "total_hint": "",
        "counts": {"rows": 0, "details": 0},
        "manual_interventions": [],
        "downloads": [],
        "errors": [],
        "notes": [],
        "output_csv": str(args.output.resolve()),
        "status_file": str(args.status_file.resolve()),
        "pdf_dir": str(args.pdf_dir.resolve()),
        "profile": str(args.user_data_dir.resolve()),
    }


def main(argv=None):
    configure_console()
    parser = argparse.ArgumentParser(description="检索知网 CNKI，导出统一题录 CSV，可下载并校验 PDF")
    parser.add_argument("--query", help="检索关键词或论文题名（中文请加引号）")
    parser.add_argument("--query-file", help="从 UTF-8 文件读取检索词（单行），优先于 --query；避免终端编码问题")
    parser.add_argument("--field", default="SU", choices=("SU", "TI", "KY", "AB"), help="检索字段：SU主题/TI篇名/KY关键词/AB摘要，默认 SU")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help=f"最多提取题录数，1-{LIMIT_MAX}，默认 {DEFAULT_LIMIT}")
    parser.add_argument("--pages", type=int, default=1, help="最多翻页数，默认 1")
    parser.add_argument("--detail", choices=("all", "first", "none"), default="all", help="访问详情页补充摘要/DOI：all/first/none，默认 all")
    parser.add_argument("--download", type=int, default=0, help="下载第 N 条题录的 PDF（从 1 开始，0 表示不下载）")
    parser.add_argument("--delay", type=float, default=0.8, help="详情页之间的间隔秒数，默认 0.8")
    parser.add_argument("--manual-timeout", type=int, default=MANUAL_TIMEOUT, help="遇到登录/验证码时等待人工处理的秒数，默认 600")
    parser.add_argument("--keep-open-seconds", type=int, default=KEEP_OPEN_SECONDS, help="超时后浏览器继续保持打开的秒数，默认 300")
    parser.add_argument("--from-year", type=int, help="可选起始年份；知网页面先提取题录，再按题录年份做客户端过滤")
    parser.add_argument("--to-year", type=int, help="可选结束年份；客户端过滤，不改变知网服务端排序")
    parser.add_argument("--browser", choices=("auto", "msedge", "chrome", "chromium"), default="msedge", help="浏览器通道，默认 msedge；auto 自动发现，找不到回退 chromium")
    parser.add_argument("--headless", action="store_true", help="使用无头浏览器；默认打开可见窗口")
    parser.add_argument("--mock", action="store_true", help="本地模拟测试：读取 tests/fixtures/mock_cnki，不访问知网")
    parser.add_argument("--output", default=RESULTS_DIR / "my_cnki.csv", help="题录 CSV 输出路径")
    parser.add_argument("--status-file", default=RESULTS_DIR / "my_cnki_status.json", help="运行状态 JSON 输出路径")
    parser.add_argument("--pdf-dir", default=RESULTS_DIR / "my_cnki_pdfs", help="PDF 下载目录")
    parser.add_argument("--user-data-dir", default=DEFAULT_PROFILE, help="持久化浏览器配置目录，用于保留登录状态")
    args = parser.parse_args(argv)

    for name in ("output", "status_file", "pdf_dir", "user_data_dir"):
        setattr(args, name, Path(getattr(args, name)))
    if args.query_file:
        try:
            args.query = Path(args.query_file).read_text(encoding="utf-8-sig").strip()
        except OSError as exc:
            parser.error(f"无法读取 --query-file：{exc}")
    args.query = (args.query or "").strip()
    if not args.query:
        parser.error("请提供 --query 或 --query-file")
    if not 1 <= args.limit <= LIMIT_MAX:
        parser.error(f"--limit 必须在 1 到 {LIMIT_MAX} 之间")
    if args.pages < 1:
        parser.error("--pages 必须至少为 1")
    if args.download < 0:
        parser.error("--download 不能为负数")
    if args.delay < 0:
        parser.error("--delay 不能为负数")
    if args.from_year is not None and args.to_year is not None and args.from_year > args.to_year:
        parser.error("--from-year 不能大于 --to-year")

    mock_server = None
    if args.mock:
        sample_pdf = MOCK_DIR / "sample.pdf"
        if not sample_pdf.is_file():
            build_sample_pdf(sample_pdf, "数字金融与企业创新：机制与证据")
        mock_server, args.mock_base_url = start_mock_server()

    search_query = f"{args.field}={args.query}"
    status = build_status(args, search_query)
    save_status(args.status_file, status)

    channel, browser_note = resolve_channel(args.browser)
    status["browser_resolved"] = channel or "chromium"
    if browser_note:
        status["notes"].append(browser_note)

    records = []
    try:
        with sync_playwright() as pw:
            context_options = dict(
                user_data_dir=str(args.user_data_dir.resolve()),
                headless=args.headless,
                channel=channel,
                locale="zh-CN",
                timezone_id="Asia/Shanghai",
                viewport={"width": 1366, "height": 900},
                accept_downloads=True,
                chromium_sandbox=True,
            )
            try:
                context = pw.chromium.launch_persistent_context(**context_options)
            except PlaywrightError:
                context_options["chromium_sandbox"] = False
                context = pw.chromium.launch_persistent_context(**context_options)
            page = context.pages[0] if context.pages else context.new_page()
            print(f"模式：{'本地模拟' if args.mock else '知网实测'}；检索式：{search_query}", flush=True)
            if not open_search_page(page, args, status):
                status["status"] = "blocked"
                status["errors"].append("检索前的人工处理未完成")
                save_status(args.status_file, status)
                return 2

            for page_number in range(1, args.pages + 1):
                if page_number > 1:
                    next_link = first_visible(page, NEXT_SELECTORS)
                    if next_link is None:
                        status["notes"].append(f"第 {page_number} 页无下一页按钮，停止翻页")
                        break
                    next_link.click(timeout=8000)
                    page.wait_for_timeout(1000)
                    if not ensure_unblocked(page, status, args):
                        status["status"] = "blocked"
                        break
                    try:
                        page.wait_for_selector(", ".join(ROW_SELECTORS), timeout=WAIT_MS)
                    except PlaywrightTimeoutError:
                        status["notes"].append("翻页后未加载结果列表，停止翻页")
                        break

                page_rows = extract_rows(page)
                status["counts"]["rows"] = len(page_rows)
                print(f"第 {page_number} 页提取 {len(page_rows)} 条题录", flush=True)
                for offset, (record, link) in enumerate(page_rows, start=1):
                    if len(records) >= args.limit:
                        break
                    global_index = len(records) + 1
                    need_detail = args.detail == "all" or (args.detail == "first" and global_index == 1)
                    if need_detail:
                        detail_page, is_popup = open_detail(context, page, link)
                        try:
                            detail_page.wait_for_load_state("domcontentloaded", timeout=WAIT_MS)
                            if not ensure_unblocked(detail_page, status, args):
                                status["status"] = "blocked"
                                status["errors"].append("详情页人工处理未完成")
                            else:
                                detail_page.wait_for_timeout(int(args.delay * 1000))
                                extract_detail(detail_page, record)
                                status["counts"]["details"] += 1
                                if args.download == global_index:
                                    attempt_download(detail_page, record, args, status)
                        finally:
                            if is_popup:
                                detail_page.close()
                            else:
                                page.go_back(wait_until="domcontentloaded", timeout=WAIT_MS)
                                page.wait_for_timeout(500)
                    records.append(record)
                if len(records) >= args.limit:
                    break

            context.close()
    except (SearchError, PlaywrightError, OSError, ValueError) as exc:
        status["status"] = "error"
        status["errors"].append(f"{type(exc).__name__}: {exc}")
        debug_note = "若页面被反爬拦截，请查看 my_cnki_debug 截图；若缺少浏览器，请运行 playwright install chromium。"
        print(f"错误：{exc}\n{debug_note}", file=sys.stderr)
        save_status(args.status_file, status)
        return 1
    finally:
        if mock_server is not None:
            mock_server.shutdown()
            mock_server.server_close()

    if args.from_year is not None or args.to_year is not None:
        kept = []
        for record in records:
            year = str(record.get("year") or "").strip()
            if year.isdigit():
                value = int(year)
                if args.from_year is not None and value < args.from_year:
                    continue
                if args.to_year is not None and value > args.to_year:
                    continue
            kept.append(record)
        status["counts"]["year_filtered_out"] = len(records) - len(kept)
        records = kept

    retrieved_at = utc_now()
    rows = deduplicate([
        add_provenance(record, args.query, search_query, "cnki", retrieved_at)
        for record in records[:args.limit]
    ])
    output = write_csv(args.output, rows)
    status["counts"]["rows"] = len(rows)
    if status["status"] == "running":
        status["status"] = "partial" if status["downloads"] and not status["downloads"][0]["ok"] else "ok"
    status["finished_at"] = utc_now()
    save_status(args.status_file, status)

    print(f"Query: {search_query}")
    for index, row in enumerate(rows, 1):
        print(f"[{index}] {row['title']}")
        print(f"    Year: {row['year'] or '(空)'}  Venue: {row['venue'] or '(空)'}  DOI: {row['doi'] or '(空)'}")
    print(f"导出 {len(rows)} 条题录：{output}")
    print(f"运行状态：{args.status_file}（{status['status']}）")
    for report in status["downloads"]:
        if report.get("ok"):
            verify = report.get("verify", {})
            print(f"PDF 已保存并校验通过：{report['path']}（{verify.get('pages', 0)} 页，XML 尾部={verify.get('xml_tail', False)}）")
        else:
            print(f"PDF 未成功：{report.get('error', '未知原因')}")
    return 0 if status["status"] in ("ok", "partial") else 2


if __name__ == "__main__":
    sys.exit(main())
