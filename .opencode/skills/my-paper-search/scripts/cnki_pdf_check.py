"""知网 PDF 结构/页数/题名校验，以及供本地模拟测试使用的样例 PDF。

部分知网 PDF 在 %%EOF 之后附带 XML 信息；校验时先尝试直接解析，
失败则去掉 XML 尾部再解析，并记录 repaired / xml_tail 状态。
"""

import hashlib
import io
import logging
from pathlib import Path

from pypdf import PdfReader

logging.getLogger("pypdf").setLevel(logging.ERROR)

MIN_TITLE_OVERLAP = 0.6


def _chars(value):
    return {char for char in str(value or "").casefold() if char.isalnum()}


def title_overlap(expected, extracted):
    expected_chars = _chars(expected)
    if not expected_chars:
        return 0.0
    return len(expected_chars & _chars(extracted)) / len(expected_chars)


def _escape_pdf_text(value):
    return str(value).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_sample_pdf(path, title="Sample Paper Title"):
    """生成一个带 XML 尾部的合法 PDF，仅用于本地模拟测试。"""
    content = f"BT /F1 16 Tf 72 720 Td ({_escape_pdf_text(title)}) Tj ET".encode("latin-1", errors="replace")
    utf16_title = b"<FEFF" + title.encode("utf-16-be").hex().upper().encode("ascii") + b">"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        f"<< /Length {len(content)} >>\nstream\n".encode("ascii") + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Title " + utf16_title + b" >>",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output += f"{number} 0 obj\n".encode("ascii") + body + b"\nendobj\n"
    xref_offset = len(output)
    output += f"xref\n0 {len(objects) + 1}\n".encode("ascii")
    output += b"0000000000 65535 f \n"
    for offset in offsets:
        output += f"{offset:010d} 00000 n \n".encode("ascii")
    output += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Info {len(objects)} 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    ).encode("ascii")
    output += b"\n<!-- CNKI XML tail -->\n<paper><title>sample</title></paper>\n"
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(output)
    return target


def clean_meta_title(value):
    """pypdf 对 UTF-16 标题有时带回 BOM 或花括号，清理后再比对。"""
    text = str(value or "").strip()
    return text.strip("{}").replace("\ufeff", "").strip()


def verify_pdf(path, expected_title=""):
    """返回可写入运行状态 JSON 的校验结果字典。"""
    target = Path(path)
    report = {
        "path": str(target),
        "exists": target.is_file(),
        "size_bytes": target.stat().st_size if target.is_file() else 0,
        "sha256": "",
        "header_ok": False,
        "pages": 0,
        "xml_tail": False,
        "repaired": False,
        "title_overlap": 0.0,
        "title_snippet": "",
        "metadata_title": "",
        "ok": False,
        "errors": [],
    }
    if not report["exists"]:
        report["errors"].append("文件不存在")
        return report
    data = target.read_bytes()
    report["sha256"] = hashlib.sha256(data).hexdigest()
    report["header_ok"] = data.startswith(b"%PDF-")
    if not report["header_ok"]:
        report["errors"].append("缺少 %PDF- 文件头")

    eof_index = data.rfind(b"%%EOF")
    if eof_index >= 0:
        tail = data[eof_index + 5:]
        report["xml_tail"] = b"<" in tail and b">" in tail

    reader = None
    try:
        reader = PdfReader(io.BytesIO(data))
        _ = len(reader.pages)
    except Exception as exc:  # pypdf 对不同尾部垃圾的容忍度不一，做一次修复尝试。
        report["errors"].append(f"pypdf 解析失败：{type(exc).__name__}: {exc}")
        if eof_index > 0:
            try:
                reader = PdfReader(io.BytesIO(data[:eof_index + 5]))
                report["repaired"] = True
                report["errors"].append("已去掉 %%EOF 后的 XML 尾部重新解析")
            except Exception as exc2:
                report["errors"].append(f"去尾部后仍解析失败：{type(exc2).__name__}: {exc2}")
                reader = None

    if reader is not None:
        try:
            report["pages"] = len(reader.pages)
            if report["pages"] == 0:
                report["errors"].append("PDF 页数为 0")
        except Exception as exc:
            report["errors"].append(f"读取页数失败：{exc}")
        if expected_title:
            try:
                sample = []
                for page in reader.pages[:2]:
                    sample.append(page.extract_text() or "")
                try:
                    report["metadata_title"] = clean_meta_title(reader.metadata.title if reader.metadata else "")
                    sample.append(report["metadata_title"])
                except Exception:
                    pass
                extracted = "\n".join(sample)
                report["title_snippet"] = " ".join(extracted.split())[:300]
                report["title_overlap"] = round(title_overlap(expected_title, extracted), 3)
                if report["title_overlap"] < MIN_TITLE_OVERLAP:
                    report["errors"].append(
                        f"题名匹配度 {report['title_overlap']:.0%} 低于 {MIN_TITLE_OVERLAP:.0%}；"
                        "知网 PDF 字体编码可能导致提取文本乱码，请人工核对"
                    )
            except Exception as exc:
                report["errors"].append(f"提取 PDF 文本失败：{exc}")

    report["ok"] = (
        report["header_ok"]
        and report["pages"] > 0
        and (not expected_title or report["title_overlap"] >= MIN_TITLE_OVERLAP)
    )
    return report
