"""
Phase 7 Academic Export Service for StudyOrbit AI:
- Real A4 PDF exports via fpdf2 with server-resolved Unicode/Devanagari font support (Nirmala.ttc)
- Structured Markdown (.md) exports
- Strict per-user storage isolation & sanitized filename / path-traversal checks
"""

import os
import re
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fpdf import FPDF
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.models.learning import (
    AcademicExportRecord,
    AcademicNote,
    FlashcardDeck,
    PracticeQuestionSet,
    TutorConversation,
    TutorMessage,
)
from app.models.assessment import (
    Assessment,
    AssessmentAttempt,
    AssessmentQuestion,
    AttemptAnswer,
    VivaSession,
)
from app.utils.mermaid_utils import extract_and_normalize_mermaid, sanitize_markdown_mermaid_blocks

logger = get_logger("studyorbit.services.export")

EXPORT_BASE_DIR = (Path(__file__).resolve().parent.parent.parent / "exports").resolve()
EXPORT_BASE_DIR.mkdir(parents=True, exist_ok=True)


def _find_unicode_font_paths() -> Tuple[Optional[str], Optional[str]]:
    """Server-side resolution for Regular and Bold Unicode/Devanagari fonts (Hindi, Nepali, English)."""
    regular_candidates = [
        r"C:\Windows\Fonts\Nirmala.ttc",
        r"C:\Windows\Fonts\Nirmala.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    bold_candidates = [
        r"C:\Windows\Fonts\NirmalaB.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    reg = next((p for p in regular_candidates if os.path.isfile(p)), None)
    bold = next((p for p in bold_candidates if os.path.isfile(p)), None)
    return reg, bold


def _find_unicode_font_path() -> Optional[str]:
    reg, _ = _find_unicode_font_paths()
    return reg


_LATEX_SYMBOL_MAP: Dict[str, str] = {
    r"\alpha": "α",
    r"\beta": "β",
    r"\gamma": "γ",
    r"\delta": "δ",
    r"\epsilon": "ε",
    r"\theta": "θ",
    r"\lambda": "λ",
    r"\mu": "μ",
    r"\pi": "π",
    r"\sigma": "σ",
    r"\tau": "τ",
    r"\phi": "φ",
    r"\omega": "ω",
    r"\Delta": "Δ",
    r"\Sigma": "Σ",
    r"\Omega": "Ω",
    r"\sum": "∑",
    r"\prod": "∏",
    r"\int": "∫",
    r"\infty": "∞",
    r"\approx": "≈",
    r"\leq": "≤",
    r"\le": "≤",
    r"\geq": "≥",
    r"\ge": "≥",
    r"\neq": "≠",
    r"\ne": "≠",
    r"\times": "×",
    r"\cdot": "·",
    r"\pm": "±",
    r"\rightarrow": "→",
    r"\to": "→",
    r"\leftarrow": "←",
    r"\Rightarrow": "⇒",
    r"\leftrightarrow": "↔",
    r"\in": "∈",
    r"\notin": "∉",
    r"\forall": "∀",
    r"\exists": "∃",
    r"\partial": "∂",
    r"\nabla": "∇",
}


def _normalize_latex_to_unicode(expr: str) -> str:
    """Converts common inline/display LaTeX macros into readable Unicode math for A4 PDF output."""
    out = expr.strip()
    out = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"(\1)/(\2)", out)
    out = re.sub(r"\\sqrt\{([^{}]+)\}", r"√(\1)", out)
    out = re.sub(r"\\text\{([^{}]+)\}", r"\1", out)
    out = re.sub(r"\\mathrm\{([^{}]+)\}", r"\1", out)
    out = re.sub(r"\\mathbf\{([^{}]+)\}", r"\1", out)
    for latex_cmd, sym in sorted(_LATEX_SYMBOL_MAP.items(), key=lambda x: -len(x[0])):
        out = out.replace(latex_cmd, sym)
    out = out.replace(r"\{", "{").replace(r"\}", "}").replace(r"\\", " ")
    out = re.sub(r"\\([a-zA-Z]+)", r"\1", out)
    return re.sub(r"\s+", " ", out).strip()


