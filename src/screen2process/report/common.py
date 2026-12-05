"""Shared design tokens, fonts, text fitting and frame notes for every renderer."""

from __future__ import annotations

import base64
from functools import lru_cache
from importlib import resources

from ..engine import KIND_NAMES, fmt_dur, timecode
from ..models import Report, Step

TOOL = "screen2process"
REPO = "github.com/yashkkapilesh/screen2process"

# Signature: a film contact sheet marked up in grease pencil, on a grease-pencil orange field.
ORANGE = "#EA580C"
ORANGE_DEEP = "#C2410C"  # orange for small text on white (AA)
FIELD_INK = "#111111"
FIELD_INK_2 = "#3B1A06"  # secondary text on the orange field (AA)
FILM = "#151311"  # film base
FILM_EDGE = "#E8A33D"  # edge print (timecodes, frame numbers)
SCREEN = "#F3EFE8"  # the frame's picture area
SCREEN_INK = "#1D1B19"
SCREEN_INK_2 = "#5C564E"
INK = "#111111"
INK_2 = "#555555"
RULE = "#E4E4E4"

SANS = ('"Schibsted Grotesk", ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, '
        'sans-serif')
MONO = '"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace'

# Average advance widths in em, used to fit text without a layout engine.
SANS_EM = {400: 0.50, 500: 0.52, 600: 0.54, 700: 0.55, 800: 0.56, 900: 0.58}
MONO_EM = 0.6

__all__ = ["KIND_NAMES", "fmt_dur", "timecode"]


def pct(x: float) -> str:
    return f"{round(x * 100)}%"


def plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def figures(report: Report) -> list[tuple[str, str]]:
    """The key figures shown on every surface: (value, sentence-case label)."""
    n_sys = len([s for s in report.systems if s.steps])
    return [
        (fmt_dur(report.duration), "recording length"),
        (str(len(report.steps)), f"steps across {plural(n_sys, 'system', 'systems')}"),
        (str(report.handoffs), "handoffs between apps"),
        (fmt_dur(report.waiting), f"waiting, {pct(report.wait_share)} of the run"),
        (pct(report.automatable_share), "a script could take over"),
    ]


def process_name(report: Report) -> str:
    return (report.settings.get("process") or report.log.recording.title
            or report.log.recording.source or "As-is process")


# --------------------------------------------------------------------------- frame notes


def frame_notes(report: Report) -> dict[int, tuple[bool, str]]:
    """Grease-pencil marks per step index: (circled, short note). Circled frames belong to
    the top automation candidates; the note says what the editor would scribble."""
    notes: dict[int, tuple[bool, str]] = {}
    top = [c for c in report.candidates if c.kind in ("bridge", "rekey")][:3]
    circled = {i for c in top for i in c.steps}
    for tr in report.transfers:
        if tr.method == "clipboard":
            notes.setdefault(tr.from_step, (tr.from_step in circled, f"to {tr.to_app}"))
            notes[tr.to_step] = (tr.to_step in circled, f"from {tr.from_app}")
        else:
            notes[tr.to_step] = (tr.to_step in circled, f"retyped from {tr.from_app}")
    for st in report.steps:
        if st.wait_after and st.index not in notes:
            notes[st.index] = (False, f"then wait {fmt_dur(st.wait_after)}")
    return notes


def strips(report: Report, per_row: int = 10) -> list[tuple[str, list[Step]]]:
    """Cut the steps into film strips like a contact sheet: one strip per loop pass when the
    pass fits, otherwise rows of ``per_row``. Returns (strip caption, steps)."""
    out: list[tuple[str, list[Step]]] = []
    loops = {lp.id: lp for lp in report.loops}
    buf: list[Step] = []
    cap = ""

    def flush() -> None:
        nonlocal buf
        for i in range(0, len(buf), per_row):
            out.append((cap if i == 0 else "", buf[i:i + per_row]))
        buf = []

    current: tuple[int, int] | None = None
    for st in report.steps:
        key = (st.loop, st.iteration)
        if key != current:
            flush()
            current = key
            lp = loops.get(st.loop)
            if lp:
                cap = f"Pass {st.iteration} of {lp.iterations}"
            else:
                cap = "Before the loop" if any(lp.first_step > st.index
                                               for lp in report.loops) else \
                    ("After the loop" if report.loops else "")
        buf.append(st)
    flush()
    return out


# --------------------------------------------------------------------------- text fitting


