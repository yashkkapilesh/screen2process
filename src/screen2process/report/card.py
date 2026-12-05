"""The 1200×630 SVG share card: a strip of film from the recording, marked up in grease
pencil, on the orange field, with the finding and three figures. Fonts embedded, every
string escaped and fitted, no external references."""

from __future__ import annotations

from html import escape

from ..engine import fmt_dur, timecode
from ..models import Report, Step
from .common import (
    FIELD_INK,
    FIELD_INK_2,
    FILM,
    FILM_EDGE,
    MONO,
    ORANGE,
    ORANGE_DEEP,
    REPO,
    SANS,
    SCREEN,
    SCREEN_INK,
    TOOL,
    fit_headline,
    font_face_css,
    frame_notes,
    grease_loop,
    pct,
    truncate,
    wrap,
)

W, H = 1200, 630
M = 64
STRIP_Y, STRIP_H = 36, 292
N_FRAMES = 6
GAP = 18
NOTE_COLOR = "#FF8A3D"  # grease pencil on film (stronger than the field orange)


def e(text: object) -> str:
    return escape(str(text), quote=True)


def pick_frames(report: Report, n: int = N_FRAMES) -> list[Step]:
    """The window of ``n`` consecutive steps with the most grease-pencil marks (earliest wins)."""
    steps = report.steps
    if len(steps) <= n:
        return steps
    notes = frame_notes(report)
    best, best_score = 0, -1.0
    for i in range(len(steps) - n + 1):
        win = steps[i:i + n]
        score = sum(2 if notes.get(s.index, (False, ""))[0] else
                    (1 if s.index in notes else 0) for s in win)
        score += 0.5 * len({s.app for s in win})
        if score > best_score:
            best, best_score = i, score
    return steps[best:best + n]


def _frame(st: Step, x: float, w: float, note: tuple[bool, str] | None) -> str:
    edge_y = STRIP_Y + 46
    py = STRIP_Y + 60
    ph = 150
    app = truncate(st.app, int((w - 24) // (20 * 0.56)))
    lines = wrap(st.label, int((w - 24) // (18 * 0.5)), 3)
    label = "".join(f'<tspan x="{x + 12:.1f}" y="{py + 66 + i * 24:.1f}">{e(t)}</tspan>'
                    for i, t in enumerate(lines))
    out = [f'<text x="{x:.1f}" y="{edge_y}" font-family={MONO!r} font-size="16" '
           f'font-weight="500" fill="{FILM_EDGE}">{st.index:02d}  {e(timecode(st.start))}</text>',
           f'<rect x="{x:.1f}" y="{py}" width="{w:.1f}" height="{ph}" fill="{SCREEN}"/>',
           f'<text x="{x + 12:.1f}" y="{py + 30}" font-size="20" font-weight="800" '
           f'fill="{SCREEN_INK}">{e(app)}</text>',
           f'<path d="M{x + 12:.1f} {py + 42} H{x + w - 12:.1f}" stroke="#D9D2C7" '
           f'stroke-width="1.5"/>',
           f'<text font-size="18" font-weight="500" fill="{SCREEN_INK}">{label}</text>']
    if st.wait_after:
        out.append(f'<text x="{x + 12:.1f}" y="{py + ph - 12}" font-size="16" font-weight="800" '
                   f'fill="{ORANGE_DEEP}">then {e(fmt_dur(st.wait_after))} wait</text>')
    circled, text = note or (False, "")
    if circled:
        d = grease_loop(x + w / 2, py + ph / 2, w / 2 + 5, ph / 2 + 8, seed=st.index)
        out.append(f'<path d="{d}" fill="none" stroke="{NOTE_COLOR}" stroke-width="4" '
                   'stroke-linecap="round" stroke-linejoin="round"/>')
    if text and not text.startswith("then wait"):
        out.append(f'<text x="{x:.1f}" y="{py + ph + 34}" font-size="18" font-weight="800" '
                   f'fill="{NOTE_COLOR}">{e(truncate(text, int(w // (18 * 0.56))))}</text>')
    return "".join(out)


def _sprockets(y: float) -> str:
    holes = "".join(f'<rect x="{x}" y="{y}" width="12" height="9" rx="2" fill="{ORANGE}"/>'
                    for x in range(6, W, 24))
    return holes


def render_card(report: Report) -> str:
    frames = pick_frames(report)
    notes = frame_notes(report)
    fw = (W - 2 * M - (N_FRAMES - 1) * GAP) / N_FRAMES
    film = [f'<rect x="0" y="{STRIP_Y}" width="{W}" height="{STRIP_H}" fill="{FILM}"/>',
            _sprockets(STRIP_Y + 10), _sprockets(STRIP_Y + STRIP_H - 19)]
    for i, st in enumerate(frames):
        film.append(_frame(st, M + i * (fw + GAP), fw, notes.get(st.index)))

    size, lines = fit_headline(report.title, W - 2 * M, (60, 56, 52, 48, 44), 2)
    top = STRIP_Y + STRIP_H + 22 + size
    head = "".join(f'<tspan x="{M}" y="{top + i * size * 1.06:.0f}">{e(t)}</tspan>'
                   for i, t in enumerate(lines))
    fig_y = top + (len(lines) - 1) * size * 1.06 + 76
    figs = [(fmt_dur(report.duration), "a run"),
            (str(report.handoffs), "handoffs"),
            (pct(report.automatable_share), "automatable")]
    fx = M
    fig_svg = []
    for value, label in figs:
        fig_svg.append(f'<text x="{fx}" y="{fig_y:.0f}" font-size="40" font-weight="800" '
                       f'fill="{FIELD_INK}">{e(value)}<tspan dx="10" font-size="20" '
                       f'font-weight="500" fill="{FIELD_INK_2}">{e(label)}</tspan></text>')
        fx += int(len(value) * 40 * 0.58 + len(label) * 20 * 0.52 + 60)
    lockup = (f'<text x="{M}" y="{H - 30}" font-size="20" fill="{FIELD_INK_2}">'
              f'<tspan font-weight="700" fill="{FIELD_INK}">{TOOL}</tspan>'
              f'<tspan dx="16">Part of the PM tools family</tspan>'
              f'<tspan dx="16">{REPO}</tspan></text>')
    label = f"{report.title}. {report.context}"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
            f'viewBox="0 0 {W} {H}" role="img" aria-label="{e(label)}">'
            f'<title>{e(report.title)}</title>'
            f'<style>{font_face_css(mono=True)}text{{font-family:{SANS}}}</style>'
            f'<rect width="{W}" height="{H}" fill="{ORANGE}"/>'
            + "".join(film)
            + f'<text font-size="{size}" font-weight="800" letter-spacing="-1" '
              f'fill="{FIELD_INK}">{head}</text>'
            + "".join(fig_svg) + lockup + "</svg>\n")
