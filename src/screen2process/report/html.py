"""Self-contained HTML report (no JavaScript, strict CSP, light and dark).

Layout: a grease-pencil orange band with the finding and the key figures; the recording as a
film contact sheet (one strip per loop pass, frames marked up in grease pencil); then, on
white, the extracted swimlane process, where to automate first, where the time goes, every
step, the data moved between systems, the files, the method and the family footer.
"""

from __future__ import annotations

from html import escape

from .. import __version__
from ..badge import badge_markdown
from ..engine import KIND_NAMES, fmt_dur, timecode
from ..models import Report, Step
from .common import (
    FILM,
    FILM_EDGE,
    MONO,
    ORANGE,
    ORANGE_DEEP,
    REPO,
    SANS,
    SCREEN,
    SCREEN_INK,
    SCREEN_INK_2,
    TOOL,
    figures,
    font_face_css,
    frame_notes,
    grease_loop,
    pct,
    plural,
    process_name,
    strips,
)
from .lanes import swimlanes
from .presentation import enhance_report

CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:"

LIGHT = {
    "paper": "#FFFFFF", "ink": "#111111", "ink-2": "#555555", "rule": "#E4E4E4",
    "field": ORANGE, "field-ink": "#111111", "field-ink-2": "#3B1A06",
    "field-rule": "rgba(17,17,17,.28)", "grease": ORANGE, "grease-text": ORANGE_DEEP,
    "sheet": "#0E0D0C", "film": FILM, "edge": FILM_EDGE, "screen": SCREEN,
    "screen-ink": SCREEN_INK, "screen-ink-2": SCREEN_INK_2, "sheet-ink-2": "#B5AEA4",
    "lane": "#FFFFFF", "lane-alt": "#FAF8F5", "task": "#FFFFFF", "auto": "#FFF1E8",
    "track": "#F1EEEA", "focus": "#111111", "panel": "#FAF8F5",
}
DARK = {
    "paper": "#121212", "ink": "#F2F2F2", "ink-2": "#B8B8B8", "rule": "#2E2E2E",
    "field": "#C2410C", "field-ink": "#FFFFFF", "field-ink-2": "#FFE4D3",
    "field-rule": "rgba(255,255,255,.32)", "grease": "#F97316", "grease-text": "#FB923C",
    "sheet": "#0A0908", "film": "#171411", "edge": FILM_EDGE, "screen": "#E9E4DB",
    "screen-ink": SCREEN_INK, "screen-ink-2": SCREEN_INK_2, "sheet-ink-2": "#B5AEA4",
    "lane": "#121212", "lane-alt": "#171717", "task": "#1B1B1B", "auto": "#2A1A10",
    "track": "#262321", "focus": "#F2F2F2", "panel": "#1A1A1A",
}


def e(text: object) -> str:
    return escape(str(text), quote=True)


def _vars(tokens: dict[str, str]) -> str:
    return ";".join(f"--{k}:{v}" for k, v in tokens.items())