def truncate(text: str, max_chars: int) -> str:
    """Collapse whitespace and cut to ``max_chars`` with an ellipsis."""
    text = " ".join(str(text).split())
    if max_chars <= 0:
        return ""
    if len(text) <= max_chars:
        return text
    if max_chars == 1:
        return "…"
    return text[: max_chars - 1].rstrip() + "…"


def text_width(text: str, size: float, weight: int = 400, mono: bool = False) -> float:
    em = MONO_EM if mono else SANS_EM.get(weight, 0.55)
    return len(text) * size * em


def chars_for(width: float, size: float, weight: int = 400, mono: bool = False) -> int:
    em = MONO_EM if mono else SANS_EM.get(weight, 0.55)
    return max(1, int(width // (size * em)))


def wrap(text: str, max_chars: int, max_lines: int) -> list[str]:
    """Greedy word wrap into at most ``max_lines`` lines; overflow ends in an ellipsis."""
    lines: list[str] = []
    cur = ""
    for word in str(text).split():
        cand = f"{cur} {word}" if cur else word
        if len(cand) <= max_chars:
            cur = cand
            continue
        if cur:
            lines.append(cur)
        cur = word if len(word) <= max_chars else truncate(word, max_chars)
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = [*lines[: max_lines - 1], truncate(" ".join(lines[max_lines - 1:]), max_chars)]
    return lines or [""]


def fit_headline(text: str, width: float, sizes: tuple[int, ...], max_lines: int,
                 weight: int = 800) -> tuple[int, list[str]]:
    """Largest size at which ``text`` fits in ``max_lines`` lines of ``width`` px; else the
    smallest size with the last line ellipsized."""
    for size in sizes:
        n = chars_for(width, size, weight)
        lines = wrap(text, n, max_lines + 1)
        if len(lines) <= max_lines and not lines[-1].endswith("…"):
            return size, lines
    size = sizes[-1]
    return size, wrap(text, chars_for(width, size, weight), max_lines)


def fit_size(text: str, width: float, start: int, minimum: int, weight: int = 900) -> int:
    """Largest font size from ``start`` down to ``minimum`` at which one line fits."""
    size = start
    while size > minimum and text_width(text, size, weight) > width:
        size -= 2
    return size


# --------------------------------------------------------------------------- fonts


@lru_cache(maxsize=4)
def _font_b64(name: str) -> str:
    data = resources.files("screen2process").joinpath("assets", "fonts", name).read_bytes()
    return base64.b64encode(data).decode("ascii")


def font_face_css(mono: bool = True) -> str:
    """``@font-face`` rules with the bundled OFL fonts embedded as data URIs."""
    css = ("@font-face{font-family:\"Schibsted Grotesk\";font-style:normal;"
           "font-weight:400 900;font-display:swap;src:url(data:font/woff2;base64,"
           f"{_font_b64('schibsted-grotesk.woff2')}) format(\"woff2\")}}")
    if mono:
        css += ("@font-face{font-family:\"JetBrains Mono\";font-style:normal;"
                "font-weight:400 700;font-display:swap;src:url(data:font/woff2;base64,"
                f"{_font_b64('jetbrains-mono.woff2')}) format(\"woff2\")}}")
    return css


# --------------------------------------------------------------------------- grease pencil


def grease_loop(cx: float, cy: float, rx: float, ry: float, seed: int = 0,
                points: int = 44) -> str:
    """A hand-drawn loop around a point: a slightly wobbly ellipse that overshoots its start,
    like an editor circling a frame on a contact sheet. Deterministic for a given seed."""
    import math

    start = -2.2 + (seed % 7) * 0.13
    sweep = 2 * math.pi + 0.55
    tilt = ((seed * 37) % 11 - 5) * 0.012
    pts = []
    for k in range(points + 1):
        a = start + sweep * k / points
        wob = 1 + 0.035 * math.sin(3 * a + seed) + 0.02 * math.sin(5 * a + 2 * seed)
        grow = 1 + 0.06 * k / points  # the second lap lands a little outside the first
        x = rx * wob * grow * math.cos(a)
        y = ry * wob * grow * math.sin(a)
        xr = x * math.cos(tilt) - y * math.sin(tilt)
        yr = x * math.sin(tilt) + y * math.cos(tilt)
        pts.append(f"{cx + xr:.1f} {cy + yr:.1f}")
    return "M" + " L".join(pts)
