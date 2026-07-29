"""
CV file parser — extracts raw text and template descriptor from PDF / DOCX.

Direct Python port of backend/services/cvParser.js using pdfplumber (PDF)
and python-docx + mammoth (DOCX).
"""

from __future__ import annotations

import io
import logging
import re

import mammoth
import pdfplumber

logger = logging.getLogger(__name__)


async def parse_cv_file(content: bytes, filename: str) -> dict:
    """
    Parse an uploaded CV file into raw text + template descriptor.

    Args:
        content: Raw file bytes.
        filename: Original filename (for extension detection).

    Returns:
        ``{"rawText": str, "template": {"hasTemplate": bool, "sections": [...], "reason": str}}``
    """
    ext = ""
    if "." in filename:
        ext = "." + filename.rsplit(".", 1)[-1].lower()

    if ext == ".pdf":
        return _parse_pdf(content)
    if ext == ".docx":
        return _parse_docx(content)

    raise ValueError(f"Unsupported file type: {ext}. Please upload a .pdf or .docx file.")


# ── PDF ────────────────────────────────────────────────────────────────────

def _parse_pdf(content: bytes) -> dict:
    """Extract text from PDF. No reusable template is possible for PDFs."""
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        pages = [page.extract_text() or "" for page in pdf.pages]

    raw_text = "\n\n".join(pages).strip()
    if not raw_text:
        raise ValueError("Could not extract any text from the PDF. It may be scanned/image-only.")

    return {
        "rawText": raw_text,
        "template": {
            "hasTemplate": False,
            "sections": [],
            "reason": "PDF layout is not reliably re-editable",
        },
    }


# ── DOCX ───────────────────────────────────────────────────────────────────

def _parse_docx(content: bytes) -> dict:
    """Extract text and detect section headings from DOCX."""
    buf = io.BytesIO(content)

    # HTML for template detection
    style_map = [
        "p[style-name='Heading 1'] => h1:fresh",
        "p[style-name='Heading 2'] => h2:fresh",
        "p[style-name='Title'] => h1:fresh",
        "b => strong",
        "i => em",
    ]
    html_result = mammoth.convert_to_html(buf, style_map=style_map)
    html = html_result.value

    # Plain text for LLM extraction
    buf.seek(0)
    text_result = mammoth.extract_raw_text(buf)
    raw_text = text_result.value.strip()

    if not raw_text:
        raise ValueError("Could not extract any text from the DOCX file.")

    template = _detect_template_from_html(html)
    return {"rawText": raw_text, "template": template}


def _detect_template_from_html(html: str) -> dict:
    """
    Lightweight heuristic: extract headings (h1/h2) or bold standalone lines
    in document order to use as the section skeleton for tailored CV generation.
    """
    heading_matches = re.findall(r"<h([12])>(.*?)</h\1>", html, re.IGNORECASE)
    bold_matches = re.findall(
        r"<p><strong>([^<]{2,40})</strong></p>", html, re.IGNORECASE
    )

    sections: list[dict] = []
    seen: set[str] = set()

    for level_str, raw_title in heading_matches:
        title = _strip_tags(raw_title).strip()
        if title and title.lower() not in seen:
            sections.append({"title": title, "level": int(level_str)})
            seen.add(title.lower())

    # Fall back to bold lines if no real headings
    if not sections:
        for raw_title in bold_matches:
            title = raw_title.strip()
            if title and title.lower() not in seen:
                sections.append({"title": title, "level": 2})
                seen.add(title.lower())

    has_template = len(sections) >= 2
    return {
        "hasTemplate": has_template,
        "sections": sections,
        "reason": (
            "Detected section headings from the uploaded document"
            if has_template
            else "Could not confidently detect a reusable section structure"
        ),
    }


def _strip_tags(html_str: str) -> str:
    return re.sub(r"<[^>]+>", "", html_str)
