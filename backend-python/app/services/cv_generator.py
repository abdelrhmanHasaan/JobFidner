"""
Tailored CV generator — builds a .docx file using python-docx.

Direct port of backend/services/cvGenerator.js. Uses the detected template
section order when available, otherwise falls back to a clean default.
"""

from __future__ import annotations

import logging
import os
import re
import time

from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Ensure output directory exists
GENERATED_DIR = os.path.abspath(settings.generated_dir)
os.makedirs(GENERATED_DIR, exist_ok=True)

DEFAULT_SECTIONS = [
    "Summary",
    "Skills",
    "Experience",
    "Education",
    "Certifications",
    "Languages",
]


async def generate_cv_docx(
    cv_data: dict,
    template: dict | None,
    cv_id: str,
    job_title: str | None = None,
) -> dict:
    """
    Build a tailored .docx CV.

    Args:
        cv_data: Structured CV data (matches cvExtractor schema).
        template: ``{"hasTemplate": bool, "sections": [{"title": str, "level": int}]}``
        cv_id: Used to namespace the output filename.
        job_title: Optional, used only for the filename.

    Returns:
        ``{"filename": str, "filepath": str}``
    """
    section_order = DEFAULT_SECTIONS
    if template and template.get("hasTemplate") and template.get("sections"):
        section_order = [s["title"] for s in template["sections"]]

    doc = Document()

    # ── Header: name + contact line ────────────────────────────────────
    name = cv_data.get("fullName") or "Your Name"
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(name)
    run.bold = True
    run.font.size = Pt(16)

    contact_bits = [
        cv_data.get("email"),
        cv_data.get("phone"),
        cv_data.get("location"),
    ]
    contact_line = "  |  ".join(b for b in contact_bits if b)
    if contact_line:
        p2 = doc.add_paragraph()
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run2 = p2.add_run(contact_line)
        run2.font.size = Pt(10)
        run2.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

    doc.add_paragraph()  # spacer

    # ── Sections ───────────────────────────────────────────────────────
    for section_title in section_order:
        _build_section(doc, section_title, cv_data)

    # ── Save ───────────────────────────────────────────────────────────
    safe_job = f"-{_slugify(job_title)}" if job_title else ""
    filename = f"cv-{cv_id}{safe_job}-{int(time.time())}.docx"
    filepath = os.path.join(GENERATED_DIR, filename)

    doc.save(filepath)
    logger.info("Generated tailored CV: %s", filename)

    return {"filename": filename, "filepath": filepath}


def _build_section(doc: Document, title: str, cv_data: dict) -> None:
    """Add a section to the document if the corresponding data exists."""
    key = title.lower()

    if "summary" in key and cv_data.get("summary"):
        doc.add_heading(title.upper(), level=2)
        doc.add_paragraph(cv_data["summary"])
        return

    if "skill" in key and cv_data.get("skills"):
        doc.add_heading(title.upper(), level=2)
        doc.add_paragraph(" • ".join(cv_data["skills"]))
        return

    if "experience" in key and cv_data.get("experience"):
        doc.add_heading(title.upper(), level=2)
        for exp in cv_data["experience"]:
            p = doc.add_paragraph()
            run_title = p.add_run(f"{exp.get('title', '')} — {exp.get('company', '')}")
            run_title.bold = True
            dates = f"  ({exp.get('startDate', '?')} – {exp.get('endDate', 'Present')})"
            run_dates = p.add_run(dates)
            run_dates.italic = True
            run_dates.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

            for bullet in exp.get("bullets", []):
                doc.add_paragraph(f"• {bullet}")
            doc.add_paragraph()
        return

    if "education" in key and cv_data.get("education"):
        doc.add_heading(title.upper(), level=2)
        for ed in cv_data["education"]:
            year_part = f", {ed['year']}" if ed.get("year") else ""
            doc.add_paragraph(
                f"{ed.get('degree', '')} — {ed.get('institution', '')}{year_part}"
            )
        return

    if "certification" in key and cv_data.get("certifications"):
        doc.add_heading(title.upper(), level=2)
        doc.add_paragraph(" • ".join(cv_data["certifications"]))
        return

    if "language" in key and cv_data.get("languages"):
        doc.add_heading(title.upper(), level=2)
        doc.add_paragraph(" • ".join(cv_data["languages"]))
        return

    # Skip empty/unrecognized sections


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower())
    return slug.strip("-")[:40]