def _css() -> str:
    dark = _vars(DARK)
    return font_face_css() + f"""
:root{{{_vars(LIGHT)};color-scheme:light}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{{dark};color-scheme:dark}}}}
:root[data-theme=dark]{{{dark};color-scheme:dark}}
*,*::before,*::after{{box-sizing:border-box}}
html{{-webkit-text-size-adjust:100%;text-size-adjust:100%}}
body{{margin:0;background:var(--paper);color:var(--ink);font:400 16px/1.55 {SANS};
-webkit-font-smoothing:antialiased}}
a{{color:inherit;text-underline-offset:3px;text-decoration-thickness:1px}}
a:focus-visible{{outline:2px solid var(--focus);outline-offset:2px;border-radius:2px}}
.mono,code{{font-family:{MONO};font-size:13px}}
.wrap{{width:min(1120px,100% - 2*max(5vw,16px));margin-inline:auto}}
.skip{{position:absolute;left:-9999px}}.skip:focus{{left:16px;top:16px;background:var(--paper);
padding:8px 12px;z-index:9}}
h1,h2,h3{{margin:0}}
h2{{font-size:24px;line-height:1.25;letter-spacing:-.01em;font-weight:700}}
h3{{font-size:16px;line-height:1.4;font-weight:700}}
p{{margin:0}}
.small{{font-size:13px;line-height:1.5;color:var(--ink-2)}}
.num{{font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap}}

/* The band: finding and figures on the grease-pencil orange field. */
.band{{background:var(--field);color:var(--field-ink);padding:40px 0 44px}}
.meta{{font-size:13px;color:var(--field-ink-2);display:flex;flex-wrap:wrap;gap:4px 16px;
overflow-wrap:anywhere}}
.meta b{{color:var(--field-ink);font-weight:700}}
h1{{font-size:52px;line-height:1.05;letter-spacing:-.02em;font-weight:800;margin:20px 0 16px;
max-width:17em;text-wrap:balance}}
h1 .hero{{font-weight:900}}
.context{{max-width:64ch}}
.figs{{display:flex;flex-wrap:wrap;margin:32px 0 0;padding:0}}
.figs div{{display:flex;flex-direction:column-reverse;justify-content:flex-end;min-width:0;
padding:4px 32px 0 0;margin-right:32px;border-right:1px solid var(--field-rule)}}
.figs div:last-child{{border-right:0;margin-right:0}}
.figs dd{{margin:0;font-size:44px;line-height:1;font-weight:800;letter-spacing:-.02em;
font-variant-numeric:tabular-nums}}
.figs dt{{font-size:13px;color:var(--field-ink-2);margin-top:8px;max-width:18ch}}

/* The contact sheet: the recording as film strips, marked up in grease pencil. */
.sheet{{background:var(--sheet);color:#F2EEE8;padding:28px 0 32px}}
.sheet .head{{display:flex;flex-wrap:wrap;justify-content:space-between;gap:4px 24px;
align-items:baseline;margin-bottom:16px}}
.sheet h2{{font-size:16px;font-weight:700}}
.sheet .head p{{font-size:13px;color:var(--sheet-ink-2)}}
.strips{{display:flex;flex-wrap:wrap;gap:14px 16px}}
.reel{{width:calc((100% - 92px) * var(--n) / 10 + (var(--n) - 1) * 8px + 20px);max-width:100%;
min-width:0}}
.strip{{position:relative;padding:22px 10px 22px;background:var(--film);border-radius:2px}}
.strip::before,.strip::after{{content:"";position:absolute;left:6px;right:6px;height:8px;
background:repeating-linear-gradient(90deg,transparent 0 6px,var(--sheet) 6px 16px,
transparent 16px 22px)}}
.strip::before{{top:7px}}.strip::after{{bottom:7px}}
.reel .cap{{display:block;font:500 13px/1 {MONO};color:var(--sheet-ink-2);margin:0 0 8px;
white-space:pre}}
.frames{{list-style:none;margin:0;padding:0;display:grid;gap:8px;
grid-template-columns:repeat(var(--n),minmax(0,1fr))}}
.frame{{position:relative;min-width:0;display:flex;flex-direction:column}}
.edge{{font:500 13px/1 {MONO};color:var(--edge);margin:0 0 6px;white-space:nowrap;
overflow:hidden;text-overflow:ellipsis}}
.pic{{position:relative;background:var(--screen);color:var(--screen-ink);aspect-ratio:4/3.4;
padding:7px 8px 8px;display:flex;flex-direction:column;gap:2px;overflow:hidden;
border-radius:1px}}
.pic .app{{font-size:13px;font-weight:700;line-height:1.2;white-space:nowrap;overflow:hidden;
text-overflow:ellipsis;padding-bottom:4px;border-bottom:1px solid #D9D2C7}}
.pic .label{{font-size:13px;line-height:1.25;color:var(--screen-ink);display:-webkit-box;
-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden;margin-top:3px}}
.pic:has(.wait) .label{{-webkit-line-clamp:2}}
.pic .wait{{margin-top:auto;font-size:13px;font-weight:700;color:{ORANGE_DEEP}}}
.note{{font-size:13px;line-height:1.2;font-weight:800;color:var(--grease);margin-top:6px;
min-height:16px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.loop{{position:absolute;inset:-9px -8px -6px -8px;width:calc(100% + 16px);
height:calc(100% + 15px);overflow:visible;pointer-events:none}}
.loop path{{fill:none;stroke:var(--grease);stroke-width:3;stroke-linecap:round;
stroke-linejoin:round;vector-effect:non-scaling-stroke;opacity:.95}}
.sheet .legend{{margin-top:12px;font-size:13px;color:var(--sheet-ink-2);max-width:80ch}}
.sheet .legend b{{color:var(--grease);font-weight:800}}

/* The process. */
main section{{padding:64px 0 0}}
.lead-in{{max-width:70ch;margin-top:8px;color:var(--ink-2)}}
.process{{display:grid;grid-template-columns:150px minmax(0,1fr);margin-top:24px;
border-top:1px solid var(--ink);border-bottom:1px solid var(--rule)}}
.names{{list-style:none;margin:0;padding:0}}
.names li{{height:112px;padding:14px 12px 0 0;border-top:1px solid var(--rule);min-width:0}}
.names li:first-child{{border-top:0}}
.names b{{display:block;font-size:16px;line-height:1.25;overflow-wrap:anywhere}}
.names span{{font-size:13px;color:var(--ink-2)}}
.lanes-scroll{{overflow-x:auto;min-width:0;border-left:1px solid var(--rule)}}
svg.lanes{{display:block;font-family:{SANS}}}
.lane{{fill:var(--lane)}}.lane.alt{{fill:var(--lane-alt)}}
.lrule{{stroke:var(--rule);stroke-width:1}}
.flow{{fill:none;stroke:var(--ink);stroke-width:1.4;stroke-linejoin:round}}
.flow.back{{stroke:var(--grease);stroke-width:2;stroke-dasharray:7 5}}
.arrow{{fill:var(--ink)}}.arrow.back{{fill:var(--grease)}}
.task{{fill:var(--task);stroke:var(--ink);stroke-width:1.4}}
.task.auto{{fill:var(--auto);stroke:var(--grease);stroke-width:2.5}}
.tlabel{{font-size:13px;fill:var(--ink)}}
.tnum{{font:500 13px {MONO};fill:var(--ink-2)}}
.tsec{{font-size:13px;fill:var(--ink-2);font-variant-numeric:tabular-nums}}
.ev{{fill:var(--task);stroke:var(--ink);stroke-width:1.6}}.ev.end{{stroke-width:4}}
.ev.timer{{stroke-width:1.4}}
.hands{{fill:none;stroke:var(--ink);stroke-width:1.6;stroke-linecap:round}}
.gw{{fill:var(--task);stroke:var(--ink);stroke-width:1.6}}
.gwx{{stroke:var(--ink);stroke-width:2.4;stroke-linecap:round}}
.elabel{{font-size:13px;fill:var(--ink-2)}}
.blabel{{font-size:13px;font-weight:700;fill:var(--grease-text);paint-order:stroke;
stroke:var(--paper);stroke-width:6px;stroke-linejoin:round}}
.key{{display:flex;flex-wrap:wrap;gap:8px 24px;margin-top:12px;font-size:13px;
color:var(--ink-2)}}
.key span{{display:inline-flex;align-items:center;gap:8px}}
.key i{{display:inline-block;width:22px;height:14px;border:1.4px solid var(--ink);
border-radius:3px;background:var(--task)}}
.key i.auto{{border:2.5px solid var(--grease);background:var(--auto)}}
.key i.back{{border:0;border-top:2px dashed var(--grease);height:0;border-radius:0}}

/* Candidates: a ranked list with the saving as a bar. */
.cands{{list-style:none;margin:24px 0 0;padding:0;counter-reset:c}}
.cands li{{display:grid;grid-template-columns:40px minmax(0,1fr) 220px;gap:4px 24px;
padding:20px 0;border-top:1px solid var(--rule)}}
.cands li:last-child{{border-bottom:1px solid var(--rule)}}
.cands .rank{{font-size:24px;font-weight:800;line-height:1.1;font-variant-numeric:tabular-nums}}
.cands h3{{font-size:18px;line-height:1.35;max-width:52ch}}
.cands .kind{{font-size:13px;color:var(--ink-2);margin-top:2px}}
.cands .fix{{margin-top:8px;max-width:64ch;color:var(--ink-2)}}
.cands .save{{text-align:right;min-width:0}}
.cands .save b{{display:block;font-size:24px;font-weight:800;line-height:1.1;
font-variant-numeric:tabular-nums}}
.cands .save span{{font-size:13px;color:var(--ink-2)}}
.bar{{height:10px;background:var(--track);margin-top:10px;position:relative}}
.bar i{{position:absolute;left:0;top:0;bottom:0;background:var(--grease)}}

.scroll{{overflow-x:auto;margin-top:24px}}
table{{border-collapse:collapse;width:100%;font-size:13px;line-height:1.45}}
th,td{{text-align:left;padding:10px 12px 10px 0;border-bottom:1px solid var(--rule);
vertical-align:top}}
th{{font-weight:600;color:var(--ink-2);border-bottom-color:var(--ink)}}
td.step{{font-size:14px;min-width:200px}}
td.sys{{white-space:nowrap}}
tr.repeat td{{color:var(--ink-2)}}
td.mark{{color:var(--grease-text);font-weight:700;white-space:nowrap}}
.split{{display:inline-flex;width:160px;height:10px;background:var(--track);
vertical-align:middle}}
.split i{{display:block;height:100%;background:var(--ink)}}
.split i.w{{background:var(--grease)}}
.files{{margin:24px 0 0;display:grid;grid-template-columns:minmax(0,220px) minmax(0,1fr);
gap:0 32px;max-width:960px}}
.files dt,.files dd{{padding:12px 0;border-top:1px solid var(--rule);margin:0;min-width:0}}
.files dt{{font-family:{MONO};font-size:13px;overflow-wrap:anywhere;padding-top:15px}}
.files dd{{color:var(--ink-2)}}
.snippet{{display:block;margin-top:16px;padding:12px 16px;background:var(--panel);
border:1px solid var(--rule);overflow-x:auto;white-space:pre;font-size:13px}}
.method{{margin:24px 0 0;display:grid;grid-template-columns:minmax(0,220px) minmax(0,1fr);
gap:0 32px;max-width:960px}}
.method dt,.method dd{{padding:12px 0;border-top:1px solid var(--rule);margin:0}}
.method dt{{font-weight:600}}
.method dd{{color:var(--ink-2);max-width:70ch}}
.warn{{margin-top:16px;padding-left:20px;color:var(--ink-2);font-size:13px}}
.commentary{{max-width:70ch;margin-top:16px;white-space:pre-wrap}}
footer{{margin-top:96px;padding:24px 0 48px;border-top:1px solid var(--rule)}}
.lockup{{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:13px;align-items:baseline}}
.lockup b{{font-weight:700}}
.lockup a{{color:var(--ink-2)}}
footer .small{{margin-top:8px;max-width:70ch}}

@media (max-width:1060px){{
.reel{{width:calc((100% - 52px) * min(var(--n), 5) / 5 + (min(var(--n), 5) - 1) * 8px + 20px)}}
.frames{{grid-template-columns:repeat(min(var(--n), 5),minmax(0,1fr))}}
.figs div{{padding-right:24px;margin-right:24px}}
}}
@media (max-width:760px){{
.figs{{display:grid;grid-template-columns:1fr 1fr;gap:0 24px}}
.figs div{{border-right:0;margin:0;padding:14px 0 16px;border-top:1px solid var(--field-rule)}}
.figs dd{{font-size:36px}}
.cands li{{grid-template-columns:32px minmax(0,1fr)}}
.cands .save{{grid-column:2;text-align:left}}
.process{{grid-template-columns:104px minmax(0,1fr)}}
.names b{{font-size:14px}}
.files,.method{{grid-template-columns:minmax(0,1fr)}}
.files dd,.method dd{{border-top:0;padding-top:0}}
}}
@media (max-width:560px){{
.band{{padding:28px 0 32px}}
h1{{font-size:38px}}
.reel{{width:calc((100% - 36px) * min(var(--n), 3) / 3 + (min(var(--n), 3) - 1) * 8px + 20px)}}
.frames{{grid-template-columns:repeat(min(var(--n), 3),minmax(0,1fr))}}
main section{{padding-top:48px}}
}}
@media (prefers-reduced-motion:reduce){{*{{scroll-behavior:auto}}}}
"""


