"""The deterministic core: event log in, steps, systems, handoffs, waits and ranked automation
candidates out. No model, no randomness: the same log always gives the same report.

Rules, in order:

1. **Time.** Each event lasts until the next one starts (the last one for ``tail`` seconds).
   A gap of ``wait`` seconds or more after an event that hands control to the computer
   (open, click, submit, send, switch, or an explicit ``wait`` event) is *waiting on that
   system*; every other second is hands-on time. Gaps over ``idle`` seconds are pauses and are
   not counted at all.
2. **Steps.** Consecutive events form one step until the app or window changes, a submit or
   send ends the unit of work, a wait happens, or an annotator's ``step`` label changes.
3. **Kind and label.** A step's kind is its strongest action (``KIND_ORDER``); its label is
   built from a template for that kind, the field names and the window ("Copy vendor ID from
   INV-2291.pdf").
4. **Handoffs.** Moving from one step to the next in a different app is a system handoff; a
   change of actor, or a send to someone, is a people handoff.
5. **Transfers.** A copy in one app followed by a paste in another is a clipboard transfer.
   Typing a value (3+ characters, with a digit or 6+ characters long) that was already seen in
   a different app is re-keying.
6. **Loops.** Step signatures (app, kind, field names with digits masked) are searched for the
   longest run of a block repeated back to back (at least 4 steps covered).
7. **Candidates.** Clipboard bridges and re-keying per system pair, loops, waits per system
   and app switching. Each gets the time it takes per run, a fixed share a tool could
   plausibly remove (``FRACTION``), the saving per run and per year. Ranked by saving.
"""

from __future__ import annotations

import itertools
import re
from collections import OrderedDict
from dataclasses import dataclass

from .models import Candidate, Event, Log, Loop, Report, Step, System, Transfer, Wait

#: A step's kind is the first of these that occurs in it.
KIND_ORDER = ("submit", "send", "paste", "type", "copy", "read", "open", "click", "scroll",
              "switch")
#: Waiting after these actions is the computer's time, not the person's.
SYSTEM_TRIGGERS = frozenset({"open", "click", "submit", "send", "switch", "wait"})
#: Actions that end a step.
STEP_ENDERS = frozenset({"submit", "send"})
#: Share of a pattern's time a script, integration or bot could plausibly remove.
FRACTION = {"bridge": 0.9, "rekey": 0.9, "wait": 0.7, "loop": 0.5, "switching": 0.5}
#: Seconds of re-orientation per app switch (used only for the switching candidate).
SWITCH_COST = 2.0

KIND_NAMES = {"bridge": "Copy-paste bridge", "rekey": "Re-keying", "wait": "Waiting",
              "loop": "Repetition", "switching": "App switching"}


@dataclass
class Options:
    wait: float = 8.0
    idle: float = 300.0
    tail: float = 2.0
    runs_per_week: float = 50.0
    weeks_per_year: float = 48.0
    process: str = ""  # what the process is called in the finding
    max_loop_len: int = 12


# --------------------------------------------------------------------------- formatting


def fmt_dur(seconds: float) -> str:
    """42 -> '42s', 324 -> '5m 24s', 300 -> '5m', 4500 -> '1h 15m'."""
    s = round(seconds)
    if s < 60:
        return f"{s}s"
    if s < 3600:
        m, r = divmod(s, 60)
        return f"{m}m {r}s" if r else f"{m}m"
    h, r = divmod(s, 3600)
    m = round(r / 60)
    return f"{h}h {m}m" if m else f"{h}h"


