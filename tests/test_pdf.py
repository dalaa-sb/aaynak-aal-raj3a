"""Tests that Arabic and long text come out right in PDF reports."""
import pytest

from backend.services.pdf_generator import TEXT_WIDTH, _styles, render_report_pdf
from backend.services.pdf_text import ARABIC_FONT, _line_layout, _width, paragraph

ACTIVITY = "حقيبة متروكة بدون مالك"


def report(**alert):
    item = {"created_at": "2026-01-01T10:00:00", "severity": "high", "zone": "check_in_a",
            "alert_type": "suspicious_activity", "message": ACTIVITY, **alert}
    return {"title": "Daily", "report_type": "daily", "summary": f'Most frequent: "{ACTIVITY}".',
            "sections": [{"heading": "Alerts", "data": {"type": "alert_list", "items": [item]}}]}


def test_arabic_font_is_embedded():
    assert ARABIC_FONT.encode() in render_report_pdf(report())


def test_arabic_is_joined_and_reversed_for_display():
    lines, rtl = _line_layout("باب", "Helvetica", 10, 500)
    assert rtl
    assert lines == ["\ufe8f\ufe8e\ufe91"]  # final beh, final alef, initial beh


@pytest.mark.parametrize("text", [f"{ACTIVITY} " * 12, "A" * 300, f"{ACTIVITY} — gate 12 " * 8])
def test_long_text_wraps_inside_its_column(text):
    lines, _ = _line_layout(text, "Helvetica", 8.5, 120)
    assert len(lines) > 1
    assert all(_width(line, "Helvetica", 8.5) <= 120 for line in lines)


@pytest.mark.parametrize("message", ["", "🚨", "🚨 " + "x" * 500, ACTIVITY * 20])
def test_unusual_messages_still_make_a_pdf(message):
    assert render_report_pdf(report(message=message)).startswith(b"%PDF")


def test_a_table_longer_than_a_page_still_makes_a_pdf():
    long_report = report()
    long_report["sections"][0]["data"]["items"] *= 120
    assert render_report_pdf(long_report).startswith(b"%PDF")


def test_wrapped_lines_are_not_wrapped_again():
    long_text = paragraph(f"The most frequent activity was {ACTIVITY}. " * 8, _styles()["summary"], TEXT_WIDTH)
    planned = long_text.text.count("<br/>") + 1
    long_text.wrap(TEXT_WIDTH, 1000)
    assert len(long_text.blPara.lines) == planned