def _title_html(report: Report) -> str:
    title, hero = report.title, report.hero
    if hero and hero in title:
        i = title.index(hero)
        return (e(title[:i]) + f'<span class="hero">{e(hero)}</span>'
                + e(title[i + len(hero):]))
    return e(title)


def _meta(report: Report) -> str:
    rec = report.log.recording
    name = process_name(report)
    bits = [f"<b>{e(name)}</b>"] if name != rec.source else []
    bits.append(f'<span class="mono">{e(rec.source)}</span>')
    if rec.recorded:
        bits.append(f"recorded {e(rec.recorded)}")
    if rec.recorder:
        bits.append(e(rec.recorder))
    return '<p class="meta">' + "".join(f"<span>{b}</span>" for b in bits) + "</p>"


def _figures(report: Report) -> str:
    return '<dl class="figs">' + "".join(
        f"<div><dt>{e(label)}</dt><dd>{e(value)}</dd></div>"
        for value, label in figures(report)) + "</dl>"


def _frame(st: Step, note: tuple[bool, str] | None) -> str:
    circled, text = note or (False, "")
    loop = ""
    if circled:
        d = grease_loop(50, 50, 47, 46, seed=st.index)
        loop = (f'<svg class="loop" viewBox="0 0 100 100" preserveAspectRatio="none" '
                f'aria-hidden="true"><path d="{d}"/></svg>')
    wait = f'<span class="wait">then {e(fmt_dur(st.wait_after))} wait</span>' \
        if st.wait_after else ""
    note_html = e(text) if text and not text.startswith("then wait") else ""
    desc = f"Step {st.index} at {timecode(st.start)} in {st.app}: {st.label}"
    if text:
        desc += f" ({text})"
    return (f'<li class="frame" aria-label="{e(desc)}"><span class="edge" aria-hidden="true">'
            f'{st.index:02d}  {timecode(st.start)}</span>'
            f'<div class="pic" aria-hidden="true"><b class="app">{e(st.app)}</b>'
            f'<span class="label">{e(st.label)}</span>{wait}{loop}</div>'
            f'<span class="note" aria-hidden="true">{note_html}</span></li>')


