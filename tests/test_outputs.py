import json
import re

import pytest

from screen2process.report import FORMATS, render
from screen2process.report.card import pick_frames, render_card
from screen2process.report.common import (
    fit_headline,
    grease_loop,
    strips,
    truncate,
    wrap,
)
from screen2process.report.html import CSP
from screen2process.sop import render_sop

from helpers import EXAMPLES, ev, example_report, report_of

EVIL = "<script>alert(1)</script>"


def evil_report():
    return report_of([ev(0, EVIL, "copy", window=EVIL, target=EVIL, text="12345678" + EVIL),
                      ev(3, "B|x", "paste", target=EVIL, text="12345678" + EVIL)],
                     process=EVIL)


@pytest.mark.parametrize("fmt", FORMATS)
def test_every_format_renders(fmt):
    out = render(example_report(), fmt)
    assert out.strip()


def test_html_has_csp_no_script_and_fonts():
    html = render(example_report(), "html")
    assert CSP in html and "<script" not in html
    assert "data:font/woff2;base64," in html
    assert "Part of the PM tools family" in html
    assert "github.com/yashkkapilesh/screen2process" in html


def test_html_and_svg_escape_input():
    rep = evil_report()
    for fmt in ("html", "svg"):
        out = render(rep, fmt)
        assert "<script>alert" not in out
        assert "&lt;script&gt;" in out


def test_markdown_escapes_pipes_and_tags():
    md = render(evil_report(), "md")
    assert "<script>" not in md
    assert "B\\|x" in md


def test_card_is_full_size_and_self_contained():
    svg = render_card(example_report())
    assert svg.startswith('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" '
                          'viewBox="0 0 1200 630"')
    assert "http://" not in svg.replace("http://www.w3.org/2000/svg", "")
    assert "<image" not in svg and "href=" not in svg


def test_card_picks_marked_frames():
    rep = example_report()
    frames = pick_frames(rep)
    assert len(frames) == 6
    assert frames[0].index == 4  # the copy-paste ping-pong


def test_card_headline_fits_long_titles():
    rep = example_report()
    rep.title = "word " * 60
    svg = render_card(rep)
    lines = re.findall(r'<tspan x="64" y="\d+">([^<]*)</tspan>', svg)
    assert 1 <= len(lines) <= 2 and lines[-1].endswith("…")


def test_text_fitting_helpers():
    assert truncate("abcdef", 4) == "abc…"
    assert truncate("  a   b ", 10) == "a b"
    assert wrap("one two three four", 9, 2) == ["one two", "three fo…"]
    size, lines = fit_headline("short title", 1000, (60, 40), 2)
    assert size == 60 and lines == ["short title"]


def test_grease_loop_is_deterministic():
    assert grease_loop(50, 50, 40, 30, seed=3) == grease_loop(50, 50, 40, 30, seed=3)
    assert grease_loop(50, 50, 40, 30, seed=3) != grease_loop(50, 50, 40, 30, seed=4)


def test_strips_follow_loop_passes():
    caps = [(c, len(s)) for c, s in strips(example_report())]
    assert caps == [("Before the loop", 2), ("Pass 1 of 3", 10), ("Pass 2 of 3", 10),
                    ("Pass 3 of 3", 10), ("After the loop", 2)]


def test_text_fits_80_columns():
    out = render(example_report(), "text")
    assert max(len(line) for line in out.splitlines()) <= 80
    assert "\033[" not in out


def test_text_color():
    assert "\033[1m" in render(example_report(), "text", color=True)


def test_json_round_trip():
    d = json.loads(render(example_report(), "json"))
    assert d["summary"]["steps"] == 34
    assert d["process"]["nodes"][0]["kind"] == "start"
    assert d["candidates"][0]["rank"] == 1


def test_sop_numbers_and_repeat():
    sop = render_sop(example_report())
    assert "# SOP: Vendor invoice entry" in sop
    assert "Repeat steps 3 to 12 for each remaining item" in sop
    assert "Handoff: AP clerk passes the work to **Approver**" in sop


def test_badge():
    b = render(example_report(), "badge")
    assert b.startswith("![as-is process: 34 steps") and "img.shields.io" in b


def test_committed_examples_are_up_to_date():
    rep = example_report()
    for fmt, name in (("json", "process.json"), ("md", "process.md"), ("bpmn", "process.bpmn")):
        assert (EXAMPLES / "output" / name).read_text(encoding="utf-8") == render(rep, fmt), name