def timecode(seconds: float) -> str:
    """Film-style timecode, rounded: 83.4 -> '01:23', 3725 -> '1:02:05'."""
    s = round(seconds)
    h, r = divmod(s, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def join_words(items: list[str], limit: int = 3) -> str:
    items = list(items)
    if len(items) > limit:
        items = [*items[:limit], f"{len(items) - limit} more"]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def short_window(window: str, limit: int = 40, app: str = "") -> str:
    """Drop a trailing "| App" or "- App" and cap the length."""
    w = window.strip()
    for sep in (" | ", " - ", " — "):
        if app and w.lower().endswith(f"{sep}{app}".lower()) and len(w) > len(sep + app):
            w = w[: -len(sep + app)]
    if len(w) > limit:
        w = w[: limit - 1].rstrip() + "…"
    return w


def _lower_first(text: str) -> str:
    if len(text) > 1 and text[0].isupper() and not text[1].isupper():
        return text[0].lower() + text[1:]
    return text


# --------------------------------------------------------------------------- steps


def step_kind(events: list[Event]) -> str:
    actions = {ev.action for ev in events}
    for kind in KIND_ORDER:
        if kind in actions:
            return kind
    return "click"


def step_label(kind: str, events: list[Event], app: str, window: str) -> str:
    """A short imperative label from a template for the step's kind."""
    if any(ev.step for ev in events):
        return next(ev.step for ev in events if ev.step)

    def fields_of(*actions: str) -> list[str]:
        out: list[str] = []
        for ev in events:
            if ev.action in actions and ev.target and ev.target not in out:
                out.append(ev.target)
        return [_lower_first(f) for f in out]

    win = short_window(window or app, app=app)
    targets = [ev.target for ev in events if ev.action == kind and ev.target]
    if kind == "submit":
        last = next(ev for ev in reversed(events) if ev.action == "submit")
        t = last.target
        verb = last.verb.replace("_", " ")
        if verb in ("upload", "print", "approve") and t:
            return f"{verb.capitalize()} {t}"
        if len(t.split()) >= 2:
            return t
        if t and win.lower().startswith(t.lower()):
            return win
        return f"{t} {win}" if t else f"Submit {win}"
    if kind == "send":
        to = targets[-1] if targets else ""
        if to.lower().startswith(("send", "submit", "reply", "share")):
            return to
        return f"Send message to {to}" if to else f"Send from {win}"
    if kind == "paste":
        return f"Paste {join_words(fields_of('paste'))} into {app}" if fields_of("paste") \
            else f"Paste into {win}"
    if kind == "type":
        f = fields_of("type")
        return f"Type {join_words(f)} in {win}" if f else f"Type in {win}"
    if kind == "copy":
        return f"Copy {join_words(fields_of('copy'))} from {win}" if fields_of("copy") \
            else f"Copy from {win}"
    if kind == "read":
        f = fields_of("read")
        return f"Read {join_words(f)} in {win}" if f else f"Read {win}"
    if kind == "open":
        return f"Open {targets[-1]}" if targets else f"Open {win}"
    if kind == "click":
        return f"Click {targets[0]}" if targets else f"Work in {win}"
    if kind == "scroll":
        return f"Review {win}"
    return f"Switch to {app}"


_DIGITS = re.compile(r"\d+")


def signature(app: str, kind: str, events: list[Event]) -> tuple[str, ...]:
    """What makes two steps 'the same step' for loop detection (digits masked)."""
    fields = sorted({_DIGITS.sub("#", ev.target.lower()) for ev in events
                     if ev.action in ("copy", "paste", "type", "read") and ev.target})
    return (app.lower(), kind, *fields)


def _spans(events: list[Event], opt: Options) -> list[float]:
    spans = []
    for i, ev in enumerate(events):
        if i + 1 < len(events):
            spans.append(max(0.0, events[i + 1].t - ev.t))
        else:
            spans.append(max(opt.tail, ev.duration))
    return spans


def segment(log: Log, opt: Options) -> tuple[list[Step], float]:
    """Split the log into steps. Returns (steps, paused seconds not counted)."""
    events = log.events
    spans = _spans(events, opt)
    steps: list[Step] = []
    group: list[Event] = []
    active = 0.0
    paused = 0.0

    def close(wait: float = 0.0, on: str = "") -> None:
        nonlocal group, active
        if not group:
            if wait and steps:  # an explicit wait with no step of its own
                steps[-1].wait_after += wait
                steps[-1].wait_on = steps[-1].wait_on or on
            return
        first = group[0]
        kind = step_kind(group)
        last_t = group[-1].t
        steps.append(Step(
            index=len(steps) + 1, app=first.app, window=first.window, actor=first.actor,
            kind=kind, label=step_label(kind, group, first.app, first.window),
            start=first.t, end=last_t, active=round(active, 3), wait_after=round(wait, 3),
            wait_on=on if wait else "", events=group,
            signature=signature(first.app, kind, group),
            frame=next((ev.frame for ev in group if ev.frame), ""),
        ))
        group, active = [], 0.0

    for ev, span in zip(events, spans, strict=True):
        if span > opt.idle:
            paused += span
            log.warnings.append(f"paused {fmt_dur(span)} at {timecode(ev.t)}, not counted")
            span = 0.0
        if group and (ev.app != group[-1].app or ev.window != group[-1].window
                      or (ev.step or "") != (group[-1].step or "")):
            close()
        if ev.action == "wait":
            close(span, ev.app)
            continue
        group.append(ev)
        if span >= opt.wait and ev.action in SYSTEM_TRIGGERS:
            close(span, ev.app)
        else:
            active += span
            if ev.action in STEP_ENDERS:
                close()
    close()
    for st in steps:
        st.end = round(st.start + st.active, 3)
    return steps, paused


# --------------------------------------------------------------------------- patterns


def _norm_value(text: str) -> str:
    return " ".join(text.lower().split())


def _keyable(value: str) -> bool:
    return len(value) >= 3 and (any(c.isdigit() for c in value) or len(value) >= 6) \
        and value not in ("[value]", "[email]", "[phone]", "[name]")


def find_transfers(steps: list[Step]) -> list[Transfer]:
    out: list[Transfer] = []
    clip: tuple[str, str, str, int] | None = None  # value, field, app, step
    seen: list[tuple[str, str, int]] = []  # normalized value, app, step
    for st in steps:
        for ev in st.events:
            value = _norm_value(ev.text)
            if ev.action == "copy":
                clip = (ev.text, ev.target, ev.app, st.index)
            elif ev.action == "paste" and clip and clip[2] != ev.app:
                out.append(Transfer(value=clip[0] or ev.text, field=clip[1] or ev.target,
                                    from_app=clip[2], to_app=ev.app, from_step=clip[3],
                                    to_step=st.index, method="clipboard",
                                    to_field=ev.target))
            elif ev.action == "type" and _keyable(value):
                for v, app, idx in reversed(seen):
                    if v == value and app != ev.app:
                        out.append(Transfer(value=ev.text, field=ev.target, from_app=app,
                                            to_app=ev.app, from_step=idx, to_step=st.index,
                                            method="rekey", to_field=ev.target))
                        break
            if value and ev.action in ("copy", "paste", "type", "read"):
                seen.append((value, ev.app, st.index))
    return out


def find_loops(steps: list[Step], max_len: int = 12) -> list[Loop]:
    sigs = [st.signature for st in steps[:3000]]
    found: list[tuple[int, int, int]] = []  # start (0-based), length, iterations

    def search(lo: int, hi: int) -> None:
        best: tuple[int, int, int] | None = None
        for length in range(1, min(max_len, (hi - lo) // 2) + 1):
            i = lo
            while i + 2 * length <= hi:
                k = 1
                while i + (k + 1) * length <= hi and \
                        sigs[i + k * length:i + (k + 1) * length] == sigs[i:i + length]:
                    k += 1
                cover = length * k
                if k >= 2 and cover >= 4 and (length >= 2 or k >= 4) and \
                        (best is None or cover > best[1] * best[2]):
                    best = (i, length, k)
                i += 1
        if best is None:
            return
        start, length, k = best
        found.append(best)
        search(lo, start)
        search(start + length * k, hi)

    search(0, len(sigs))
    loops = []
    for n, (start, length, k) in enumerate(sorted(found), 1):
        span = steps[start:start + length * k]
        loops.append(Loop(id=n, first_step=start + 1, length=length, iterations=k,
                          seconds=round(sum(s.active + s.wait_after for s in span), 3)))
        for j, st in enumerate(span):
            st.loop = n
            st.iteration = j // length + 1
    return loops


def _systems(steps: list[Step]) -> list[System]:
    acc: OrderedDict[str, System] = OrderedDict()
    prev = ""
    for st in steps:
        sy = acc.setdefault(st.app, System(name=st.app, steps=0, active=0.0, waiting=0.0,
                                           entries=0))
        sy.steps += 1
        sy.active += st.active
        if st.app != prev:
            sy.entries += 1
        prev = st.app
        if st.wait_after:
            w = acc.setdefault(st.wait_on or st.app, System(
                name=st.wait_on or st.app, steps=0, active=0.0, waiting=0.0, entries=0))
            w.waiting += st.wait_after
    return list(acc.values())


def _hours(saving: float, opt: Options) -> float:
    return round(saving * opt.runs_per_week * opt.weeks_per_year / 3600, 1)


def _candidate(kind: str, title: str, detail: str, fix: str, systems: list[str],
               steps: list[int], occurrences: int, seconds: float, opt: Options) -> Candidate:
    saving = seconds * FRACTION[kind]
    return Candidate(rank=0, kind=kind, title=title, detail=detail, fix=fix, systems=systems,
                     steps=sorted(set(steps)), occurrences=occurrences,
                     seconds=round(seconds, 3), fraction=FRACTION[kind],
                     saving=round(saving, 3), hours_per_year=_hours(saving, opt))


def find_candidates(steps: list[Step], transfers: list[Transfer], loops: list[Loop],
                    handoffs: int, opt: Options) -> list[Candidate]:
    by_index = {st.index: st for st in steps}
    out: list[Candidate] = []
    pairs: OrderedDict[tuple[str, str, str], list[Transfer]] = OrderedDict()
    for tr in transfers:
        pairs.setdefault((tr.method, tr.from_app, tr.to_app), []).append(tr)
    for (method, a, b), trs in pairs.items():
        idx = sorted({t.from_step for t in trs} | {t.to_step for t in trs}) \
            if method == "clipboard" else sorted({t.to_step for t in trs})
        seconds = sum(by_index[i].active for i in idx)
        fields: list[str] = []
        for t in trs:
            f = _lower_first(t.field) if t.field else "a value"
            if f not in fields:
                fields.append(f)
        what = join_words(fields)
        n = len(trs)
        if method == "clipboard":
            out.append(_candidate(
                "bridge", f"Copy {what} from {a} into {b}",
                f"{n} values moved by clipboard across {len(idx)} steps.",
                f"Capture the fields once and post them to {b}: an import template, an "
                f"integration, or a bot that reads {a} and fills {b}.",
                [a, b], idx, n, seconds, opt))
        else:
            out.append(_candidate(
                "rekey", f"Re-type {what} from {a} into {b}",
                f"{n} values typed by hand that were already on screen in {a}.",
                f"Let {b} pull the value from {a} (a lookup, an export or a shared field) "
                "instead of typing it again.", [a, b], idx, n, seconds, opt))
    covered = {i for c in out for i in c.steps}
    for lp in loops:
        span = [by_index[i] for i in range(lp.first_step, lp.last_step + 1)]
        apps = list(OrderedDict.fromkeys(s.app for s in span))
        # Batching saves the navigation repeated on every pass after the first; time already
        # claimed by a transfer candidate is not counted twice.
        repeat = [s for s in span if s.iteration >= 2 and s.index not in covered]
        out.append(_candidate(
            "loop", f"Repeat the same {lp.length} steps {lp.iterations} times",
            f"Steps {lp.first_step} to {lp.last_step}, one pass per item, "
            f"{fmt_dur(lp.seconds / lp.iterations)} a pass.",
            "Batch the items: work through them in one pass (a bulk upload, a list view or a "
            "mass-change screen) instead of one at a time.",
            apps, [s.index for s in repeat], lp.iterations,
            sum(s.active for s in repeat), opt))
    waits: OrderedDict[str, list[Step]] = OrderedDict()
    for st in steps:
        if st.wait_after:
            waits.setdefault(st.wait_on or st.app, []).append(st)
    for system, sts in waits.items():
        total = sum(s.wait_after for s in sts)
        if total < max(15.0, 2 * opt.wait) and len(sts) < 2:
            continue
        longest = max(s.wait_after for s in sts)
        times = "once" if len(sts) == 1 else f"{len(sts)} times"
        out.append(_candidate(
            "wait", f"Wait for {system} {times}",
            f"{fmt_dur(total)} watching the screen, the longest {fmt_dur(longest)}.",
            f"Run the {system} work in the background with a notification when it is done, "
            "or post in bulk, so nobody watches a spinner.",
            [system], [s.index for s in sts], len(sts), total, opt))
    apps = {st.app for st in steps}
    if handoffs >= 8 and len(apps) >= 2:
        out.append(_candidate(
            "switching", f"Switch between {len(apps)} apps {handoffs} times",
            f"About {SWITCH_COST:g}s to re-orient after each switch.",
            "Put the source and the target side by side, or bring the fields into one screen.",
            sorted(apps), [], handoffs, handoffs * SWITCH_COST, opt))
    out.sort(key=lambda c: (-c.saving, c.kind, c.title))
    for n, c in enumerate(out, 1):
        c.rank = n
    return out


def automatable_seconds(steps: list[Step], candidates: list[Candidate]) -> float:
    """Seconds per run a tool could remove, each second counted once (best fraction wins)."""
    best: dict[int, float] = {}
    wait_steps: set[int] = set()
    for c in candidates:
        if c.kind == "wait":
            wait_steps.update(c.steps)
            continue
        for i in c.steps:
            best[i] = max(best.get(i, 0.0), c.fraction)
    total = 0.0
    for st in steps:
        total += st.active * best.get(st.index, 0.0)
        if st.index in wait_steps:
            total += st.wait_after * FRACTION["wait"]
    return round(total, 3)


# --------------------------------------------------------------------------- finding


def _pct(x: float) -> str:
    return f"{round(x * 100)}%"


def finding(rep: Report, opt: Options) -> tuple[str, str, str]:
    what = opt.process or rep.log.recording.title or "this process"
    what_l = _lower_first(what)
    what_c = what[0].upper() + what[1:] if what else what
    transfer_steps = {t.to_step for t in rep.transfers} | \
        {t.from_step for t in rep.transfers if t.method == "clipboard"}
    by_index = {st.index: st for st in rep.steps}
    t_share = (sum(by_index[i].active for i in transfer_steps) / rep.duration
               if rep.duration else 0.0)
    if t_share >= 0.2:
        hero = _pct(t_share)
        title = f"{hero} of {what_l} is copying data between systems"
    elif rep.wait_share >= 0.25:
        top = max(rep.systems, key=lambda s: s.waiting)
        hero = _pct(rep.wait_share)
        title = f"{hero} of {what_l} is waiting for {top.name}"
    elif rep.loops:
        lp = max(rep.loops, key=lambda lp: lp.seconds)
        hero = f"{lp.iterations} times"
        title = f"{what_c} repeats the same {lp.length} steps {hero}"
    else:
        hero = f"{len(rep.steps)} steps"
        title = f"{what_c} takes {hero} across {len(rep.systems)} systems"
    n_sys = len([s for s in rep.systems if s.steps])
    parts = [f"A {fmt_dur(rep.duration)} recording: {len(rep.steps)} steps across "
             f"{n_sys} {'system' if n_sys == 1 else 'systems'}, "
             f"{rep.handoffs} {'handoff' if rep.handoffs == 1 else 'handoffs'}"
             + (f" and {fmt_dur(rep.waiting)} waiting." if rep.waiting else ".")]
    if rep.automatable >= 1:
        hours = _hours(rep.automatable, opt)
        parts.append(f"A script or integration could take over about "
                     f"{fmt_dur(rep.automatable)} of every run, {hours:g} hours a year at "
                     f"{opt.runs_per_week:g} runs a week.")
    return title, hero, " ".join(parts)


# --------------------------------------------------------------------------- entry point


def analyze(log: Log, opt: Options | None = None) -> Report:
    opt = opt or Options()
    steps, paused = segment(log, opt)
    if not steps:
        raise ValueError("the log has no steps (only wait events?)")
    transfers = find_transfers(steps)
    loops = find_loops(steps, opt.max_loop_len)
    handoffs = sum(1 for a, b in itertools.pairwise(steps) if a.app != b.app)
    people: list[tuple[int, str, str]] = []
    for a, b in itertools.pairwise(steps):
        if a.actor and b.actor and a.actor != b.actor:
            people.append((b.index, a.actor, b.actor))
    for st in steps:
        if st.kind == "send":
            to = next((ev.target for ev in st.events if ev.action == "send" and ev.target), "")
            if to and not to.lower().startswith(("send", "submit", "reply", "share")):
                people.append((st.index, st.actor or "the recorder", to))
    people.sort()
    candidates = find_candidates(steps, transfers, loops, handoffs, opt)
    waits = [Wait(after_step=st.index, seconds=st.wait_after, on=st.wait_on or st.app)
             for st in steps if st.wait_after]
    active = round(sum(st.active for st in steps), 3)
    waiting = round(sum(st.wait_after for st in steps), 3)
    rep = Report(
        log=log, steps=steps, systems=_systems(steps), transfers=transfers, waits=waits,
        loops=loops, candidates=candidates, handoffs=handoffs, people_handoffs=people,
        duration=round(active + waiting, 3), active=active, waiting=waiting,
        automatable=automatable_seconds(steps, candidates), title="", hero="", context="",
        settings={"wait": opt.wait, "idle": opt.idle, "tail": opt.tail,
                  "runs_per_week": opt.runs_per_week, "weeks_per_year": opt.weeks_per_year,
                  "paused": round(paused, 3), "process": opt.process},
    )
    rep.title, rep.hero, rep.context = finding(rep, opt)
    return rep


def hide_values(rep: Report) -> None:
    """Replace every typed, copied, pasted or read value with "[value]" (after analysis, so
    transfers are still found)."""
    for st in rep.steps:
        for ev in st.events:
            if ev.text:
                ev.text = "[value]"
    for tr in rep.transfers:
        tr.value = "[value]"
    rep.settings["values_hidden"] = True