def _contact_sheet(report: Report) -> str:
    notes = frame_notes(report)
    rows = []
    for cap, steps in strips(report):
        cap_html = f'<span class="cap">{e(cap)}</span>' if cap else '<span class="cap"> </span>'
        rows.append(f'<div class="reel" style="--n:{len(steps)}">{cap_html}<div class="strip">'
                    '<ol class="frames">'
                    + "".join(_frame(st, notes.get(st.index)) for st in steps)
                    + "</ol></div></div>")
    circled = sum(1 for c, _ in notes.values() if c)
    passes = ""
    if report.loops:
        lp = report.loops[0]
        passes = f" One strip per pass: the same {lp.length} steps, {lp.iterations} times."
    return f"""<section class="sheet" aria-labelledby="sheet-h"><div class="wrap">
<div class="head"><h2 id="sheet-h">The recording, step by step</h2>
<p>{plural(len(report.steps), 'frame', 'frames')}, one per step, with the time it started.{e(passes)}</p></div>
<div class="strips">{''.join(rows)}</div>
<p class="legend"><b>Circled</b>: {plural(circled, 'step', 'steps')} that move data by hand between
systems, the first thing to automate. The marks under each frame say where the data went.</p>
</div></section>"""


def _process(report: Report) -> str:
    lay, svg = swimlanes(report)
    by_lane: dict[str, tuple[int, float]] = {}
    for st in report.steps:
        n, t = by_lane.get(st.app, (0, 0.0))
        by_lane[st.app] = (n + 1, t + st.active)
    names = []
    for lane in lay.lanes:
        n, t = by_lane.get(lane.name, (0, 0.0))
        detail = f"{plural(n, 'step', 'steps')}, {fmt_dur(t)}" if n else "waiting only"
        names.append(f"<li><b>{e(lane.name)}</b><span>{e(detail)}</span></li>")
    tasks = sum(1 for n in lay.nodes if n.kind == "task")
    auto = sum(1 for n in lay.nodes if n.kind == "task" and n.automatable)
    loop = ""
    if report.loops:
        lp = report.loops[0]
        loop = (f" The {lp.length} steps of each pass are drawn once; the dashed line goes back "
                f"for the next item.")
    return f"""<section aria-labelledby="process-h">
<h2 id="process-h">The process, as it is done today</h2>
<p class="lead-in">{tasks} tasks in {plural(len(lay.lanes), 'lane', 'lanes')}, one lane per
system.{e(loop)} {plural(auto, 'task moves', 'tasks move')} data by hand. The same model is in
<span class="mono">process.bpmn</span> for bpmn.io, Camunda Modeler or Signavio.</p>
<div class="process"><ul class="names" aria-hidden="true">{''.join(names)}</ul>
<div class="lanes-scroll" tabindex="0" aria-label="Swimlane diagram, scrolls sideways">{svg}</div></div>
<p class="key" aria-hidden="true"><span><i></i>Task, with its step number and hands-on time</span>
<span><i class="auto"></i>Moves data by hand</span><span><i class="back"></i>Back for the next
item</span></p>
</section>"""


