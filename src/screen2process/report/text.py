"""Terminal output: one bold finding, aligned columns, 80 columns wide, no emoji."""

from __future__ import annotations

import textwrap

from ..engine import KIND_NAMES, fmt_dur, timecode
from ..models import Report
from .common import pct, plural, process_name, truncate

WIDTH = 80


class Paint:
    def __init__(self, color: bool) -> None:
        self.on = color

    def _w(self, code: str, s: str) -> str:
        return f"\033[{code}m{s}\033[0m" if self.on else s

    def bold(self, s: str) -> str:
        return self._w("1", s)

    def dim(self, s: str) -> str:
        return self._w("2", s)

    def orange(self, s: str) -> str:
        return self._w("1;38;5;202", s)

    def yellow(self, s: str) -> str:
        return self._w("33", s)


def _wrap(text: str, indent: str = "", width: int = WIDTH - 2) -> list[str]:
    return textwrap.wrap(text, width=width, initial_indent=indent,
                         subsequent_indent=indent) or [indent]


def _yearly(report: Report) -> float:
    s = report.settings
    return report.automatable * s["runs_per_week"] * s["weeks_per_year"] / 3600


def render_text(report: Report, color: bool = False) -> str:
    p = Paint(color)
    out: list[str] = []
    rec = report.log.recording
    head = f"{p.bold('screen2process')}  {rec.source or 'events'}"
    name = process_name(report)
    if name and name != rec.source:
        head += f"  {p.dim(truncate(name, 40))}"
    out += [head, ""]
    title = report.title
    if report.hero and report.hero in title:
        i = title.index(report.hero)
        title_s = p.bold(title[:i]) + p.orange(report.hero) + p.bold(title[i + len(report.hero):])
    else:
        title_s = p.bold(title)
    if len(title) <= WIDTH - 2:
        out.append(title_s)
    else:
        out += [p.bold(line) for line in _wrap(title)]
    out += _wrap(report.context)
    out.append("")
    people = len(report.people_handoffs)
    n_sys = len([s for s in report.systems if s.steps])
    rows = [
        ("Recording length", timecode(report.duration)),
        ("Steps", f"{len(report.steps)} across {plural(n_sys, 'system', 'systems')}"),
        ("Handoffs", f"{report.handoffs} between apps"
         + (f", {people} to people" if people else "")),
        ("Waiting", f"{fmt_dur(report.waiting)} ({pct(report.wait_share)} of the run)"),
        ("Automatable", f"{fmt_dur(report.automatable)} a run "
                        f"({pct(report.automatable_share)}), "
                        f"{_yearly(report):.0f} h a year at "
                        f"{report.settings['runs_per_week']:g} runs a week"),
    ]
    for k, v in rows:
        out.append(f"  {k:<18} {v}")

    out += ["", p.bold("Steps"), ""]
    sys_w = min(12, max(6, *(len(s.app) for s in report.steps)))
    label_w = WIDTH - 2 - 4 - 2 - 5 - 2 - sys_w - 2 - 7 - 7
    out.append(p.dim(f"  {'#':>3}  {'Time':<5}  {'System':<{sys_w}}  {'Step':<{label_w}} "
                     f"{'Active':>6} {'Wait':>5}"))
    loops = {lp.id: lp for lp in report.loops}
    skipped: set[int] = set()
    for st in report.steps:
        lp = loops.get(st.loop)
        if lp and st.iteration >= 2:
            if lp.id not in skipped:
                skipped.add(lp.id)
                a = lp.first_step + lp.length
                out.append(p.dim(f"  {'':>3}  steps {a} to {lp.last_step}: passes 2 to "
                                 f"{lp.iterations} of the same {lp.length} steps"))
            continue
        wait = fmt_dur(st.wait_after) if st.wait_after else ""
        line = (f"  {st.index:>3}  {timecode(st.start):<5}  {truncate(st.app, sys_w):<{sys_w}}  "
                f"{truncate(st.label, label_w):<{label_w}} {fmt_dur(st.active):>6} ")
        out.append(line + (p.yellow(f"{wait:>5}") if wait else f"{wait:>5}"))

    if report.candidates:
        out += ["", p.bold("Automation candidates"), ""]
        runs = report.settings["runs_per_week"]
        for c in report.candidates:
            lines = _wrap(c.title, width=WIDTH - 7)
            out.append(f"  {c.rank:>2}  {p.bold(lines[0])}")
            out += [f"      {p.bold(line)}" for line in lines[1:]]
            meta = (f"{KIND_NAMES[c.kind]}, {fmt_dur(c.seconds)} a run, saves up to "
                    f"{fmt_dur(c.saving)} ({c.hours_per_year:g} h a year at {runs:g} runs a "
                    "week)")
            out += _wrap(meta, "      ", WIDTH - 2)
            out += [p.dim(x) for x in _wrap(c.fix, "      ", WIDTH - 2)]

    out += ["", p.bold("Systems"), ""]
    out.append(p.dim(f"  {'System':<20} {'Steps':>5} {'Hands-on':>9} {'Waiting':>8} "
                     f"{'Switched in':>12}"))
    for s in report.systems:
        out.append(f"  {truncate(s.name, 20):<20} {s.steps:>5} {fmt_dur(s.active):>9} "
                   f"{fmt_dur(s.waiting) if s.waiting else '':>8} {s.entries:>12}")
    if report.people_handoffs:
        out += ["", p.bold("People handoffs"), ""]
        for step, a, b in report.people_handoffs:
            out.append(f"  step {step:<4} {truncate(a, 28)} to {truncate(b, 28)}")
    if report.log.warnings:
        out += ["", p.bold(f"Warnings ({len(report.log.warnings)})")]
        out += [p.yellow(f"  {truncate(w, WIDTH - 4)}") for w in report.log.warnings[:10]]
    if report.llm_note:
        out += ["", p.bold("Commentary"), *_wrap(report.llm_note, "  ")]
        for para in report.llm_commentary.splitlines():
            out += _wrap(para, "  ") if para.strip() else [""]
    out.append("")
    return "\n".join(line.rstrip() for line in out) + "\n"
