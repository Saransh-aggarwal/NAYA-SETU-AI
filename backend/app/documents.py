import json
import re
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZipFile

import pymupdf
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt
from fastapi import HTTPException
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate

TYPES = json.loads(Path(__file__).with_name("templates.json").read_text())
MAX = 5 * 1024 * 1024


def extract(name: str, data: bytes) -> str:
    if len(data) > MAX:
        raise HTTPException(413, "Maximum upload is 5 MB.")
    try:
        ext = Path(name).suffix.lower()
        if ext == ".pdf" and data.startswith(b"%PDF-"):
            with pymupdf.open(stream=data, filetype="pdf") as pdf:
                if pdf.needs_pass or len(pdf) > 40:
                    raise ValueError
                text = "\n".join(page.get_text() for page in pdf)
        elif ext == ".docx" and data.startswith(b"PK"):
            with ZipFile(BytesIO(data)) as z:
                infos = z.infolist()
                if (
                    len(infos) > 500
                    or sum(i.file_size for i in infos) > 20_000_000
                    or any("vbaproject" in n.lower() for n in z.namelist())
                ):
                    raise ValueError
                # Do not trust ZIP directory headers alone; bound actual decompressed bytes.
                total_read = 0
                for info in infos:
                    with z.open(info, "r") as member:
                        chunks = []
                        is_rels = info.filename.lower().endswith(".rels")
                        while True:
                            chunk = member.read(65536)
                            if not chunk:
                                break
                            total_read += len(chunk)
                            if total_read > 20_000_000:
                                raise ValueError
                            if is_rels:
                                chunks.append(chunk)
                        if is_rels and re.search(
                            rb'targetmode\s*=\s*["\']external["\']',
                            b"".join(chunks),
                            re.IGNORECASE,
                        ):
                            raise ValueError
            doc = Document(BytesIO(data))
            text = "\n".join(
                [p.text for p in doc.paragraphs]
                + [c.text for t in doc.tables for row in t.rows for c in row.cells]
            )
        else:
            raise ValueError
        text = text.strip()
        if not text or len(text) > 50000:
            raise ValueError
        return text
    except Exception:  # noqa: BLE001 - normalize third-party parser failures
        raise HTTPException(
            422,
            "Use a readable, unencrypted PDF or DOCX up to 40 PDF pages and 50,000 characters.",
        ) from None


_TYPE_CHECKS = {
    "legal_notice": ("subject", "Notice should clearly state a Subject line."),
    "consumer_complaint": (
        "verification",
        "Consumer Complaint drafts should include a Verification section.",
    ),
    "salary_notice": (
        "amount",
        "Salary Demand Notice should specify the unpaid amount.",
    ),
    "police_complaint": (
        "police station",
        "Police Complaint should identify the police station or Officer in Charge.",
    ),
    "rti_application": (
        "information",
        "RTI Application should specify the information or records requested.",
    ),
    "affidavit": (
        "verification",
        "Affidavit drafts should include a Verification section.",
    ),
}


def review(text: str, type_id: str | None = None):
    issues = []
    if not re.search(r"\b\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}\b", text):
        issues.append("Check the date. No numeric date found.")
    if re.search(r"_{3,}|\{\{|\bTBD\b", text):
        issues.append("Review unfilled placeholders.")
    if not re.search("sign", text, re.IGNORECASE):
        issues.append("Check whether signatures are needed.")
    if type_id in _TYPE_CHECKS:
        cue, message = _TYPE_CHECKS[type_id]
        if cue not in text.lower():
            issues.append(message)
    suggestion = re.sub(r"\b([a-zA-Z]+) +\1\b", r"\1", re.sub(" {2,}", " ", text))
    return {
        "text": text,
        "suggestion": suggestion,
        "issues": issues,
        "words": len(text.split()),
    }


DRAFT = "DRAFT - For advocate review"
HEADINGS = {
    "Verification",
    "Enclosures",
    "Earlier correspondence",
    "Earlier resolution attempts",
    "Previous reminders",
    "Month-wise salary breakdown",
    "People involved, if known",
    "Witness details",
    "Contact details",
    "Parent or guardian details",
    "Attestation, if required",
    "Preferred response format",
    "Fee or exemption details",
    "Records requested",
}