def _candidates(report: Report) -> str:
    if not report.candidates:
        return ('<section aria-labelledby="cand-h"><h2 id="cand-h">Where to automate first</h2>'
                '<p class="lead-in">Nothing stood out: no data moved between systems by hand, '
                "no long waits and no repeated passes.</p></section>")
    runs = report.settings["runs_per_week"]
    top = max(c.saving for c in report.candidates) or 1
    items = []
    for c in report.candidates:
        width = max(2, round(c.saving / top * 100))
        steps = ""
        if c.steps:
            shown = ", ".join(str(i) for i in c.steps[:8]) + ("…" if len(c.steps) > 8 else "")
            steps = f", steps {shown}"
        items.append(
            f'<li><span class="rank">{c.rank}</span><div><h3>{e(c.title)}</h3>'
            f'<p class="kind">{e(KIND_NAMES[c.kind])}, {e(fmt_dur(c.seconds))} a run'
            f'{e(steps)}. {e(c.detail)}</p><p class="fix">{e(c.fix)}</p></div>'
            f'<div class="save"><b>{e(fmt_dur(c.saving))}</b><span>saved per run, '
            f'{c.hours_per_year:g} h a year</span><div class="bar" aria-hidden="true">'
            f'<i style="width:{width}%"></i></div></div></li>')
    return f"""<section aria-labelledby="cand-h">
<h2 id="cand-h">Where to automate first</h2>
<p class="lead-in">Ranked by the time a script, an integration or a bot could plausibly take
off one run. Hours a year assume {runs:g} runs a week for
{report.settings['weeks_per_year']:g} weeks. Together, without counting a second twice:
{e(fmt_dur(report.automatable))} of a {e(fmt_dur(report.duration))} run
({pct(report.automatable_share)}).</p>
<ol class="cands">{''.join(items)}</ol>
</section>"""


