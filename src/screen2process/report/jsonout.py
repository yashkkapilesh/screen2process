"""JSON output: every number the report shows, plus the swimlane layout the viewer draws."""

from __future__ import annotations

import json
from typing import Any

from .. import __version__
from ..badge import badge_markdown, badge_url
from ..engine import timecode
from ..layout import SVG_GEO, build
from ..models import Report


def _r(v: float) -> float:
    return round(v, 3)


def layout_dict(report: Report) -> dict[str, Any]:
    lay = build(report, SVG_GEO)
    return {
        "width": _r(lay.width), "height": _r(lay.height), "label_width": SVG_GEO.left,
        "lanes": [{"id": ln.id, "name": ln.name, "y": ln.y, "h": ln.h} for ln in lay.lanes],
        "nodes": [{"id": n.id, "kind": n.kind, "label": n.label, "lane": n.lane,
                   "steps": n.steps, "seconds": _r(n.seconds), "automatable": n.automatable,
                   "x": _r(n.x), "y": _r(n.y), "w": n.w, "h": n.h} for n in lay.nodes],
        "flows": [{"id": f.id, "source": f.source, "target": f.target, "label": f.label,
                   "back": f.back, "points": [[_r(x), _r(y)] for x, y in f.points]}
                  for f in lay.flows],
    }


def to_dict(report: Report) -> dict[str, Any]:
    rec = report.log.recording
    return {
        "tool": "screen2process", "version": __version__,
        "finding": report.title, "hero": report.hero, "context": report.context,
        "recording": {"title": rec.title, "recorded": rec.recorded, "recorder": rec.recorder,
                      "actor": rec.actor, "source": rec.source},
        "summary": {
            "duration": _r(report.duration), "active": _r(report.active),
            "waiting": _r(report.waiting), "wait_share": _r(report.wait_share),
            "automatable": _r(report.automatable),
            "automatable_share": _r(report.automatable_share),
            "steps": len(report.steps), "systems": len([s for s in report.systems if s.steps]),
            "handoffs": report.handoffs, "people_handoffs": len(report.people_handoffs),
            "transfers": len(report.transfers), "loops": len(report.loops),
        },
        "steps": [{
            "index": s.index, "timecode": timecode(s.start), "start": _r(s.start),
            "app": s.app, "window": s.window, "actor": s.actor, "kind": s.kind,
            "label": s.label, "active": _r(s.active), "wait_after": _r(s.wait_after),
            "wait_on": s.wait_on, "loop": s.loop, "iteration": s.iteration,
            "fields": s.fields,
            "events": [{"t": _r(e.t), "action": e.action, "target": e.target, "text": e.text}
                       for e in s.events],
        } for s in report.steps],
        "systems": [{"name": s.name, "steps": s.steps, "active": _r(s.active),
                     "waiting": _r(s.waiting), "entries": s.entries} for s in report.systems],
        "transfers": [{"method": t.method, "field": t.field, "to_field": t.to_field,
                       "value": t.value, "from": t.from_app, "to": t.to_app,
                       "from_step": t.from_step, "to_step": t.to_step}
                      for t in report.transfers],
        "waits": [{"after_step": w.after_step, "seconds": _r(w.seconds), "on": w.on}
                  for w in report.waits],
        "loops": [{"first_step": lp.first_step, "length": lp.length,
                   "iterations": lp.iterations, "seconds": _r(lp.seconds)}
                  for lp in report.loops],
        "people_handoffs": [{"step": s, "from": a, "to": b}
                            for s, a, b in report.people_handoffs],
        "candidates": [{
            "rank": c.rank, "kind": c.kind, "title": c.title, "detail": c.detail,
            "fix": c.fix, "systems": c.systems, "steps": c.steps,
            "occurrences": c.occurrences, "seconds": _r(c.seconds), "fraction": c.fraction,
            "saving": _r(c.saving), "hours_per_year": c.hours_per_year,
        } for c in report.candidates],
        "process": layout_dict(report),
        "settings": report.settings,
        "warnings": report.log.warnings,
        "badge": {"url": badge_url(report), "markdown": badge_markdown(report)},
        "llm": {"commentary": report.llm_commentary, "note": report.llm_note},
    }


def render_json(report: Report) -> str:
    return json.dumps(to_dict(report), indent=2, ensure_ascii=False) + "\n"
