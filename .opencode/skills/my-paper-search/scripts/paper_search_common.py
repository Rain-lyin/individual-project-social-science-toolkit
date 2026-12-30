"""文献检索脚本共用的凭据、请求、留痕与 CSV 工具。"""

import csv
import json
import os
import re
import shlex
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path


def discover_project_root():
    """支持当前课程项目，以及复制到其他项目的 .opencode/skill(s) 目录。"""
    explicit = os.environ.get("PAPER_SEARCH_ROOT")
    if explicit:
        return Path(explicit).expanduser().resolve()
    for parent in Path(__file__).resolve().parents:
        if (parent / "AGENTS.md").is_file() or (parent / ".opencode").is_dir():
            return parent
    return Path.cwd().resolve()


PROJECT_ROOT = discover_project_root()
RESULTS_DIR = PROJECT_ROOT / ("lesson2" if (PROJECT_ROOT / "lesson2").is_dir() else "paper-search-results")
CSV_FIELDS = [
    "title", "authors", "year", "venue", "doi", "arxiv_id", "source_id",
    "cited_by", "abstract", "snippet", "url", "query", "search_query",
    "source", "retrieved_at",
]
TIMEOUT = 30
ATTEMPTS = 3


class SearchError(Exception):
    """可以直接向用户展示的检索错误。"""


def configure_console():
    """避免 Windows 控制台因论文标题中的 Unicode 字符崩溃。"""
    import sys
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def get_api_key(*names, env_file=None):
    """环境变量优先，其次读根目录 .env；不修改进程环境、不打印密钥。"""
    for name in names:
        value = (os.environ.get(name) or "").strip()
        if value:
            return value
    path = Path(env_file or PROJECT_ROOT / ".env")
    if not path.is_file():
        return ""
    try:
        from dotenv import dotenv_values
    except ImportError as error:
        raise SearchError("读取 .env 需要 python-dotenv，请安装本工具 requirements.txt") from error
    config = dotenv_values(path, encoding="utf-8-sig")
    return next(((config.get(k) or "").strip() for k in names if (config.get(k) or "").strip()), "")


def query_terms(text):
    """裸词按 AND 连接；双引号内的多词短语保持为一个检索项。"""
    lexer = shlex.shlex(text, posix=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    lexer.quotes = '"'
    terms = list(lexer)
    if not terms:
        raise ValueError("--query 不能为空")
    return terms


def clean_text(value):
    return " ".join(str(value or "").split())


def normalize_doi(value):
    return re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", clean_text(value), flags=re.I).lower()


def redact(message, secrets=()):
    text = str(message)
    for secret in secrets:
        if secret:
            for spelling in (secret, urllib.parse.quote(secret, safe=""), urllib.parse.quote_plus(secret)):
                text = text.replace(spelling, "[REDACTED]")
    return re.sub(r"(?i)(api[_-]?key\s*[=:]\s*)[^\s&,]+", r"\1[REDACTED]", text)


def retry_delay(headers, minimum):
    """尊重 Retry-After；超长的配额等待交给用户稍后重试。"""
    value = headers.get("Retry-After", "") if headers else ""
    try:
        delay = float(value)
    except ValueError:
        try:
            delay = (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds()
        except (ValueError, TypeError, OverflowError):
            delay = 0
    return max(minimum, delay)


def fetch_bytes(url, *, headers=None, interval=1.1, secrets=()):
    """最多尝试三次；只重试暂时性故障，重试间隔不低于数据源要求。"""
    request = urllib.request.Request(url, headers={"User-Agent": "AI4S-course-search/1.0", **(headers or {})})
    for attempt in range(ATTEMPTS):
        delay = max(interval, 2 ** attempt)
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            detail = redact(exc.read(2048).decode("utf-8", errors="replace"), secrets)
            message = f"HTTP {exc.code}: {clean_text(detail)[:300]}"
            delay = retry_delay(exc.headers, delay)
            if exc.code not in {429, 500, 502, 503, 504} or attempt == ATTEMPTS - 1 or delay > 60:
                raise SearchError(message + "；请检查认证、额度或稍后重试。") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            if attempt == ATTEMPTS - 1:
                raise SearchError("网络连接失败，已尝试 3 次；请检查网络、代理或稍后重试。") from None
        time.sleep(delay)


def fetch_json(url, **kwargs):
    try:
        data = json.loads(fetch_bytes(url, **kwargs))
    except (ValueError, UnicodeError):
        raise SearchError("API 返回的内容不是有效 JSON。") from None
    if not isinstance(data, dict):
        raise SearchError("API 返回结构异常：应为 JSON 对象。")
    return data


def add_provenance(row, query, search_query, source, retrieved_at):
    return {**row, "query": query, "search_query": search_query, "source": source, "retrieved_at": retrieved_at}


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def deduplicate(rows):
    """按 DOI、去版本 arXiv ID、标题和年份做初步去重，保持原始顺序。"""
    seen = set()
    unique = []
    for row in rows:
        keys = set()
        if row.get("doi"):
            keys.add(("doi", normalize_doi(row["doi"])))
        if row.get("arxiv_id"):
            keys.add(("arxiv", re.sub(r"v\d+$", "", row["arxiv_id"])))
        title = "".join(c for c in clean_text(row.get("title")).casefold() if c.isalnum())
        if title:
            keys.add(("title_year", title, str(row.get("year", ""))))
        duplicate = bool(keys & seen)
        seen.update(keys)
        if not duplicate:
            unique.append(row)
    return unique


def write_csv(path, rows, fieldnames=None):
    """先完整写临时文件再替换；失败时保留原有 CSV。"""
    path = Path(path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8-sig", newline="", dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            writer = csv.DictWriter(handle, fieldnames=fieldnames or CSV_FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()
    return path
