"""Small builders shared by the tests."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from screen2process.engine import Options, analyze
from screen2process.load import build_log, load
from screen2process.models import Report

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
INVOICE = EXAMPLES / "invoice-entry.json"
ONBOARDING = EXAMPLES / "customer-onboarding.csv"


def ev(t: float, app: str, action: str = "click", window: str = "", target: str = "",
       text: str = "", **kw: Any) -> dict[str, Any]:
    d: dict[str, Any] = {"t": t, "app": app, "action": action, "window": window or app}
    if target:
        d["target"] = target
    if text:
        d["text"] = text
    d.update(kw)
    return d


def report_of(rows: list[dict[str, Any]], **opts: Any) -> Report:
    return analyze(build_log(rows, {}, "t.json"), Options(**opts))


def example_report() -> Report:
    return analyze(load(INVOICE))


def write(tmp: Path, name: str, text: str) -> Path:
    p = tmp / name
    p.write_text(text, encoding="utf-8")
    return p
