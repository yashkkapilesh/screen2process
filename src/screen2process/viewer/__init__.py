"""The offline web viewer: one self-contained HTML file that draws a ``process.json``.

The bundled example's JSON, the fonts, the CSS and ``app.js`` are inlined so the file works
from ``file://`` with no network and a strict CSP. The page builds everything with
``textContent`` and ``createElementNS``, never ``innerHTML``.
"""

from __future__ import annotations

from importlib import resources

from ..report.common import font_face_css


def _read(*parts: str) -> str:
    return resources.files("screen2process").joinpath(*parts).read_text(encoding="utf-8")


def _script_safe(text: str) -> str:
    return text.replace("</", "<\\/")


def example_json() -> str:
    from ..engine import analyze
    from ..load import parse_text
    from ..report.jsonout import render_json

    log = parse_text(_read("demo", "invoice-entry.json"), "invoice-entry.json")
    return render_json(analyze(log))


def build_viewer() -> str:
    html = _read("viewer", "index.html")
    parts = {
        "/*FONTS*/": font_face_css(mono=True),
        "/*STYLE*/": _read("viewer", "style.css"),
        "/*EXAMPLE*/": "window.S2P_EXAMPLE = " + _script_safe(example_json().strip()) + ";",
        "/*APP*/": _script_safe(_read("viewer", "app.js")),
    }
    for marker, content in parts.items():
        html = html.replace(marker, content, 1)
    return html
