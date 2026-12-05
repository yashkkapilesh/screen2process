"""Markdown analysis report (also used for ``$GITHUB_STEP_SUMMARY``)."""

from __future__ import annotations

from ..badge import badge_markdown
from ..engine import KIND_NAMES, fmt_dur, timecode
from ..models import Report
from .common import TOOL, figures, process_name


def md(text: object) -> str:
    """Escape text for a Markdown table cell or inline use."""
    s = " ".join(str(text).split())
    for ch in ("\\", "|", "<", ">", "*", "_", "`", "[", "]"):
        s = s.replace(ch, "\\" + ch)
    return s


def render_md(report: Report) -> str:
    s = report.settings
    out = [f"# {md(report.title)}", "", md(report.context), "",
           badge_markdown(report), "", "| Figure | Value |", "|---|---:|"]
    out += [f"| {md(label[0].upper() + label[1:])} | {md(value)} |"
            for value, label in figures(report)]
    out += ["", "## Automation candidates", "",
            "| # | Candidate | Kind | Per run | Saves up to | Hours a year | Steps |",
            "|---:|---|---|---:|---:|---:|---|"]
    for c in report.candidates:
        steps = ", ".join(str(i) for i in c.steps[:12]) + ("…" if len(c.steps) > 12 else "")
        out.append(f"| {c.rank} | **{md(c.title)}**<br>{md(c.fix)} | {KIND_NAMES[c.kind]} | "
                   f"{fmt_dur(c.seconds)} | {fmt_dur(c.saving)} | {c.hours_per_year:g} | "
                   f"{steps or '–'} |")
    out += ["", f"Hours a year assume {s['runs_per_week']:g} runs a week for "
            f"{s['weeks_per_year']:g} weeks.", "", "## Steps", "",
            "| # | Time | System | Step | Hands-on | Wait after |", "|---:|---|---|---|---:|---:|"]
    for st in report.steps:
        loop = f" (pass {st.iteration})" if st.loop else ""
        out.append(f"| {st.index} | {timecode(st.start)} | {md(st.app)} | {md(st.label)}{loop} | "
                   f"{fmt_dur(st.active)} | {fmt_dur(st.wait_after) if st.wait_after else ''} |")
    out += ["", "## Systems", "", "| System | Steps | Hands-on | Waiting | Switched in |",
            "|---|---:|---:|---:|---:|"]
    for sy in report.systems:
        out.append(f"| {md(sy.name)} | {sy.steps} | {fmt_dur(sy.active)} | "
                   f"{fmt_dur(sy.waiting) if sy.waiting else ''} | {sy.entries} |")
    if report.transfers:
        out += ["", "## Data moved between systems", "",
                "| From | To | Field | How | Steps |", "|---|---|---|---|---|"]
        for t in report.transfers:
            how = "clipboard" if t.method == "clipboard" else "typed again"
            out.append(f"| {md(t.from_app)} | {md(t.to_app)} | {md(t.field)} | {how} | "
                       f"{t.from_step} to {t.to_step} |")
    if report.llm_note:
        out += ["", "## Commentary", "", f"_{md(report.llm_note)}_", "",
                report.llm_commentary.replace("<", "&lt;")]
    if report.log.warnings:
        out += ["", "## Warnings", ""] + [f"- {md(w)}" for w in report.log.warnings]
    out += ["", f"_Generated locally by {TOOL} from {md(report.log.recording.source)} "
            f"({md(process_name(report))}). BPMN and SOP files are written next to this one "
            "with `--out-dir`._", ""]
    return "\n".join(out)
