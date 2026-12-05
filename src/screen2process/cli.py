"""Command-line interface: ``screen2process events.json``."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import __version__
from .badge import badge_markdown
from .engine import Options, analyze, hide_values
from .load import InputError, build_log, load, redact
from .models import Report
from .report import FORMATS, render

DEMO = Path(__file__).parent / "demo" / "invoice-entry.json"

EPILOG = """examples:
  screen2process --demo                               keyless demo on the bundled recording
  screen2process events.json                          the as-is process in the terminal
  screen2process events.csv --out-dir process         HTML, BPMN, SOP, JSON, SVG card, badge
  screen2process events.json -f bpmn -o as-is.bpmn    BPMN 2.0 for bpmn.io, Camunda, Signavio
  screen2process events.json -f sop -o sop.md         a standard operating procedure
  screen2process --video rec.mp4 --out-dir process    frames, contact sheet, timeline skeleton
  screen2process --viewer viewer.html                 write the offline web viewer

exit codes: 0 ok, 1 gate failed (--max-automatable / --max-handoffs), 2 usage or input error
"""

OUT_FILES = (("html", "process.html"), ("md", "process.md"), ("json", "process.json"),
             ("svg", "process.svg"), ("text", "process.txt"), ("bpmn", "process.bpmn"),
             ("sop", "process.sop.md"), ("badge", "process.badge.md"))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="screen2process",
        description="Turn a screen recording's event log (click log, recorder export or a "
                    "frames timeline) into the as-is process: steps, systems, handoffs, waits, "
                    "BPMN 2.0, an SOP and ranked automation candidates. Deterministic, local, "
                    "stdlib-only.",
        epilog=EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("events", nargs="?", help="event log: JSON, JSON Lines or CSV (t, app, "
                   "window, action, target, text, actor)")
    p.add_argument("-f", "--format", choices=FORMATS, default="text", help="stdout format")
    p.add_argument("-o", "--output", metavar="FILE", help="write the --format output to FILE")
    p.add_argument("--out-dir", metavar="DIR",
                   help="write HTML, Markdown, JSON, SVG card, BPMN, SOP and badge into DIR")
    p.add_argument("--process", default="", metavar="NAME",
                   help="what the process is called (default: the recording title)")
    p.add_argument("--wait", type=float, default=8.0, metavar="S",
                   help="a gap of S seconds after a system action is waiting (default 8)")
    p.add_argument("--idle", type=float, default=300.0, metavar="S",
                   help="gaps over S seconds are pauses and not counted (default 300)")
    p.add_argument("--runs-per-week", type=float, default=50.0, metavar="N",
                   help="how often the process runs, for hours a year (default 50)")
    p.add_argument("--lanes", choices=("system", "actor"), default="system",
                   help="BPMN lanes per system (default) or per actor")
    p.add_argument("--redact", action="store_true",
                   help="mask emails and phone numbers everywhere")
    p.add_argument("--redact-names", default="", metavar="A,B",
                   help="comma-separated names to mask (implies --redact)")
    p.add_argument("--hide-values", action="store_true",
                   help="drop typed, copied and pasted values from every output")
    p.add_argument("--max-automatable", type=float, metavar="PCT",
                   help="exit 1 if more than PCT%% of a run could be automated")
    p.add_argument("--max-handoffs", type=int, metavar="N",
                   help="exit 1 if the process switches apps more than N times")
    p.add_argument("--summary", metavar="FILE",
                   help="append the Markdown report to FILE (e.g. $GITHUB_STEP_SUMMARY)")
    p.add_argument("--viewer", metavar="FILE",
                   help="write the self-contained offline web viewer to FILE")
    p.add_argument("--video", metavar="MP4",
                   help="sample a recording with ffmpeg into frames, a contact sheet and a "
                        "timeline.csv skeleton (needs --out-dir)")
    p.add_argument("--every", type=float, default=5.0, metavar="S",
                   help="with --video: one frame every S seconds (default 5)")
    p.add_argument("--llm-steps", action="store_true",
                   help="with --video: draft the event log from frames with your own key "
                        "(sends frames)")
    p.add_argument("--llm", action="store_true",
                   help="optional BYOK commentary (sends step labels and timings only)")
    p.add_argument("--provider", choices=("auto", "anthropic", "openai", "ollama"),
                   default="auto", help="LLM provider (default: from env vars)")
    p.add_argument("--model", help="LLM model name (or env SCREEN2PROCESS_MODEL)")
    p.add_argument("--demo", action="store_true",
                   help="run on the bundled recording (no key, no network)")
    p.add_argument("--no-color", action="store_true", help="disable ANSI colours")
    p.add_argument("-q", "--quiet", action="store_true", help="only print errors and gate result")
    p.add_argument("--version", action="version", version=f"screen2process {__version__}")
    return p


def _write(path: str | Path, text: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def write_out_dir(report: Report, out_dir: str | Path, lanes: str = "system") -> None:
    root = Path(out_dir)
    for fmt, name in OUT_FILES:
        _write(root / name, render(report, fmt, lanes=lanes))


def gate(report: Report, args: argparse.Namespace) -> list[str]:
    out = []
    share = report.automatable_share * 100
    if args.max_automatable is not None and share > args.max_automatable:
        out.append(f"{share:.0f}% of a run is automatable > {args.max_automatable:g}%")
    if args.max_handoffs is not None and report.handoffs > args.max_handoffs:
        out.append(f"{report.handoffs} handoffs > {args.max_handoffs}")
    return out


def _err(msg: str) -> int:
    print(f"screen2process: error: {msg}", file=sys.stderr)
    return 2


def _video(args: argparse.Namespace) -> tuple[int, str | None]:
    """Run the video path. Returns (exit code, path of a drafted event log or None)."""
    from .video import VideoError, sample

    if not args.out_dir:
        return _err("--video needs --out-dir for the frames and contact sheet"), None
    try:
        res = sample(args.video, args.out_dir, every=args.every)
    except VideoError as exc:
        return _err(str(exc)), None
    if not args.quiet:
        print(f"screen2process: sampled {len(res.frames)} frames from {res.video} "
              f"({res.duration:.0f}s, one every {res.every:g}s) into {args.out_dir}: "
              f"{res.contact_sheet or 'no contact sheet'}, frames/, {res.timeline}",
              file=sys.stderr)
    if not args.llm_steps:
        if not args.quiet:
            print("screen2process: fill in app, window, action and target in "
                  f"{Path(args.out_dir) / res.timeline} while looking at the contact sheet, "
                  "then run: screen2process timeline.csv --out-dir ...", file=sys.stderr)
        return 0, None
    from .llm import LLMError, draft_events

    frames = [(t, Path(args.out_dir) / rel) for t, rel in res.frames]
    try:
        rows = draft_events(frames, args.provider, args.model,
                            notify=(lambda _m: None) if args.quiet else None)
    except LLMError as exc:
        return _err(str(exc)), None
    drafted = Path(args.out_dir) / "events.drafted.json"
    _write(drafted, json.dumps({"recording": {"title": Path(args.video).stem,
                                              "recorder": "drafted from video frames"},
                                "events": rows}, indent=1, ensure_ascii=False) + "\n")
    return 0, str(drafted)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.viewer:
        from .viewer import build_viewer

        _write(args.viewer, build_viewer())
        if not args.quiet:
            print(f"screen2process: wrote the offline viewer to {args.viewer}", file=sys.stderr)
        if not (args.events or args.demo or args.video):
            return 0
    if args.video:
        code, drafted = _video(args)
        if code or not drafted:
            return code
        args.events = drafted
    if args.demo:
        args.events = str(DEMO)
    if not args.events:
        parser.print_usage(sys.stderr)
        return _err("give an event log, or try `screen2process --demo`")
    if args.wait <= 0 or args.idle <= args.wait:
        return _err("--wait must be positive and smaller than --idle")
    if args.runs_per_week < 0:
        return _err("--runs-per-week cannot be negative")
    try:
        log = load(args.events)
    except (InputError, OSError) as exc:
        return _err(str(exc))
    names = [n for n in args.redact_names.split(",") if n.strip()]
    if args.redact or names:
        redact(log, names)
    try:
        report = analyze(log, Options(wait=args.wait, idle=args.idle,
                                      runs_per_week=args.runs_per_week,
                                      process=" ".join(args.process.split())[:80]))
    except ValueError as exc:
        return _err(str(exc))
    if args.hide_values:
        hide_values(report)
    if args.llm:
        from .llm import LLMError, apply_llm

        try:
            apply_llm(report, args.provider, args.model,
                      notify=(lambda _m: None) if args.quiet else None)
        except LLMError as exc:
            return _err(str(exc))
    color = (not args.no_color and not os.environ.get("NO_COLOR") and sys.stdout.isatty()
             and not args.output)
    output = render(report, args.format, color=color, lanes=args.lanes)
    if args.output:
        _write(args.output, output)
    elif not args.quiet:
        sys.stdout.write(output)
    if args.out_dir:
        write_out_dir(report, args.out_dir, args.lanes)
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as fh:
            fh.write(render(report, "md"))
    failures = gate(report, args)
    for msg in failures:
        print(f"screen2process: gate failed: {msg}", file=sys.stderr)
    return 1 if failures else 0


__all__ = ["badge_markdown", "build_log", "main"]
