"""Read an event log: JSON (``{"events": [...]}`` or a bare list), JSON Lines or CSV.

Every input is untrusted. Files are capped at ``MAX_BYTES`` and ``MAX_EVENTS``, every cell at
``MAX_CELL`` characters, nothing is evaluated, and unreadable rows become warnings.

Field names are matched loosely (see ``ALIASES``) so exports from different recorders work:
``timestamp``, ``Application``, ``Window title``, ``Event type`` and ``Value`` are all fine.
Times may be seconds (``12.5``), clock offsets (``01:02.5``, ``00:01:02``), epoch seconds or
milliseconds, or ISO 8601 timestamps; they are made relative to the first event.
"""

from __future__ import annotations

import csv
import io
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from .models import ACTIONS, Event, Log, Recording

MAX_BYTES = 10 * 1024 * 1024
MAX_EVENTS = 50_000
MAX_CELL = 500


class InputError(ValueError):
    """The file cannot be used at all (as opposed to a skipped row, which is a warning)."""


ALIASES: dict[str, tuple[str, ...]] = {
    "t": ("t", "time", "timestamp", "ts", "offset", "elapsed", "seconds", "at", "start",
          "timecode", "time_s", "t_s"),
    "app": ("app", "application", "process", "program", "system", "app_name", "exe"),
    "window": ("window", "title", "window_title", "screen", "page", "view", "tab", "url"),
    "action": ("action", "event", "event_type", "type", "kind", "verb", "activity"),
    "target": ("target", "element", "field", "control", "label", "selector", "object",
               "button", "name"),
    "text": ("text", "value", "input", "clipboard", "content", "data"),
    "actor": ("actor", "user", "role", "person", "who", "lane"),
    "duration": ("duration", "wait", "length", "duration_s", "seconds_waited"),
    "step": ("step", "step_name", "annotation", "task"),
    "frame": ("frame", "screenshot", "image", "thumbnail", "frame_path"),
}

ACTION_ALIASES: dict[str, str] = {
    "left_click": "click", "double_click": "click", "right_click": "click",
    "mouse_click": "click", "tap": "click", "select": "click", "check": "click",
    "choose": "click", "press": "click",
    "keypress": "type", "keys": "type", "input": "type", "keyboard": "type", "fill": "type",
    "enter_text": "type", "set_value": "type", "edit": "type", "write": "type",
    "ctrl_c": "copy", "cmd_c": "copy", "clipboard_copy": "copy",
    "ctrl_v": "paste", "cmd_v": "paste", "clipboard_paste": "paste",
    "navigate": "open", "launch": "open", "start": "open", "goto": "open", "load": "open",
    "open_file": "open", "download": "open", "attach": "open",
    "focus": "switch", "activate": "switch", "alt_tab": "switch",
    "save": "submit", "post": "submit", "confirm": "submit", "ok": "submit",
    "approve": "submit", "move": "submit", "upload": "submit", "print": "submit",
    "send_message": "send", "email": "send", "reply": "send", "share": "send",
    "view": "read", "look": "read", "inspect": "read", "check_value": "read", "hover": "read",
    "idle": "wait", "loading": "wait", "spinner": "wait", "busy": "wait",
    "wheel": "scroll", "page_down": "scroll",
}

_CLOCK = re.compile(r"^(?:(\d+):)?(\d{1,2}):(\d{1,2}(?:[.,]\d+)?)$")
_KEY = re.compile(r"[^a-z0-9]+")


def _key(name: str) -> str:
    return _KEY.sub("_", str(name).strip().lower()).strip("_")


def _cell(value: Any) -> str:
    if value is None:
        return ""
    text = " ".join(str(value).split())
    return text[:MAX_CELL]


def normalize_action(raw: str) -> str:
    """Map a recorder's action name onto one of ``models.ACTIONS`` (default ``click``)."""
    k = _key(raw)
    if k in ACTIONS:
        return k
    if k in ACTION_ALIASES:
        return ACTION_ALIASES[k]
    for word in k.split("_"):
        if word in ACTIONS:
            return word
        if word in ACTION_ALIASES:
            return ACTION_ALIASES[word]
    return "click"


def parse_time(raw: Any) -> tuple[float, bool] | None:
    """Return (value, absolute) where absolute values are epoch-like and need rebasing."""
    if raw is None or raw == "":
        return None
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int | float):
        v = float(raw)
    else:
        text = str(raw).strip()
        m = _CLOCK.match(text)
        if m:
            h = int(m.group(1) or 0)
            return h * 3600 + int(m.group(2)) * 60 + float(m.group(3).replace(",", ".")), False
        try:
            v = float(text.replace(",", ".") if text.count(",") == 1 and "." not in text
                      else text)
        except ValueError:
            try:
                dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
            except ValueError:
                return None
            return dt.timestamp(), True
    if v != v or v in (float("inf"), float("-inf")) or v < 0:
        return None
    if v > 1e11:  # epoch milliseconds
        return v / 1000.0, True
    if v > 1e8:  # epoch seconds
        return v, True
    return v, False


def _field(row: dict[str, Any], name: str) -> Any:
    for alias in ALIASES[name]:
        if alias in row and row[alias] not in (None, ""):
            return row[alias]
    return None


