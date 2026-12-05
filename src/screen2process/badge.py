"""shields.io static badge: 'as-is process | 34 steps · 67% automatable'."""

from __future__ import annotations

from urllib.parse import quote

from .models import Report


def color_for(report: Report) -> str:
    share = report.automatable_share
    if share >= 0.5:
        return "EA580C"  # grease-pencil orange: lots to take over
    if share >= 0.25:
        return "F59E0B"
    return "1F9D55"


def message(report: Report) -> str:
    return f"{len(report.steps)} steps · {round(report.automatable_share * 100)}% automatable"


def _esc(part: str) -> str:
    return quote(part.replace("-", "--").replace("_", "__"), safe="")


def badge_url(report: Report) -> str:
    return (f"https://img.shields.io/badge/{_esc('as-is process')}-{_esc(message(report))}-"
            f"{color_for(report)}")


def badge_markdown(report: Report, link: str = "") -> str:
    img = f"![as-is process: {message(report)}]({badge_url(report)})"
    return f"[{img}]({link})" if link else img
