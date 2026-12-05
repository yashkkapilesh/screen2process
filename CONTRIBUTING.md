# Contributing to screen2process

Thanks for helping map real processes. Contributions of every size are welcome: a recorder
export the loader should read, a new automation pattern, a fix to the BPMN layout, or a bug
report with a few made-up events that reproduce it.

## Dev setup

```bash
git clone https://github.com/yashkkapilesh/screen2process && cd screen2process
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
screen2process --demo
```

Runtime code must stay **standard library only** (Python 3.10+). `pytest` and `ruff` are
dev-only. `ffmpeg` is optional and only used by `--video`.

## Run the checks

```bash
ruff check .
python -m pytest -q
# if your change affects output, regenerate the committed examples and the viewer:
cd examples && screen2process invoice-entry.json -q --out-dir output && cd ..
screen2process --viewer web/index.html
```

If the HTML or card changes, refresh `docs/report.png` and `docs/card.png` with Playwright at
device scale factor 2. To record a terminal demo, run `vhs docs/demo.tape`
([vhs](https://github.com/charmbracelet/vhs)).

The bundled demo (`src/screen2process/demo/invoice-entry.json`) is a copy of
`examples/invoice-entry.json`; a test fails if they drift.

## Project layout

| Module | What it does |
|---|---|
| `load.py` | JSON/CSV parsing, **field aliases** (`ALIASES`), **action aliases** (`ACTION_ALIASES`), time parsing, redaction |
| `engine.py` | Steps, waits, transfers, loops, **automation candidates** (`find_candidates`), the finding |
| `layout.py` | The process model and the swimlane layout shared by BPMN and the SVG picture |
| `bpmn.py` | BPMN 2.0 XML with DI |
| `sop.py` | The SOP document |
| `report/` | Text, Markdown, JSON, HTML report, SVG card, swimlane SVG |
| `viewer/` | The offline viewer (draws a `process.json`) |
| `video.py`, `llm.py` | Optional ffmpeg sampling and BYOK model calls |

## How to add a recorder format

Most exports only need a field or action spelling. Add it to `ALIASES` or `ACTION_ALIASES` in
`src/screen2process/load.py` and add a test in `tests/test_load.py` with two rows using the
new header. Headers are normalised first (lowercase, non-alphanumerics become `_`).

## How to add an automation rule

1. Detect the pattern in `engine.py` (a pure function over steps), and emit a `Candidate`
   from `find_candidates` with a kind, a plain title, the evidence steps and a fix.
2. Add its share to `FRACTION` and its name to `KIND_NAMES`, and document it in the module
   docstring and the README table.
3. Add a test with hand-checked events in `tests/test_engine.py`, then regenerate the examples.

Keep titles and fixes kind and specific: critique the process, never the people.

## Style

Small functions, type hints, no new dependencies, sentence case in all user-facing text.