def blocks(text):
    lines = text.strip().splitlines()
    for i, line in enumerate(lines):
        value = line.strip()
        if not value:
            continue
        if i == 0 and value in {v[0] for v in TYPES.values()}:
            style = "title"
        elif value.startswith("Signature of "):
            style = "signature"
        elif (
            value in HEADINGS
            or value.startswith("Subject:")
            or (
                re.match(r"^\d+\. ", value)
                and len(value) < 85
                and i + 1 < len(lines)
                and lines[i + 1].strip()
                and lines[0] not in ("RTI Application", "Affidavit Draft")
            )
        ):
            style = "heading"
        else:
            style = "body"
        yield style, value


def word_document(text, stream):
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.left_margin, section.right_margin = Mm(30), Mm(23)
    section.top_margin, section.bottom_margin = Mm(25), Mm(25)
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    normal.paragraph_format.line_spacing = 1.3
    normal.paragraph_format.space_after = Pt(6)
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    footer.add_run("DRAFT    |    Page ").font.size = Pt(9)
    page = OxmlElement("w:fldSimple")
    page.set(qn("w:instr"), "PAGE")
    footer._p.append(page)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run(DRAFT).font.size = Pt(10)
    for style, value in blocks(text):
        p = doc.add_paragraph()
        run = p.add_run(value)
        run.bold = style in ("title", "heading")
        if style == "title":
            run.font.size = Pt(17)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if style == "signature":
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            p.paragraph_format.space_before = Pt(20)
        p.paragraph_format.keep_with_next = style in ("title", "heading")
    doc.save(stream)


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Times-Roman", 9)
    canvas.line(30 * mm, 19 * mm, A4[0] - 23 * mm, 19 * mm)
    canvas.drawString(30 * mm, 14 * mm, DRAFT)
    canvas.drawRightString(A4[0] - 23 * mm, 14 * mm, f"Page {doc.page}")
    canvas.restoreState()


def _unicode_font_name() -> str | None:
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    if "NyayaUnicode" in pdfmetrics.getRegisteredFontNames():
        return "NyayaUnicode"
    candidates = [
        Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/freefont/FreeSerif.ttf"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            pdfmetrics.registerFont(TTFont("NyayaUnicode", str(candidate)))
            return "NyayaUnicode"
    return None


def render(text: str, fmt: str) -> bytes:
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", text):
        raise HTTPException(422, "Unsupported control characters.")
    stream = BytesIO()
    if fmt == "docx":
        word_document(text, stream)
    else:
        text = text.replace("₹", "INR ")
        font_body = "Times-Roman"
        font_bold = "Times-Bold"
        try:
            text.encode("cp1252")
        except UnicodeError:
            unicode_font = _unicode_font_name()
            if not unicode_font:
                raise HTTPException(
                    422,
                    "Use DOCX for scripts outside the PDF font. Rupees are printed as INR.",
                ) from None
            font_body = unicode_font
            font_bold = unicode_font
        base = ParagraphStyle(
            "body", fontName=font_body, fontSize=12, leading=17, spaceAfter=6
        )
        styles = {
            "body": base,
            "title": ParagraphStyle(
                "title",
                parent=base,
                fontName=font_bold,
                fontSize=17,
                leading=22,
                alignment=1,
                spaceAfter=14,
                keepWithNext=True,
            ),
            "heading": ParagraphStyle(
                "heading",
                parent=base,
                fontName=font_bold,
                spaceBefore=7,
                keepWithNext=True,
            ),
            "signature": ParagraphStyle(
                "signature", parent=base, alignment=2, spaceBefore=20
            ),
        }
        doc = SimpleDocTemplate(
            stream,
            pagesize=A4,
            leftMargin=30 * mm,
            rightMargin=23 * mm,
            topMargin=25 * mm,
            bottomMargin=25 * mm,
        )
        doc.build(
            [Paragraph(escape(value), styles[style]) for style, value in blocks(text)],
            onFirstPage=footer,
            onLaterPages=footer,
        )
    return stream.getvalue()
