import pytest

from screen2process.engine import (
    FRACTION,
    Options,
    find_loops,
    fmt_dur,
    hide_values,
    join_words,
    segment,
    timecode,
)
from screen2process.load import build_log

from helpers import ev, example_report, report_of


def test_formatting():
    assert fmt_dur(42) == "42s"
    assert fmt_dur(324) == "5m 24s"
    assert fmt_dur(300) == "5m"
    assert fmt_dur(4500) == "1h 15m"
    assert timecode(83.4) == "01:23"
    assert timecode(3725) == "1:02:05"
    assert join_words(["a"]) == "a"
    assert join_words(["a", "b", "c"]) == "a, b and c"
    assert join_words(list("abcde")) == "a, b, c and 2 more"


def test_steps_split_on_window_change_and_submit():
    rep = report_of([
        ev(0, "CRM", "click", "Leads", "New"),
        ev(2, "CRM", "type", "Leads", "Name", "Acme"),
        ev(4, "CRM", "submit", "Leads", "Save"),
        ev(6, "CRM", "click", "Leads", "Next"),
        ev(8, "Mail", "read", "Inbox", "Subject"),
    ])
    assert [s.kind for s in rep.steps] == ["submit", "click", "read"]
    assert rep.steps[0].label == "Save Leads"
    assert rep.steps[0].active == 6.0
    assert rep.handoffs == 1


def test_waits_after_system_actions_only():
    rep = report_of([
        ev(0, "ERP", "submit", target="Post"),
        ev(30, "ERP", "type", target="Note", text="checking the figures"),
        ev(60, "ERP", "read", target="Doc"),
    ])
    assert rep.waiting == 30.0  # after submit: the system's time
    assert rep.active == 32.0  # 30s of typing/reading is the person's time, plus the tail
    assert rep.waits[0].on == "ERP"
    assert rep.steps[0].wait_after == 30.0


def test_explicit_wait_event():
    rep = report_of([ev(0, "ERP", "type", target="A", text="1"),
                     ev(2, "ERP", "wait", duration=12), ev(14, "ERP", "read", target="B")])
    assert rep.waiting == 12.0
    assert len(rep.steps) == 2


def test_long_pause_is_not_counted():
    log = build_log([ev(0, "A", "type", target="x"), ev(1000, "A", "type", target="y")], {})
    steps, paused = segment(log, Options())
    assert paused == 1000.0
    assert sum(s.active for s in steps) == 2.0
    assert any("paused" in w for w in log.warnings)


def test_clipboard_transfer_between_apps_only():
    rep = report_of([
        ev(0, "PDF", "copy", target="Invoice no", text="INV-1"),
        ev(2, "PDF", "paste", target="Search", text="INV-1"),  # same app: not a transfer
        ev(4, "ERP", "paste", target="Reference", text="INV-1"),
    ])
    assert len(rep.transfers) == 1
    t = rep.transfers[0]
    assert (t.method, t.from_app, t.to_app, t.field, t.to_field) == \
        ("clipboard", "PDF", "ERP", "Invoice no", "Reference")


def test_rekey_detection():
    rep = report_of([
        ev(0, "ERP", "read", target="Document number", text="5100004471"),
        ev(3, "Excel", "type", target="Doc", text="5100004471"),
        ev(6, "Excel", "type", target="Status", text="ok"),  # too short to count
    ])
    assert [(t.method, t.from_app, t.to_app) for t in rep.transfers] == \
        [("rekey", "ERP", "Excel")]
    assert rep.candidates[0].kind == "rekey"


def test_loop_detection_masks_digits():
    rows = []
    t = 0
    for n in range(3):
        rows += [ev(t, "Mail", "open", target=f"INV-{n}.pdf"),
                 ev(t + 3, "PDF", "copy", target=f"Amount {n}", text=str(100 + n)),
                 ev(t + 6, "ERP", "paste", target="Amount", text=str(100 + n))]
        t += 9
    rep = report_of(rows)
    assert len(rep.loops) == 1
    lp = rep.loops[0]
    assert (lp.first_step, lp.length, lp.iterations) == (1, 3, 3)
    assert [s.iteration for s in rep.steps] == [1, 1, 1, 2, 2, 2, 3, 3, 3]


def test_no_loop_for_two_short_repeats():
    rep = report_of([ev(0, "A", "type", target="x"), ev(2, "B", "type", target="y"),
                     ev(4, "A", "type", target="x")])
    assert rep.loops == []
    assert find_loops(rep.steps) == []


def test_candidates_ranked_by_saving():
    rep = example_report()
    savings = [c.saving for c in rep.candidates]
    assert savings == sorted(savings, reverse=True)
    assert [c.rank for c in rep.candidates] == list(range(1, len(rep.candidates) + 1))
    for c in rep.candidates:
        assert c.saving == pytest.approx(c.seconds * FRACTION[c.kind], abs=1e-3)


def test_example_numbers():
    rep = example_report()
    assert len(rep.steps) == 34
    assert rep.handoffs == 27
    assert [s.name for s in rep.systems] == ["SAP GUI", "Outlook", "Acrobat", "Excel", "Teams"]
    assert rep.waiting == 89.0
    assert rep.duration == pytest.approx(325.8)
    assert (rep.loops[0].first_step, rep.loops[0].length, rep.loops[0].iterations) == (3, 10, 3)
    top = rep.candidates[0]
    assert top.kind == "bridge" and top.systems == ["Acrobat", "SAP GUI"]
    assert top.title == "Copy vendor ID, invoice number and total amount from Acrobat into SAP GUI"
    assert rep.title == "47% of vendor invoice entry is copying data between systems"
    assert rep.hero == "47%"
    assert rep.people_handoffs == [(34, "AP clerk", "Approver")]


def test_automatable_never_exceeds_duration():
    rep = example_report()
    assert 0 < rep.automatable <= rep.duration
    assert rep.automatable <= sum(c.saving for c in rep.candidates)


def test_deterministic():
    a, b = example_report(), example_report()
    assert a.title == b.title and a.context == b.context
    assert [c.title for c in a.candidates] == [c.title for c in b.candidates]


def test_finding_falls_back_to_waiting_and_steps():
    rep = report_of([ev(0, "ERP", "submit", target="Run"), ev(40, "ERP", "read", target="X")])
    assert rep.title == "95% of this process is waiting for ERP"
    rep = report_of([ev(0, "A", "click", target="Go"), ev(3, "B", "click", target="Go")],
                    process="Login")
    assert rep.title == "Login takes 2 steps across 2 systems"


def test_annotator_step_labels_group_events():
    rep = report_of([ev(0, "A", "click", step="Find customer"),
                     ev(2, "A", "type", target="q", step="Find customer"),
                     ev(4, "A", "click", step="Open order")])
    assert [s.label for s in rep.steps] == ["Find customer", "Open order"]


def test_hide_values():
    rep = example_report()
    hide_values(rep)
    assert all(t.value == "[value]" for t in rep.transfers)
    assert all(e.text in ("", "[value]") for s in rep.steps for e in s.events)
    assert rep.transfers  # still found
