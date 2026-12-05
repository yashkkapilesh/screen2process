import json

import pytest

from screen2process.load import (
    InputError,
    load,
    normalize_action,
    parse_text,
    parse_time,
    redact,
)

from helpers import INVOICE, ONBOARDING, write


def test_parse_time_formats():
    assert parse_time(12.5) == (12.5, False)
    assert parse_time("01:02.5") == (62.5, False)
    assert parse_time("1:00:02") == (3602.0, False)
    assert parse_time("3,5") == (3.5, False)
    assert parse_time("2026-12-02T10:00:00Z")[1] is True
    assert parse_time(1764669600000)[1] is True  # epoch milliseconds
    assert parse_time("soon") is None
    assert parse_time(-1) is None
    assert parse_time(True) is None


def test_action_aliases():
    assert normalize_action("Left Click") == "click"
    assert normalize_action("ctrl+v") == "paste"
    assert normalize_action("KeyPress") == "type"
    assert normalize_action("save") == "submit"
    assert normalize_action("loading") == "wait"
    assert normalize_action("mystery") == "click"


def test_loads_example_json():
    log = load(INVOICE)
    assert len(log.events) == 60
    assert log.recording.title == "Vendor invoice entry"
    assert all(e.actor == "AP clerk" for e in log.events)  # recording actor is the default
    assert [e.t for e in log.events] == sorted(e.t for e in log.events)


def test_loads_csv_with_header_aliases(tmp_path):
    p = write(tmp_path, "log.csv", "Timestamp,Application,Window title,Event type,Element,Value\n"
              "00:05,Excel,Book1,KeyPress,Total,42\n00:01,Chrome,Portal,left_click,Login,\n")
    log = load(p)
    assert [e.app for e in log.events] == ["Chrome", "Excel"]  # sorted by time
    assert log.events[1].action == "type" and log.events[1].text == "42"
    assert log.events[1].t == 5.0


def test_iso_times_are_rebased(tmp_path):
    rows = [{"timestamp": "2026-12-02T10:00:30Z", "app": "B"},
            {"timestamp": "2026-12-02T10:00:00Z", "app": "A"}]
    log = parse_text(json.dumps(rows), "x.json")
    assert [(e.app, e.t) for e in log.events] == [("A", 0.0), ("B", 30.0)]


def test_jsonl(tmp_path):
    p = write(tmp_path, "log.jsonl", '{"t": 1, "app": "A"}\n\n{"t": 2, "app": "B"}\n')
    assert len(load(p).events) == 2


def test_bad_rows_become_warnings():
    log = parse_text(json.dumps({"events": [{"t": 1, "app": "A"}, {"app": "B"}, "x",
                                            {"t": 3}]}), "x.json")
    assert len(log.events) == 1
    assert len(log.warnings) == 3


def test_unusable_inputs_raise(tmp_path):
    with pytest.raises(InputError):
        parse_text("{}", "x.json")
    with pytest.raises(InputError):
        parse_text("[{\"app\": \"A\"}]", "x.json")
    with pytest.raises(InputError):
        parse_text("{not json", "x.json")
    with pytest.raises(InputError):
        load(tmp_path / "missing.json")
    mixed = [{"t": "2026-12-02T10:00:00Z", "app": "A"}, {"t": 5, "app": "B"}]
    with pytest.raises(InputError, match="mixes"):
        parse_text(json.dumps(mixed), "x.json")


def test_size_cap(tmp_path, monkeypatch):
    import screen2process.load as L

    monkeypatch.setattr(L, "MAX_EVENTS", 2)
    with pytest.raises(InputError, match="more than"):
        parse_text(json.dumps([{"t": i, "app": "A"} for i in range(3)]), "x.json")


def test_cells_are_capped():
    log = parse_text(json.dumps([{"t": 0, "app": "A" * 2000}]), "x.json")
    assert len(log.events[0].app) == 500


def test_redact_masks_consistently():
    log = parse_text(json.dumps([
        {"t": 0, "app": "Mail", "action": "copy", "text": "ana@example.com"},
        {"t": 2, "app": "CRM", "action": "paste", "text": "ana@example.com",
         "target": "Call Ana on +1 415 555 0134"},
    ]), "x.json")
    redact(log, ["Ana"])
    assert log.events[0].text == "[email]" == log.events[1].text
    assert log.events[1].target == "Call [name] on [phone]"


def test_csv_example_loads():
    log = load(ONBOARDING)
    assert len(log.events) > 20