def _systems(report: Report) -> str:
    total = max(s.active + s.waiting for s in report.systems) or 1
    rows = []
    for s in report.systems:
        a = s.active / total * 160
        w = s.waiting / total * 160
        rows.append(
            f'<tr><td class="sys"><b>{e(s.name)}</b></td><td class="num">{s.steps}</td>'
            f'<td class="num">{e(fmt_dur(s.active))}</td>'
            f'<td class="num">{e(fmt_dur(s.waiting)) if s.waiting else "–"}</td>'
            f'<td class="num">{s.entries}</td><td><span class="split" aria-hidden="true">'
            f'<i style="width:{a:.0f}px"></i><i class="w" style="width:{w:.0f}px"></i></span>'
            f"</td></tr>")
    return f"""<section aria-labelledby="sys-h">
<h2 id="sys-h">Where the time goes</h2>
<p class="lead-in">Hands-on time in ink, waiting in orange. Switched in counts how often the
work came back to a system.</p>
<div class="scroll"><table><thead><tr><th>System</th><th class="num">Steps</th>
<th class="num">Hands-on</th><th class="num">Waiting</th><th class="num">Switched in</th>
<th>Time</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
</section>"""


def _steps(report: Report) -> str:
    notes = frame_notes(report)
    rows = []
    for st in report.steps:
        cls = ' class="repeat"' if st.iteration >= 2 else ""
        mark = notes.get(st.index, (False, ""))[1]
        if mark.startswith("then wait"):
            mark = ""
        pass_ = f" (pass {st.iteration})" if st.loop else ""
        rows.append(
            f'<tr{cls}><td class="num mono">{st.index}</td><td class="mono">'
            f'{timecode(st.start)}</td><td class="sys">{e(st.app)}</td>'
            f'<td class="step">{e(st.label)}{e(pass_)}</td>'
            f'<td class="num">{e(fmt_dur(st.active))}</td>'
            f'<td class="num">{e(fmt_dur(st.wait_after)) if st.wait_after else ""}</td>'
            f'<td class="mark">{e(mark)}</td></tr>')
    return f"""<section aria-labelledby="steps-h">
<h2 id="steps-h">Every step</h2>
<div class="scroll"><table><thead><tr><th class="num">#</th><th>Time</th><th>System</th>
<th>Step</th><th class="num">Hands-on</th><th class="num">Wait after</th><th>Data</th></tr>
</thead><tbody>{''.join(rows)}</tbody></table></div>
</section>"""


