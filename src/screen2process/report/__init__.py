"""Renderers. ``render(report, fmt)`` returns the text of one output format."""

from __future__ import annotations

from ..models import Report

FORMATS = ("text", "md", "json", "html", "svg", "bpmn", "sop", "badge")


def render(report: Report, fmt: str, color: bool = False, lanes: str = "system") -> str:
    if fmt == "text":
        from .text import render_text

        return render_text(report, color=color)
    if fmt == "md":
        from .markdown import render_md

        return render_md(report)
    if fmt == "json":
        from .jsonout import render_json

        return render_json(report)
    if fmt == "html":
        from .html import render_html

        return render_html(report)
    if fmt == "svg":
        from .card import render_card

        return render_card(report)
    if fmt == "bpmn":
        from ..bpmn import render_bpmn

        return render_bpmn(report, lanes)
    if fmt == "sop":
        from ..sop import render_sop

        return render_sop(report)
    if fmt == "badge":
        from ..badge import badge_markdown

        return badge_markdown(report) + "\n"
    raise ValueError(f"unknown format: {fmt}")
