"""The extracted swimlane process as inline SVG (classes styled by the HTML report's CSS).

Drawn from ``layout.build`` with ``SVG_GEO``, the same model as the BPMN file. Lane names are
rendered separately by the caller so they can stay put while the lanes scroll sideways.
"""

from __future__ import annotations

from html import escape

from ..engine import fmt_dur
from ..layout import SVG_GEO, Layout, build
from ..models import Report
from .common import wrap


def e(text: object) -> str:
    return escape(str(text), quote=True)


def _path(points: list[tuple[float, float]], dx: float) -> str:
    return "M" + " L".join(f"{x - dx:.1f} {y:.1f}" for x, y in points)


def _task(n, dx: float) -> str:  # type: ignore[no-untyped-def]
    x, y = n.x - dx, n.y
    lines = wrap(n.label, 15, 3)
    ty = y + n.h / 2 - (len(lines) - 1) * 8 + 5
    text = "".join(f'<tspan x="{x + 10:.1f}" y="{ty + i * 16:.1f}">{e(line)}</tspan>'
                   for i, line in enumerate(lines))
    cls = "task auto" if n.automatable else "task"
    secs = f'<text class="tsec" x="{x + n.w - 6:.1f}" y="{y + n.h + 16:.1f}" ' \
           f'text-anchor="end">{e(fmt_dur(n.seconds))}</text>' if n.seconds >= 1 else ""
    num = ", ".join(str(s) for s in n.steps[:3])
    return (f'<g><title>{e(n.label)} (step {e(num)})</title>'
            f'<rect class="{cls}" x="{x:.1f}" y="{y:.1f}" width="{n.w:.0f}" height="{n.h:.0f}" '
            f'rx="8"/><text class="tlabel">{text}</text>'
            f'<text class="tnum" x="{x + 2:.1f}" y="{y + n.h + 16:.1f}">{e(n.steps[0])}</text>'
            f"{secs}</g>")


def _event(n, dx: float) -> str:  # type: ignore[no-untyped-def]
    cx, cy, r = n.cx - dx, n.cy, n.w / 2
    if n.kind == "start":
        return f'<circle class="ev" cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}"/>'
    if n.kind == "end":
        return f'<circle class="ev end" cx="{cx:.1f}" cy="{cy:.1f}" r="{r - 1.5:.1f}"/>'
    # timer: double ring with clock hands, label under it
    lines = [f"{fmt_dur(n.seconds)} wait"]
    label = "".join(f'<tspan x="{cx:.1f}" y="{cy + r + 18 + i * 15:.1f}">{e(t)}</tspan>'
                    for i, t in enumerate(lines))
    return (f'<g><title>{e(n.label)}</title>'
            f'<circle class="ev timer" cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}"/>'
            f'<circle class="ev timer" cx="{cx:.1f}" cy="{cy:.1f}" r="{r - 4:.1f}"/>'
            f'<path class="hands" d="M{cx:.1f} {cy - r + 9:.1f} L{cx:.1f} {cy:.1f} '
            f'L{cx + r - 10:.1f} {cy:.1f}"/>'
            f'<text class="elabel" text-anchor="middle">{label}</text></g>')


def _gateway(n, dx: float) -> str:  # type: ignore[no-untyped-def]
    cx, cy, h = n.cx - dx, n.cy, n.w / 2
    k = h * 0.36
    return (f'<g><title>{e(n.label)}</title>'
            f'<path class="gw" d="M{cx:.1f} {cy - h:.1f} L{cx + h:.1f} {cy:.1f} '
            f'L{cx:.1f} {cy + h:.1f} L{cx - h:.1f} {cy:.1f} Z"/>'
            f'<path class="gwx" d="M{cx - k:.1f} {cy - k:.1f} L{cx + k:.1f} {cy + k:.1f} '
            f'M{cx + k:.1f} {cy - k:.1f} L{cx - k:.1f} {cy + k:.1f}"/>'
            f'<text class="elabel" x="{cx:.1f}" y="{cy + h + 18:.1f}" text-anchor="middle">'
            f'{e(n.label)}</text></g>')


def swimlanes(report: Report) -> tuple[Layout, str]:
    """Return the layout and the SVG (without the lane-name column)."""
    lay = build(report, SVG_GEO)
    dx = SVG_GEO.left  # the lane names live outside this SVG
    w = lay.width - dx
    parts = [f'<svg class="lanes" viewBox="0 0 {w:.0f} {lay.height:.0f}" width="{w:.0f}" '
             f'height="{lay.height:.0f}" role="img" aria-label="Swimlane process: '
             f'{len(lay.nodes)} elements in {len(lay.lanes)} lanes">',
             '<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
             'markerHeight="7" orient="auto-start-reverse"><path class="arrow" '
             'd="M0 1 L10 5 L0 9 z"/></marker><marker id="arr-back" viewBox="0 0 10 10" '
             'refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
             '<path class="arrow back" d="M0 1 L10 5 L0 9 z"/></marker></defs>']
    for i, lane in enumerate(lay.lanes):
        cls = "lane alt" if i % 2 else "lane"
        parts.append(f'<rect class="{cls}" x="0" y="{lane.y:.0f}" width="{w:.0f}" '
                     f'height="{lane.h:.0f}"/>')
        if i:
            parts.append(f'<path class="lrule" d="M0 {lane.y:.0f} H{w:.0f}"/>')
    for f in lay.flows:
        if f.back:
            continue
        parts.append(f'<path class="flow" d="{_path(f.points, dx)}" marker-end="url(#arr)"/>')
    for f in lay.flows:
        if not f.back:
            continue
        x0, y0 = f.points[1]
        x1, _ = f.points[2]
        parts.append(f'<path class="flow back" d="{_path(f.points, dx)}" '
                     f'marker-end="url(#arr-back)"/>'
                     f'<text class="blabel" x="{(x0 + x1) / 2 - dx:.1f}" y="{y0 + 4.5:.1f}" '
                     f'text-anchor="middle">{e(f.label)}</text>')
    for n in lay.nodes:
        if n.kind == "task":
            parts.append(_task(n, dx))
        elif n.kind == "gateway":
            parts.append(_gateway(n, dx))
        else:
            parts.append(_event(n, dx))
    parts.append("</svg>")
    return lay, "".join(parts)