def _transfers(report: Report) -> str:
    if not report.transfers:
        return ""
    rows = []
    for t in report.transfers:
        how = "clipboard" if t.method == "clipboard" else "typed again"
        into = f" as {t.to_field}" if t.to_field and t.to_field != t.field else ""
        rows.append(f'<tr><td class="sys">{e(t.from_app)}</td><td class="sys">{e(t.to_app)}</td>'
                    f"<td>{e(t.field)}{e(into)}</td><td>{how}</td>"
                    f'<td class="mono">{e(t.value)}</td>'
                    f'<td class="num">{t.from_step} to {t.to_step}</td></tr>')
    return f"""<section aria-labelledby="data-h">
<h2 id="data-h">Data moved between systems by hand</h2>
<p class="lead-in">Every value that left one system and was pasted or typed into another.
Use <span class="mono">--hide-values</span> to leave the values out.</p>
<div class="scroll"><table><thead><tr><th>From</th><th>To</th><th>Field</th><th>How</th>
<th>Value</th><th class="num">Steps</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
</section>"""


def _files(report: Report) -> str:
    items = [
        ("process.bpmn", "BPMN 2.0 with diagram layout: one lane per system, loops as a "
                         "gateway, waits as timer events. Opens in bpmn.io and Camunda Modeler."),
        ("process.sop.md", "A standard operating procedure: roles, systems, numbered steps "
                           "with the clicks inside each, where to repeat and where to wait."),
        ("process.json", "Every number on this page, the steps and the swimlane layout. "
                         "Drop it on the offline viewer."),
        ("process.svg", "The share card, 1200 by 630."),
    ]
    rows = "".join(f'<dt>{e(k)}</dt><dd>{e(v)}</dd>' for k, v in items)
    return f"""<section aria-labelledby="files-h">
<h2 id="files-h">Files</h2>
<p class="lead-in">Written next to this report by <span class="mono">--out-dir</span>.</p>
<dl class="files">{rows}</dl>
<code class="snippet">{e(badge_markdown(report))}</code>
</section>"""