def _rows_from_json(data: Any) -> tuple[list[Any], dict[str, Any]]:
    if isinstance(data, list):
        return data, {}
    if isinstance(data, dict):
        meta = data.get("recording") if isinstance(data.get("recording"), dict) else {}
        for key in ("events", "steps", "actions", "log", "items"):
            if isinstance(data.get(key), list):
                return data[key], meta
    raise InputError("JSON must be a list of events or an object with an \"events\" list")


def _rows_from_csv(text: str) -> list[dict[str, Any]]:
    sample = text[:4096]
    try:
        dialect: Any = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    if not reader.fieldnames:
        raise InputError("the CSV has no header row")
    return list(reader)


def parse_text(text: str, name: str = "events") -> Log:
    """Parse event-log text. ``name`` decides the format by extension and labels warnings."""
    if len(text.encode("utf-8", "ignore")) > MAX_BYTES:
        raise InputError(f"{name} is larger than {MAX_BYTES // (1024 * 1024)} MiB")
    text = text.lstrip("﻿")
    lower = name.lower()
    meta: dict[str, Any] = {}
    stripped = text.lstrip()
    if lower.endswith((".jsonl", ".ndjson")):
        rows: list[Any] = []
        for n, line in enumerate(text.splitlines(), 1):
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    raise InputError(f"{name} line {n}: invalid JSON ({exc.msg})") from None
    elif lower.endswith(".json") or stripped.startswith(("{", "[")):
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise InputError(f"{name}: invalid JSON at line {exc.lineno} ({exc.msg})") from None
        rows, meta = _rows_from_json(data)
    else:
        rows = _rows_from_csv(text)
    if len(rows) > MAX_EVENTS:
        raise InputError(f"{name} has more than {MAX_EVENTS:,} events")
    return build_log(rows, meta, name)


def build_log(rows: list[Any], meta: dict[str, Any], name: str = "events") -> Log:
    warnings: list[str] = []
    parsed: list[tuple[float, bool, int, dict[str, Any]]] = []
    for n, raw in enumerate(rows, 1):
        if not isinstance(raw, dict):
            warnings.append(f"event {n}: not an object, skipped")
            continue
        row = {_key(k): v for k, v in raw.items() if isinstance(k, str)}
        tv = parse_time(_field(row, "t"))
        if tv is None:
            warnings.append(f"event {n}: no readable time, skipped")
            continue
        if not _cell(_field(row, "app")):
            warnings.append(f"event {n}: no app or system name, skipped")
            continue
        parsed.append((tv[0], tv[1], n, row))
    if not parsed:
        raise InputError(f"{name} has no usable events (each needs a time and an app)")
    if len({absolute for _, absolute, _, _ in parsed}) > 1:
        raise InputError(f"{name} mixes clock times with offsets; use one kind of time")
    parsed.sort(key=lambda p: (p[0], p[2]))
    base = parsed[0][0] if parsed[0][1] else 0.0
    events: list[Event] = []
    for i, (tv, _, _, row) in enumerate(parsed):
        dur = parse_time(_field(row, "duration"))
        raw_action = _cell(_field(row, "action")) or "click"
        events.append(Event(
            t=round(tv - base, 3),
            app=_cell(_field(row, "app")),
            window=_cell(_field(row, "window")),
            action=normalize_action(raw_action),
            verb=_key(raw_action)[:30],
            target=_cell(_field(row, "target")),
            text=_cell(_field(row, "text")),
            actor=_cell(_field(row, "actor")),
            duration=dur[0] if dur and not dur[1] else 0.0,
            step=_cell(_field(row, "step")),
            frame=_cell(_field(row, "frame")),
            index=i,
        ))
    rec = Recording(
        title=_cell(meta.get("title"))[:120], recorded=_cell(meta.get("recorded"))[:40],
        recorder=_cell(meta.get("recorder"))[:80], actor=_cell(meta.get("actor"))[:60],
        source=Path(name).name,
    )
    if rec.actor:
        for ev in events:
            ev.actor = ev.actor or rec.actor
    return Log(events=events, recording=rec, warnings=warnings[:50])


def load(path: str | Path) -> Log:
    p = Path(path)
    if not p.is_file():
        raise InputError(f"{p}: no such file")
    if p.stat().st_size > MAX_BYTES:
        raise InputError(f"{p.name} is larger than {MAX_BYTES // (1024 * 1024)} MiB")
    return parse_text(p.read_text(encoding="utf-8", errors="replace"), p.name)


# --------------------------------------------------------------------------- privacy

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE = re.compile(r"(?<![\w-])\+?\d[\d ()./-]{7,}\d(?![\w-])")


def redact_text(text: str, names: list[str]) -> str:
    text = _EMAIL.sub("[email]", text)
    text = _PHONE.sub(lambda m: "[phone]" if sum(c.isdigit() for c in m.group()) >= 9
                      else m.group(), text)
    for name in names:
        if name:
            text = re.sub(rf"(?i)\b{re.escape(name)}\b", "[name]", text)
    return text


def redact(log: Log, names: list[str] | None = None) -> None:
    """Mask emails, phone numbers and the given names in every field, in place. Masking is
    consistent, so a value copied in one system still matches where it is pasted."""
    names = [n.strip() for n in (names or []) if n.strip()]
    for ev in log.events:
        for attr in ("app", "window", "target", "text", "actor", "step"):
            setattr(ev, attr, redact_text(getattr(ev, attr), names))
    log.recording.title = redact_text(log.recording.title, names)
    log.recording.actor = redact_text(log.recording.actor, names)