def _clean_inline_markdown(text: str) -> str:
    """Converts inline bold/code/links/math into crisp readable text for PDF cells."""
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", text)
    t = re.sub(r"\$\$(.*?)\$\$", lambda m: _normalize_latex_to_unicode(m.group(1)), t)
    t = re.sub(r"\$([^$\n]+)\$", lambda m: _normalize_latex_to_unicode(m.group(1)), t)
    t = re.sub(r"\*\*(.*?)\*\*", r"\1", t)
    t = re.sub(r"__(.*?)__", r"\1", t)
    t = re.sub(r"`(.*?)`", r"\1", t)
    return t.strip()


def _summarize_mermaid_for_pdf(mermaid_lines: List[str]) -> List[str]:
    """Formats normalized Mermaid diagram source into readable steps for static A4 PDFs."""
    extracted = extract_and_normalize_mermaid("\n".join(mermaid_lines))
    source = extracted.get("mermaid_syntax") or "\n".join(mermaid_lines)
    summary: List[str] = []
    for raw in source.splitlines():
        line = raw.strip()
        if not line or line.startswith("%%") or line.startswith(("flowchart", "graph", "sequenceDiagram", "classDiagram", "stateDiagram", "erDiagram", "mindmap")):
            continue
        # Replace node bracket labels A[Step 1] --> B[Step 2] cleanly
        cleaned = re.sub(r"\b[A-Za-z0-9_]+\s*[\[\(\{]+\"?([^\"\]\)\}]+)\"?[\]\)\}]+", r"\1", line)
        cleaned = cleaned.replace("-->", " -> ").replace("->>", " -> ").replace("==>", " => ")
        cleaned = re.sub(r"\|([^|]+)\|", r"(\1)", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if cleaned:
            summary.append(cleaned)
    if extracted.get("extracted_caption"):
        summary.append(extracted["extracted_caption"])
    return summary[:15] if summary else ["Visual flow diagram (interactive SVG view available inside StudyOrbit AI)."]


def _sanitize_slug(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", (raw or "export").strip())
    return (cleaned.strip("_") or "study_export")[:48]


def _render_markdown_to_blocks(md: str) -> List[Tuple[str, Any]]:
    """Parses Markdown into structured A4 PDF blocks: headings, lists, tables, callouts, math, diagrams, code."""
    normalized_md = sanitize_markdown_mermaid_blocks(md or "")
    blocks: List[Tuple[str, Any]] = []
    lines = normalized_md.splitlines()
    i = 0
    in_code = False
    code_lang = ""
    code_buf: List[str] = []
    in_math = False
    math_buf: List[str] = []

    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()

        # Fenced code or Mermaid block
        if stripped.startswith("```"):
            if not in_code:
                in_code = True
                code_lang = stripped[3:].strip().lower()
                code_buf = []
            else:
                if code_lang == "mermaid":
                    blocks.append(("diagram", _summarize_mermaid_for_pdf(code_buf)))
                else:
                    blocks.append(("code_block", code_buf))
                in_code = False
                code_lang = ""
                code_buf = []
            i += 1
            continue

        if in_code:
            code_buf.append(raw.rstrip())
            i += 1
            continue

        # Multi-line display math $$ ... $$
        if stripped.startswith("$$") and (len(stripped) == 2 or not stripped.endswith("$$")):
            if not in_math:
                in_math = True
                math_buf = [stripped[2:].strip()] if len(stripped) > 2 else []
            else:
                blocks.append(("math", _normalize_latex_to_unicode(" ".join(math_buf))))
                in_math = False
                math_buf = []
            i += 1
            continue

        if in_math:
            if stripped.endswith("$$"):
                math_buf.append(stripped[:-2].strip())
                blocks.append(("math", _normalize_latex_to_unicode(" ".join(math_buf))))
                in_math = False
                math_buf = []
            else:
                math_buf.append(stripped)
            i += 1
            continue

        if stripped.startswith("$$") and stripped.endswith("$$") and len(stripped) > 4:
            blocks.append(("math", _normalize_latex_to_unicode(stripped[2:-2])))
            i += 1
            continue

        # Markdown GFM Table detection
        if stripped.startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?[\s:\-|]+\|\s*$", lines[i + 1]):
            table_rows: List[List[str]] = []
            header_cells = [_clean_inline_markdown(c) for c in stripped.strip("|").split("|")]
            table_rows.append(header_cells)
            i += 2  # skip header + separator line
            while i < len(lines) and lines[i].strip().startswith("|"):
                row_cells = [_clean_inline_markdown(c) for c in lines[i].strip().strip("|").split("|")]
                while len(row_cells) < len(header_cells):
                    row_cells.append("")
                table_rows.append(row_cells[: len(header_cells)])
                i += 1
            blocks.append(("table", table_rows))
            continue

        # Headings H1 - H4
        if stripped.startswith("# "):
            blocks.append(("h1", _clean_inline_markdown(stripped[2:])))
        elif stripped.startswith("## "):
            blocks.append(("h2", _clean_inline_markdown(stripped[3:])))
        elif stripped.startswith("### "):
            blocks.append(("h3", _clean_inline_markdown(stripped[4:])))
        elif stripped.startswith("#### "):
            blocks.append(("h4", _clean_inline_markdown(stripped[5:])))
        elif stripped in ("---", "***", "___"):
            blocks.append(("hr", ""))
        elif stripped.startswith("> "):
            quote_lines = [_clean_inline_markdown(stripped[2:])]
            while i + 1 < len(lines) and lines[i + 1].strip().startswith("> "):
                i += 1
                quote_lines.append(_clean_inline_markdown(lines[i].strip()[2:]))
            blocks.append(("callout", " ".join(quote_lines)))
        elif re.match(r"^\d+[.)]\s+", raw.lstrip()):
            indent = len(raw) - len(raw.lstrip())
            blocks.append(("numbered", (indent // 2, _clean_inline_markdown(raw.lstrip()))))
        elif raw.lstrip().startswith(("- ", "* ")):
            indent = len(raw) - len(raw.lstrip())
            blocks.append(("bullet", (indent // 2, _clean_inline_markdown(raw.lstrip()[2:]))))
        elif stripped:
            blocks.append(("text", _clean_inline_markdown(stripped)))
        else:
            blocks.append(("spacer", ""))
        i += 1

    if in_code and code_buf:
        blocks.append(("code_block", code_buf))
    if in_math and math_buf:
        blocks.append(("math", _normalize_latex_to_unicode(" ".join(math_buf))))
    return blocks


def _render_markdown_to_plain_sections(md: str) -> List[Tuple[str, str]]:
    """Backwards-compatible plain tuple summary helper."""
    out: List[Tuple[str, str]] = []
    for kind, val in _render_markdown_to_blocks(md):
        if kind in ("h1", "h2", "h3", "h4", "text", "math", "callout"):
            out.append((kind, str(val)))
        elif kind in ("bullet", "numbered"):
            out.append((kind, str(val[1])))
        elif kind == "spacer":
            out.append(("spacer", ""))
    return out


class StudyOrbitPDF(FPDF):
    def __init__(self, doc_title: str, unicode_font: Optional[str], bold_font: Optional[str] = None):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.doc_title = doc_title
        self.font_family_name = "helvetica"
        self.has_unicode = False
        self.has_bold_unicode = False

        if unicode_font:
            try:
                self.add_font("StudyUnicode", "", unicode_font)
                self.font_family_name = "StudyUnicode"
                self.has_unicode = True
                if bold_font:
                    try:
                        self.add_font("StudyUnicode", "B", bold_font)
                        self.has_bold_unicode = True
                    except Exception:
                        self.add_font("StudyUnicode", "B", unicode_font)
                        self.has_bold_unicode = True
                else:
                    self.add_font("StudyUnicode", "B", unicode_font)
                    self.has_bold_unicode = True
            except Exception as exc:
                logger.warning(f"Unicode font load fallback ({unicode_font}): {exc}")

        self.set_auto_page_break(auto=True, margin=18)
        self.set_margins(15, 19, 15)

    def _safe_txt(self, text: str) -> str:
        if self.has_unicode:
            return text
        return text.encode("latin-1", "replace").decode("latin-1")

    def _set_style(self, size: int, bold: bool = False) -> None:
        style = "B" if bold else ""
        self.set_font(self.font_family_name, style=style, size=size)

    def header(self) -> None:
        self._set_style(9, bold=True)
        self.set_text_color(79, 70, 229)
        self.cell(35, 6, "StudyOrbit AI", align="L")
        self._set_style(9, bold=False)
        self.set_text_color(100, 116, 139)
        self.cell(0, 6, self._safe_txt(f"|  {self.doc_title[:68]}"), align="L")
        self.ln(6)
        self.set_draw_color(226, 232, 240)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(4)

    def footer(self) -> None:
        self.set_y(-14)
        self.set_draw_color(226, 232, 240)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(1.5)
        self._set_style(8, bold=False)
        self.set_text_color(120, 128, 140)
        self.cell(
            0,
            6,
            self._safe_txt(f"StudyOrbit AI — Your Intelligent Learning Companion   |   Page {self.page_no()}"),
            align="C",
        )

    def render_markdown(self, md_body: str) -> None:
        blocks = _render_markdown_to_blocks(md_body)
        for kind, val in blocks:
            self.set_x(self.l_margin)
            if kind == "h1":
                self.ln(1)
                self.set_text_color(15, 23, 42)
                self._set_style(16, bold=True)
                self.multi_cell(self.epw, 8, self._safe_txt(str(val)))
                self.set_draw_color(99, 102, 241)
                self.line(self.l_margin, self.get_y() + 1, self.l_margin + 36, self.get_y() + 1)
                self.ln(4)
            elif kind == "h2":
                self.ln(2.5)
                self.set_text_color(67, 56, 202)
                self._set_style(13, bold=True)
                self.multi_cell(self.epw, 7, self._safe_txt(str(val)))
                self.ln(1.5)
            elif kind == "h3":
                self.ln(1.5)
                self.set_text_color(30, 41, 59)
                self._set_style(11, bold=True)
                self.multi_cell(self.epw, 6.5, self._safe_txt(str(val)))
                self.ln(1)
            elif kind == "h4":
                self.set_text_color(71, 85, 105)
                self._set_style(10, bold=True)
                self.multi_cell(self.epw, 6, self._safe_txt(str(val)))
                self.ln(0.5)
            elif kind == "hr":
                self.ln(2)
                self.set_draw_color(203, 213, 225)
                self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
                self.ln(3)
            elif kind == "callout":
                self.ln(1)
                self.set_fill_color(238, 242, 255)
                self.set_text_color(30, 41, 59)
                self._set_style(10, bold=False)
                self.multi_cell(self.epw, 6, self._safe_txt(f"Key Note: {val}"), fill=True, border="L")
                self.ln(2)
            elif kind == "math":
                self.ln(1)
                self.set_fill_color(248, 250, 252)
                self.set_text_color(15, 23, 42)
                self._set_style(11, bold=True)
                self.multi_cell(self.epw, 7, self._safe_txt(str(val)), align="C", fill=True, border=1)
                self.ln(2)
            elif kind == "diagram":
                self.ln(1.5)
                self.set_fill_color(241, 245, 249)
                self.set_text_color(51, 65, 85)
                self._set_style(10, bold=True)
                self.multi_cell(self.epw, 6, "Diagram Flow Summary", fill=True, border="LTR")
                self._set_style(9, bold=False)
                for step in val:
                    self.set_x(self.l_margin)
                    self.multi_cell(self.epw, 5.5, self._safe_txt(f"  • {step}"), fill=True, border="LR")
                self.set_x(self.l_margin)
                self.cell(self.epw, 1, "", border="LBR")
                self.ln(3)
            elif kind == "code_block":
                self.ln(1)
                self.set_fill_color(248, 250, 252)
                self.set_text_color(30, 64, 175)
                self._set_style(9, bold=False)
                for cl in val:
                    self.set_x(self.l_margin)
                    self.multi_cell(self.epw, 5, self._safe_txt("  " + cl), fill=True)
                self.ln(2)
            elif kind == "table" and val:
                self.ln(1.5)
                self.set_text_color(30, 41, 59)
                self._set_style(9, bold=False)
                try:
                    with self.table(
                        borders_layout="ALL",
                        cell_fill_color=(248, 250, 252),
                        cell_fill_mode="ROWS",
                        line_height=5.5,
                        padding=2,
                        text_align="LEFT",
                        width=self.epw,
                    ) as tbl:
                        for r_idx, row_vals in enumerate(val):
                            row_obj = tbl.row()
                            if r_idx == 0:
                                self._set_style(9, bold=True)
                            else:
                                self._set_style(9, bold=False)
                            for cell_txt in row_vals:
                                row_obj.cell(self._safe_txt(str(cell_txt)))
                except Exception:
                    for row_vals in val:
                        self.set_x(self.l_margin)
                        self.multi_cell(self.epw, 5.5, self._safe_txt(" | ".join(row_vals)))
                self.ln(2.5)
            elif kind == "bullet":
                depth, item_txt = val
                indent_mm = 4 + min(depth, 3) * 4
                self.set_x(self.l_margin + indent_mm)
                self.set_text_color(30, 41, 59)
                self._set_style(10, bold=False)
                self.multi_cell(self.epw - indent_mm, 5.8, self._safe_txt(f"• {item_txt}"))
            elif kind == "numbered":
                depth, item_txt = val
                indent_mm = 4 + min(depth, 3) * 4
                self.set_x(self.l_margin + indent_mm)
                self.set_text_color(30, 41, 59)
                self._set_style(10, bold=False)
                self.multi_cell(self.epw - indent_mm, 5.8, self._safe_txt(item_txt))
            elif kind == "spacer":
                self.ln(2)
            else:
                self.set_text_color(30, 41, 59)
                self._set_style(10, bold=False)
                self.multi_cell(self.epw, 6, self._safe_txt(str(val)))
                self.ln(1)


class ExportService:
    """Handles PDF and Markdown export creation, DB persistence, and ownership-verified retrieval."""

    def _load_source_content(
        self, db: Session, user_id: int, source_type: str, source_id: int
    ) -> Tuple[str, str, str]:
        """Returns (title, markdown_body, language) strictly for a student-owned source."""
        if source_type == "note":
            note = db.execute(
                select(AcademicNote).where(AcademicNote.id == source_id, AcademicNote.user_id == user_id)
            ).scalar_one_or_none()
            if not note:
                raise AppException("Academic note not found.", status_code=404, code="NOTE_NOT_FOUND")
            footer = ""
            if note.source_references:
                refs = "\n".join(
                    f"- {r.get('document_title')} (Page {r.get('page_number')})"
                    for r in note.source_references
                )
                footer = f"\n\n## Verified References\n{refs}"
            return note.title, f"# {note.title}\n\n{note.content_markdown}{footer}", note.language or "en"

        if source_type == "flashcard_deck":
            deck = db.execute(
                select(FlashcardDeck)
                .where(FlashcardDeck.id == source_id, FlashcardDeck.user_id == user_id)
                .options(selectinload(FlashcardDeck.cards))
            ).scalar_one_or_none()
            if not deck:
                raise AppException("Flashcard deck not found.", status_code=404, code="DECK_NOT_FOUND")
            lines = [f"# Flashcard Deck: {deck.title}\n"]
            for idx, c in enumerate(deck.cards, start=1):
                lines.append(f"## Card {idx} ({c.card_type})\n**Q:** {c.front_text}\n\n**A:** {c.back_text}\n")
            return deck.title, "\n".join(lines), "en"

        if source_type == "conversation":
            conv = db.execute(
                select(TutorConversation)
                .where(TutorConversation.id == source_id, TutorConversation.user_id == user_id)
                .options(selectinload(TutorConversation.messages))
            ).scalar_one_or_none()
            if not conv:
                raise AppException("Conversation not found.", status_code=404, code="CONVERSATION_NOT_FOUND")
            lines = [f"# AI Tutor Session: {conv.title}\n"]
            for m in conv.messages:
                speaker = "Student" if m.role == "user" else "StudyOrbit AI Tutor"
                lines.append(f"## {speaker}\n{m.content}\n")
            return conv.title, "\n".join(lines), conv.preferred_language or "en"

        if source_type == "practice_questions":
            pset = db.execute(
                select(PracticeQuestionSet).where(
                    PracticeQuestionSet.id == source_id, PracticeQuestionSet.user_id == user_id
                )
            ).scalar_one_or_none()
            if not pset:
                raise AppException("Practice question set not found.", status_code=404, code="PRACTICE_SET_NOT_FOUND")
            lines = [f"# {pset.title}\n", "_AI practice items for study reinforcement._\n"]
            for idx, q in enumerate(pset.questions, start=1):
                lines.append(
                    f"## Q{idx}. {q.get('question', '')}\n"
                    f"- Type: {q.get('question_type')} | Suggested Marks: {q.get('suggested_marks')}\n"
                    f"- Source: {q.get('source_classification')}\n"
                    f"- Outline: {q.get('model_answer_outline', '')}\n"
                )
            return pset.title, "\n".join(lines), "en"

        if source_type == "assessment_question_paper":
            assess = db.execute(
                select(Assessment)
                .where(Assessment.id == source_id, Assessment.user_id == user_id)
                .options(selectinload(Assessment.sections), selectinload(Assessment.questions))
            ).scalar_one_or_none()
            if not assess:
                raise AppException("Assessment not found.", status_code=404, code="ASSESSMENT_NOT_FOUND")
            lines = [
                f"# {assess.title}",
                f"**Mode:** {assess.mode.replace('_', ' ').title()} | **Total Marks:** {assess.total_marks} | "
                f"**Duration:** {assess.time_limit_minutes or 'Untimed'} min | **Language:** {assess.language}\n",
            ]
            if assess.instructions:
                lines.append(f"## Examination Instructions\n{assess.instructions}\n")
            lines.append("_Note: AI-generated study assessment paper; verify against official university examination schedules._\n")

            sections_by_id = {s.id: s for s in assess.sections}
            current_sec = None
            for q in sorted(assess.questions, key=lambda x: x.order_index):
                if q.section_id and q.section_id != current_sec and q.section_id in sections_by_id:
                    sec = sections_by_id[q.section_id]
                    current_sec = sec.id
                    lines.append(
                        f"\n## {sec.section_label}: {sec.title} "
                        f"(Attempt {sec.required_count} of {sec.question_count} | {sec.marks_per_question} marks each)"
                    )
                lines.append(f"\n### Q{q.order_index + 1}. ({q.question_type.replace('_', ' ')}, {q.max_marks} marks)\n{q.prompt_text}")
                if q.code_snippet:
                    lines.append(f"```\n{q.code_snippet}\n```")
                if q.question_type in ("mcq", "multi_select", "true_false") and isinstance(q.options_json, list):
                    for idx_o, opt in enumerate(q.options_json):
                        lbl = chr(65 + idx_o) if idx_o < 26 else str(idx_o + 1)
                        lines.append(f"- {lbl}. {opt}")
                elif q.question_type == "match_following" and isinstance(q.options_json, list):
                    for p in q.options_json:
                        if isinstance(p, dict):
                            lines.append(f"- {p.get('left')}  -->  [   ]")
            return f"{assess.title} (Question Paper)", "\n".join(lines), assess.language or "en"

        if source_type == "assessment_answer_key":
            assess = db.execute(
                select(Assessment)
                .where(Assessment.id == source_id, Assessment.user_id == user_id)
                .options(selectinload(Assessment.questions))
            ).scalar_one_or_none()
            if not assess:
                raise AppException("Assessment not found.", status_code=404, code="ASSESSMENT_NOT_FOUND")
            active_attempt = db.execute(
                select(AssessmentAttempt).where(
                    AssessmentAttempt.assessment_id == assess.id,
                    AssessmentAttempt.user_id == user_id,
                    AssessmentAttempt.status == "in_progress",
                )
            ).scalar_one_or_none()
            if active_attempt and assess.mode == "mock_exam":
                raise AppException(
                    "Answer key cannot be exported while a timed mock examination attempt is in progress.",
                    status_code=403,
                    code="ANSWER_KEY_PROTECTED",
                )
            lines = [f"# Answer Key & Explanations: {assess.title}\n"]
            for q in sorted(assess.questions, key=lambda x: x.order_index):
                ans_repr = ""
                ca = q.correct_answer_json or {}
                if isinstance(ca, dict):
                    ans_repr = str(
                        ca.get("correct_text")
                        or ca.get("model_answer")
                        or ca.get("correct_texts")
                        or ca.get("pairs")
                        or ca.get("expected_value")
                        or ca
                    )
                else:
                    ans_repr = str(ca)
                lines.append(
                    f"## Q{q.order_index + 1}. ({q.max_marks} marks)\n"
                    f"**Question:** {q.prompt_text}\n"
                    f"**Answer:** {ans_repr}\n"
                    f"**Explanation:** {q.answer_explanation}\n"
                )
            return f"{assess.title} (Answer Key)", "\n".join(lines), assess.language or "en"

        if source_type == "assessment_report":
            attempt = db.execute(
                select(AssessmentAttempt)
                .where(AssessmentAttempt.id == source_id, AssessmentAttempt.user_id == user_id)
                .options(selectinload(AssessmentAttempt.assessment), selectinload(AssessmentAttempt.answers))
            ).scalar_one_or_none()
            if not attempt:
                raise AppException("Assessment attempt not found.", status_code=404, code="ATTEMPT_NOT_FOUND")
            if attempt.status == "in_progress":
                raise AppException(
                    "Assessment report is only available after submission.",
                    status_code=403,
                    code="ATTEMPT_NOT_SUBMITTED",
                )
            assess = attempt.assessment
            q_map = {q.id: q for q in db.execute(select(AssessmentQuestion).where(AssessmentQuestion.assessment_id == assess.id)).scalars().all()}
            pct = round((attempt.obtained_marks / attempt.total_max_marks) * 100.0, 1) if attempt.total_max_marks else 0.0
            lines = [
                f"# Assessment Performance Report: {assess.title}",
                f"**Status:** {attempt.status.title()} | **Score:** {attempt.obtained_marks} / {attempt.total_max_marks} ({pct}%)",
                f"**Objective Marks:** {attempt.objective_marks} | **AI-Estimated Subjective Marks:** {attempt.ai_estimated_subjective_marks}",
                f"**Correct:** {attempt.correct_count} | **Incorrect:** {attempt.incorrect_count} | **Unanswered:** {attempt.unanswered_count}\n",
                "_Disclaimer: Subjective evaluations are AI-estimated practice scores, not official university grades._\n",
            ]
            for ans in attempt.answers:
                q = q_map.get(ans.question_id)
                if not q:
                    continue
                fb = ans.evaluation_feedback_json or {}
                lines.append(
                    f"## Q{q.order_index + 1}. {q.prompt_text}\n"
                    f"- **Marks:** {ans.awarded_marks} / {ans.max_marks} ({ans.scoring_status})\n"
                    f"- **Explanation:** {q.answer_explanation}\n"
                )
                if fb.get("improvement_suggestions"):
                    lines.append(f"- **Improvement Tips:** {'; '.join(fb['improvement_suggestions'])}\n")
            return f"Report: {assess.title}", "\n".join(lines), assess.language or "en"

        if source_type in ("viva_sheet", "viva_report"):
            viva = db.execute(
                select(VivaSession)
                .where(VivaSession.id == source_id, VivaSession.user_id == user_id)
                .options(selectinload(VivaSession.turns))
            ).scalar_one_or_none()
            if not viva:
                raise AppException("Viva session not found.", status_code=404, code="VIVA_NOT_FOUND")
            if source_type == "viva_report" and viva.status == "in_progress":
                raise AppException("Complete the viva session before exporting the performance report.", status_code=403, code="VIVA_IN_PROGRESS")
            lines = [
                f"# AI Viva {'Performance Report' if source_type == 'viva_report' else 'Question Sheet'}: {viva.title}",
                f"**Mode:** {viva.viva_mode} | **Examiner Style:** {viva.examiner_style} | **Language:** {viva.language}",
            ]
            if source_type == "viva_report":
                lines.append(
                    f"**AI-Estimated Practice Score:** {viva.overall_ai_estimated_score} / {viva.max_score}\n"
                )
            for t in viva.turns:
                lines.append(f"\n## Question {t.turn_number} ({t.question_focus})\n{t.question_text}")
                if source_type == "viva_report":
                    lines.append(f"**Your Response:** {t.student_answer_text or ('Skipped' if t.is_skipped else 'No response')}")
                    lines.append(f"**AI-Estimated Marks:** {t.ai_estimated_marks} / {t.max_marks}")
                    ev = t.evaluation_json or {}
                    if ev.get("feedback"):
                        lines.append(f"**Examiner Feedback:** {ev['feedback']}")
                    if ev.get("model_answer"):
                        lines.append(f"**Model Answer:** {ev['model_answer']}")
            return viva.title, "\n".join(lines), viva.language or "en"

        raise AppException("Unsupported export source_type.", status_code=400, code="INVALID_EXPORT_SOURCE")

    def create_markdown_pdf_export(
        self,
        db: Session,
        user_id: int,
        source_type: str,
        source_id: int,
        title: str,
        md_body: str,
        language: str = "en",
    ) -> AcademicExportRecord:
        """Creates and records a branded A4 PDF export directly from validated Markdown."""
        user_dir = (EXPORT_BASE_DIR / f"user_{user_id}").resolve()
        if not str(user_dir).startswith(str(EXPORT_BASE_DIR)):
            raise AppException("Invalid export target directory.", status_code=400, code="INVALID_EXPORT_PATH")
        user_dir.mkdir(parents=True, exist_ok=True)

        safe_name = f"{_sanitize_slug(title)}_{uuid.uuid4().hex[:8]}.pdf"
        target_path = (user_dir / safe_name).resolve()
        if not str(target_path).startswith(str(user_dir)):
            raise AppException("Invalid export path.", status_code=400, code="INVALID_EXPORT_PATH")

        font_path, bold_font_path = _find_unicode_font_paths()
        pdf = StudyOrbitPDF(doc_title=title, unicode_font=font_path, bold_font=bold_font_path)
        pdf.add_page()
        pdf.render_markdown(md_body)
        pdf.output(str(target_path))

        f_size = target_path.stat().st_size
        rec = AcademicExportRecord(
            user_id=user_id,
            source_type=source_type,
            source_id=source_id,
            export_format="pdf",
            filename=safe_name,
            stored_path=str(target_path),
            file_size_bytes=f_size,
            language=language or "en",
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return rec

    def create_export(
        self, db: Session, user_id: int, source_type: str, source_id: int, export_format: str = "pdf"
    ) -> AcademicExportRecord:
        title, md_body, lang = self._load_source_content(db, user_id, source_type, source_id)
        user_dir = (EXPORT_BASE_DIR / f"user_{user_id}").resolve()
        if not str(user_dir).startswith(str(EXPORT_BASE_DIR)):
            raise AppException("Invalid export target directory.", status_code=400, code="INVALID_EXPORT_PATH")
        user_dir.mkdir(parents=True, exist_ok=True)

        ext = "pdf" if export_format == "pdf" else "md"
        safe_name = f"{_sanitize_slug(title)}_{uuid.uuid4().hex[:8]}.{ext}"
        target_path = (user_dir / safe_name).resolve()
        if not str(target_path).startswith(str(user_dir)):
            raise AppException("Invalid export path.", status_code=400, code="INVALID_EXPORT_PATH")

        if ext == "md":
            target_path.write_text(md_body, encoding="utf-8")
        else:
            font_path, bold_font_path = _find_unicode_font_paths()
            pdf = StudyOrbitPDF(doc_title=title, unicode_font=font_path, bold_font=bold_font_path)
            pdf.add_page()
            pdf.render_markdown(md_body)
            pdf.output(str(target_path))

        f_size = target_path.stat().st_size
        rec = AcademicExportRecord(
            user_id=user_id,
            source_type=source_type,
            source_id=source_id,
            export_format=ext,
            filename=safe_name,
            stored_path=str(target_path),
            file_size_bytes=f_size,
            language=lang,
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return rec

    def get_owned_export_file(self, db: Session, user_id: int, export_id: int) -> Tuple[AcademicExportRecord, Path]:
        rec = db.execute(
            select(AcademicExportRecord).where(
                AcademicExportRecord.id == export_id,
                AcademicExportRecord.user_id == user_id,
            )
        ).scalar_one_or_none()
        if not rec:
            raise AppException("Export record not found.", status_code=404, code="EXPORT_NOT_FOUND")

        resolved = Path(rec.stored_path).resolve()
        expected_dir = (EXPORT_BASE_DIR / f"user_{user_id}").resolve()
        if not str(resolved).startswith(str(expected_dir)) or not resolved.is_file():
            raise AppException("Export file is missing or unauthorized.", status_code=404, code="EXPORT_FILE_MISSING")

        return rec, resolved


export_service = ExportService()
