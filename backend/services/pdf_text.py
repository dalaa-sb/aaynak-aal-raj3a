"""
Text for PDF reports, including Arabic.

The built-in PDF fonts have no Arabic letters, and ReportLab draws text strictly
left to right. So Arabic is joined into its connected letter forms, wrapped into
lines, put in display order line by line, and drawn with its own font.
"""
import re
from pathlib import Path
from xml.sax.saxutils import escape

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph

ARABIC_FONT = "IBMPlexSansArabic"
_FONT_FILE = Path(__file__).resolve().parent.parent / "assets" / "fonts" / "IBMPlexSansArabic-Regular.ttf"
pdfmetrics.registerFont(TTFont(ARABIC_FONT, str(_FONT_FILE)))

# Arabic letters, including the connected forms made by the reshaper
_ARABIC = re.compile(r"[\u0600-\u06ff\ufb50-\ufdff\ufe70-\ufeff]+")
_FIRST_LETTER = re.compile(r"[^\W\d_]")


def _drawable(text: str) -> str:
    """Drop characters that neither font can draw, such as emoji."""
    kept = "".join(c for c in text if _ARABIC.match(c) or c.encode("cp1252", "ignore"))
    return " ".join(kept.split())


def _runs(text: str, font: str):
    """Split text into (font, piece) pairs."""
    position = 0
    for match in _ARABIC.finditer(text):
        if match.start() > position:
            yield font, text[position:match.start()]
        yield ARABIC_FONT, match.group()
        position = match.end()
    if position < len(text):
        yield font, text[position:]


def _width(text: str, font: str, size: float) -> float:
    return sum(pdfmetrics.stringWidth(piece, run_font, size) for run_font, piece in _runs(text, font))


def _wrap(text: str, font: str, size: float, max_width: float) -> list[str]:
    lines, line = [], ""
    for word in text.split():
        candidate = f"{line} {word}".strip()
        if _width(candidate, font, size) <= max_width:
            line = candidate
            continue
        if line:
            lines.append(line)
        while _width(word, font, size) > max_width:  # one word wider than the line
            cut = len(word) - 1
            while cut > 1 and _width(word[:cut], font, size) > max_width:
                cut -= 1
            lines.append(word[:cut])
            word = word[cut:]
        line = word
    return lines + [line] if line else lines


def _line_layout(text: str, font: str, size: float, max_width: float) -> tuple[list[str], bool]:
    """Return the lines in display order, and whether the text reads right to left."""
    first = _FIRST_LETTER.search(text)
    rtl = bool(first and _ARABIC.match(first.group()))
    lines = _wrap(arabic_reshaper.reshape(text), font, size, max_width)
    return [get_display(line, base_dir="R" if rtl else "L") for line in lines], rtl


def paragraph(text, style: ParagraphStyle, width: float) -> Paragraph:
    """A Paragraph of plain text (never markup) that may contain Arabic."""
    text = _drawable(str(text))
    if not _ARABIC.search(text):
        return Paragraph(escape(text), style)

    lines, rtl = _line_layout(text, style.fontName, style.fontSize, width)
    markup = "<br/>".join(
        "".join(
            f'<font name="{ARABIC_FONT}">{escape(piece)}</font>' if font == ARABIC_FONT else escape(piece)
            for font, piece in _runs(line, style.fontName)
        )
        for line in lines
    )
    return Paragraph(markup, ParagraphStyle(
        f"{style.name}-arabic", parent=style, alignment=TA_RIGHT if rtl else TA_LEFT,
    ))


def draw_line(canvas, x: float, y: float, text: str, font: str, size: float):
    """Draw one line on the canvas, for headers and footers."""
    lines, _ = _line_layout(_drawable(text), font, size, float("inf"))
    for run_font, piece in _runs(lines[0], font):
        canvas.setFont(run_font, size)
        canvas.drawString(x, y, piece)
        x += pdfmetrics.stringWidth(piece, run_font, size)