def _method(report: Report) -> str:
    s = report.settings
    items = [
        ("Time", f"Each event lasts until the next one. A gap of {s['wait']:g}s or more after "
                 "open, click, submit or send is waiting on that system; everything else is "
                 f"hands-on. Gaps over {s['idle']:g}s are pauses and are not counted."),
        ("Steps", "Events in one window until the app or window changes, a submit or send "
                  "ends the unit of work, or a wait happens."),
        ("Handoffs", "Moving to the next step in a different app. A change of actor or a "
                     "send to someone is a people handoff."),
        ("Data moved by hand", "A copy in one app pasted in another (clipboard), or a value "
                               "typed that was already on screen in another app (typed again)."),
        ("Repeated passes", "The longest block of steps repeated back to back, comparing app, "
                            "action and field names with digits masked."),
        ("Savings", "Time per run times a fixed share a tool could remove: 90% for data moved "
                    "by hand, 70% for waiting, 50% for repeated passes and app switching. "
                    "Estimates for ranking, not quotes."),
    ]
    return '<dl class="method">' + "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>"
                                           for k, v in items) + "</dl>"


@enhance_report
def render_html(report: Report) -> str:
    llm = ""
    if report.llm_note:
        llm = (f'<section aria-labelledby="llm"><h2 id="llm">Commentary</h2>'
               f'<p class="lead-in">{e(report.llm_note)}</p>'
               f'<p class="commentary">{e(report.llm_commentary)}</p></section>')
    warnings = ""
    if report.log.warnings:
        warnings = ('<section aria-labelledby="warn"><h2 id="warn">Notes on the input</h2>'
                    '<ul class="warn">' + "".join(f"<li>{e(w)}</li>"
                                                  for w in report.log.warnings[:50])
                    + "</ul></section>")
    name = process_name(report)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta name="color-scheme" content="light dark">
<meta name="generator" content="{TOOL} {__version__}">
<title>{e(report.title)} | {e(name)}</title>
<style>{_css()}</style>
</head>
<body>
<a class="skip" href="#main">Skip to the details</a>
<header class="band"><div class="wrap">
{_meta(report)}
<h1>{_title_html(report)}</h1>
<p class="context">{e(report.context)}</p>
{_figures(report)}
</div></header>
{_contact_sheet(report)}
<main id="main" class="wrap">
{_process(report)}
{_candidates(report)}
{llm}
{_systems(report)}
{_steps(report)}
{_transfers(report)}
{_files(report)}
<section aria-labelledby="method-h"><h2 id="method-h">How it is measured</h2>
<p class="lead-in">Rules and arithmetic, no model: the same log gives the same report every
time.</p>{_method(report)}</section>
{warnings}
</main>
<footer><div class="wrap">
<p class="lockup"><b>{TOOL}</b><span>Part of the PM tools family</span>
<a href="https://{REPO}">{REPO}</a></p>
<p class="small">Generated locally from {e(report.log.recording.source)}. Nothing was uploaded;
this file loads nothing from the network.</p>
</div></footer>
</body>
</html>
"""


__all__ = ["CSP", "FILM", "render_html"]
