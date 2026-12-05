# screen2process

screen2process turns a screen recording's event log into the as-is process: steps, systems,
handoffs, wait times, BPMN 2.0, an SOP and a ranked list of what to automate. It is for business
analysts, process analysts and ops teams who still capture "how it is really done" by interview.

[![CI](https://github.com/yashkkapilesh/screen2process/actions/workflows/ci.yml/badge.svg)](https://github.com/yashkkapilesh/screen2process/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
![as-is process: 34 steps · 67% automatable](https://img.shields.io/badge/as--is%20process-34%20steps%20%C2%B7%2067%25%20automatable-EA580C)

![Share card: 47% of vendor invoice entry is copying data between systems, over a film strip of the recording circled in grease pencil](examples/output/process.svg)

![The HTML report: the finding, five figures and the recording as a film contact sheet](docs/report.png)

## What's New

- **v0.1.0 (2026-12-05)**: first release. CLI, HTML report, SVG share card, BPMN 2.0 with
  diagram layout, SOP, badge, offline viewer, ffmpeg video sampling, GitHub Action, Agent Skill,
  optional BYOK commentary and frame-to-event drafting. See the [CHANGELOG](CHANGELOG.md).

## Why

Mapping an as-is process usually means a workshop, sticky notes and what people remember doing.
What they actually do (the copy from the PDF, the paste into SAP, the 30 seconds watching a
spinner, the same ten steps for every invoice) only shows up on screen.

Give screen2process a click log, a recorder export or a frames timeline and you get:

> **47% of vendor invoice entry is copying data between systems.** A 5m 26s recording: 34 steps
> across 5 systems, 27 handoffs and 1m 29s waiting. A script or integration could take over
> about 3m 39s of every run, 146 hours a year at 50 runs a week.

## Quickstart

```bash
pipx install screen2process          # or: pip install screen2process   (Python 3.10+, zero dependencies)
screen2process --demo                # keyless demo on the bundled recording
screen2process events.json --out-dir process
open process/process.html
```

From source:

```bash
git clone https://github.com/yashkkapilesh/screen2process && cd screen2process
pip install -e .
screen2process examples/invoice-entry.json
# or without installing:
PYTHONPATH=src python -m screen2process --demo
```

No terminal at hand? Open [`web/index.html`](web/index.html). The offline viewer opens with the
example loaded and draws any `process.json` you drop on it. Nothing is uploaded.

## Sample output

Real output of `screen2process --demo` (excerpt; full run in
[examples/output/process.txt](examples/output/process.txt)):

```text
screen2process  invoice-entry.json  Vendor invoice entry

47% of vendor invoice entry is copying data between systems
A 5m 26s recording: 34 steps across 5 systems, 27 handoffs and 1m 29s waiting.
A script or integration could take over about 3m 39s of every run, 146 hours a
year at 50 runs a week.

  Recording length   05:26
  Steps              34 across 5 systems
  Handoffs           27 between apps, 1 to people
  Waiting            1m 29s (27% of the run)
  Automatable        3m 39s a run (67%), 146 h a year at 50 runs a week

Steps

    #  Time   System   Step                                       Active  Wait
    1  00:00  SAP GUI  Open FB60                                      0s   14s
    2  00:14  SAP GUI  Type company code in FB60 Vendor invoice       9s
    3  00:23  Outlook  Open INV-2291.pdf                              9s
    4  00:32  Acrobat  Copy vendor ID from INV-2291.pdf               9s
    5  00:41  SAP GUI  Paste vendor into SAP GUI                      9s
    6  00:50  Acrobat  Copy invoice number from INV-2291.pdf          3s
    7  00:53  SAP GUI  Paste reference into SAP GUI                   5s
    8  00:58  Acrobat  Copy total amount from INV-2291.pdf            3s
    9  01:01  SAP GUI  Post FB60 Vendor invoice                      10s   22s
   10  01:33  SAP GUI  Read document number in FB60 Vendor invoi…     7s
   11  01:40  Excel    Type document number, amount and vendor i…    19s
   12  01:59  Outlook  Move to Processed                              5s
       steps 13 to 32: passes 2 to 3 of the same 10 steps
   33  05:10  Excel    Save AP tracker.xlsx                           5s
   34  05:15  Teams    Send message to Approver                      11s

Automation candidates

   1  Copy vendor ID, invoice number and total amount from Acrobat into SAP GUI
      Copy-paste bridge, 1m 43s a run, saves up to 1m 33s (61.9 h a year at 50
      runs a week)
      Capture the fields once and post them to SAP GUI: an import template, an
      integration, or a bot that reads Acrobat and fills SAP GUI.
   2  Wait for SAP GUI 4 times
      Waiting, 1m 29s a run, saves up to 1m 2s (41.5 h a year at 50 runs a
      week)
      Run the SAP GUI work in the background with a notification when it is
      done, or post in bulk, so nobody watches a spinner.
   3  Re-type document number and amount from SAP GUI into Excel
      Re-keying, 50s a run, saves up to 45s (30.2 h a year at 50 runs a week)
```

Every run with `--out-dir` writes the [HTML report](examples/output/process.html) (no
JavaScript, light and dark), [BPMN 2.0](examples/output/process.bpmn) that opens in bpmn.io,
Camunda Modeler and Signavio, an [SOP](examples/output/process.sop.md),
[Markdown](examples/output/process.md), [JSON](examples/output/process.json), the
[share card](examples/output/process.svg) and a badge. A second example from a CSV export
(customer onboarding, no loop) is in [examples/output/onboarding.html](examples/output/onboarding.html).

## Input

One event per row, JSON (`{"events": [...]}` or a list), JSON Lines or CSV. Field names are
matched loosely (`timestamp`, `Application`, `Window title`, `Event type`, `Element`, `Value` all
work; see `ALIASES` in [load.py](src/screen2process/load.py)).

| Field | Required | Notes |
|---|---|---|
| `t` | yes | seconds (`12.5`), clock (`01:02.5`), epoch seconds or ms, or ISO 8601 |
| `app` | yes | the application or system, becomes a swimlane |
| `window` | recommended | window or page title |
| `action` | recommended | open, click, type, copy, paste, read, scroll, submit, send, wait (recorder words like `ctrl+v`, `save`, `left_click` are mapped) |
| `target` | recommended | the field or button |
| `text` | optional | the value typed, copied or read (used to find re-keying; `--hide-values` drops it from outputs) |
| `actor` | optional | who; a change of actor is a people handoff (`--lanes actor` draws lanes per actor) |
| `step` | optional | an annotator's label; equal labels form one step |
| `duration` | optional | length of an explicit `wait` event |

A top-level `recording` object (`title`, `recorded`, `recorder`, `actor`) names the process.

**Only have a video?** With `ffmpeg` on PATH, `screen2process --video rec.mp4 --out-dir process`
samples frames, writes a contact sheet and a `timeline.csv` skeleton with one row per frame
(scene changes marked) to fill in and feed back. `--llm-steps` drafts the events from the
frames with your own key instead; the drafted log is then analysed by the same deterministic
engine.

## How it works

All rules and arithmetic, no model. Same log, same report, every run.

| Rule | Definition |
|---|---|
| Time | Each event lasts until the next. A gap of 8s or more (`--wait`) after open, click, submit, send or an explicit wait is waiting on that system; the rest is hands-on. Gaps over 300s (`--idle`) are pauses and not counted. |
| Steps | Events in one window until the app or window changes, a submit or send ends the unit of work, or a wait happens. Labels come from a template per kind ("Copy vendor ID from INV-2291.pdf"). |
| Handoffs | The next step is in a different app. A change of actor or a send to someone is a people handoff. |
| Clipboard bridge | A copy in one app followed by a paste in another. |
| Re-keying | Typing a value (3+ characters, with a digit or 6+ long) already seen on screen in another app. |
| Repeated passes | The longest block of steps repeated back to back, comparing app, kind and field names with digits masked. Drawn once in BPMN with a "More items?" gateway. |
| Candidates | Per run time of the pattern × a fixed share a tool could remove: bridge and re-keying 90%, waiting 70%, repeated passes and app switching 50% (2s per switch). Ranked by saving; hours a year at `--runs-per-week` (50) for 48 weeks. |
| Automatable | Every second counted once at the best share that applies. |
| Finding | Copying data ≥ 20% of the run leads; else waiting ≥ 25%; else the loop; else steps and systems. |
| BPMN layout | Left to right, one column per element; lanes ordered to minimise vertical travel (exhaustive up to 7 lanes). Checked with bpmn-moddle and bpmn-js. |

## CLI

```text
screen2process EVENTS [-f text|md|json|html|svg|bpmn|sop|badge] [-o FILE] [--out-dir DIR]
               [--process NAME] [--wait S] [--idle S] [--runs-per-week N] [--lanes system|actor]
               [--redact] [--redact-names A,B] [--hide-values] [--max-automatable PCT]
               [--max-handoffs N] [--summary FILE] [--viewer FILE] [--video MP4] [--every S]
               [--llm-steps] [--llm] [--provider auto|anthropic|openai|ollama] [--model NAME]
               [--demo] [--no-color] [-q]
```

Exit codes: `0` ok, `1` gate failed, `2` usage or input error.

## GitHub Action

```yaml
- uses: yashkkapilesh/screen2process@v0.1.0   # pin to a commit SHA in production
  with:
    events: recordings/invoice-entry.json
    max-handoffs: "40"
```

Inputs: `events`, `max-automatable`, `max-handoffs`, `out-dir`, `hide-values` (default true),
`python-version`. Outputs: `automatable-share`, `handoffs`. The Markdown report goes to the job
summary. Full example: [examples/github-workflow.yml](examples/github-workflow.yml).

## Use it from your AI agent

The [Agent Skill](skill/screen2process/SKILL.md) tells the agent to run the deterministic CLI,
then write the commentary: what the process is, where the time goes, where to start and what to
ask the people who do the work.

| Harness | Install |
|---|---|
| Claude Code | `cp -r skill/screen2process ~/.claude/skills/` |
| Codex CLI | reference `skill/screen2process/SKILL.md` from your `AGENTS.md` |
| Cursor | add `skill/screen2process/SKILL.md` as a project rule (`.cursor/rules/screen2process.md`) |
| Gemini CLI | reference `skill/screen2process/SKILL.md` from your `GEMINI.md` |

## Why not Celonis / UiPath Task Mining / Scribe / a chatbot?

Process and task mining suites do this at enterprise scale, with agents on every desktop, a
licence and a project. Scribe and Tango turn clicks into how-to guides but not into BPMN, waits
or a ranked automation list. A chatbot watching a video gives a different story every run.
screen2process is a free, local, deterministic step in between: one recording's log in, the
same steps, BPMN, SOP and numbers out every time, ready to review with the team.

## Privacy

- Runs entirely on your machine. No login, no telemetry, no network calls by default.
- Reports are self-contained and load nothing remote; the viewer reads files locally.
- `--hide-values` drops every typed, copied and pasted value from all outputs (transfers are
  still found). `--redact` masks emails and phone numbers; `--redact-names` masks names.
- `--llm` is opt-in and sends **only step labels, systems, timings and candidates**: no values,
  window titles or names. `--llm-steps` sends up to 24 video frames and says so first; frames
  can show anything that was on screen. Keys come from environment variables, never stored.

## Configuration

| Setting | How |
|---|---|
| Wait threshold | `--wait 8` |
| Pause threshold | `--idle 300` |
| Frequency for yearly hours | `--runs-per-week 50` |
| Process name | `--process "Vendor invoice entry"` (default: recording title) |
| Lanes | `--lanes system` or `actor` |
| LLM provider | `ANTHROPIC_API_KEY` (default model `claude-sonnet-5-5`), or `OPENAI_API_KEY` + `OPENAI_BASE_URL` + `--model`, or `OLLAMA_HOST` + `--model`; override with `SCREEN2PROCESS_MODEL` |

## Roadmap

- Readers for common recorder exports (Windows Steps Recorder, browser extension logs)
- Merging several recordings of the same process into variants with frequencies
- Exception paths as gateways when recordings disagree
- Frame thumbnails in the contact sheet when a frames folder is given
- XES export for process-mining tools

## Contributing

New recorder formats and automation rules are small, well-tested PRs. See
[CONTRIBUTING.md](CONTRIBUTING.md), the [Code of Conduct](CODE_OF_CONDUCT.md) and
[SECURITY.md](SECURITY.md). To record a terminal demo, run `vhs docs/demo.tape`.

## Part of the PM tools family

Free, local-first, deterministic tools for product people:

- [momtest-lint](https://github.com/yashkkapilesh/momtest-lint): grades the interviewer, not the interview: a deterministic Interviewer Score for customer-interview transcripts
- [contradiction-miner](https://github.com/yashkkapilesh/contradiction-miner): research synthesis that surfaces disagreement (tensions backed by verified quotes) instead of averaging it away
- [pulse](https://github.com/yashkkapilesh/pulse): what the internet said about your product in the last 30 days, as a weekly digest
- [churn-autopsy](https://github.com/yashkkapilesh/churn-autopsy): a cause-of-death certificate and coroner's report for every customer you lost
- [interview-copilot](https://github.com/yashkkapilesh/interview-copilot): a quiet Chrome side-panel co-pilot for live interviews, with a coverage heatmap
- [prdroast](https://github.com/yashkkapilesh/prdroast): roast my PRD: a deterministic 12-dimension critic with a shareable score card
- [reqlint](https://github.com/yashkkapilesh/reqlint): ESLint for requirements: 25 EARS/INCOSE rules, SARIF, GitHub Action and VS Code extension
- [spec-bridge](https://github.com/yashkkapilesh/spec-bridge): compiles a PRD into GitHub Spec Kit / OpenSpec specs with EARS criteria and a gap report
- [receipts](https://github.com/yashkkapilesh/receipts): an evidence-graded PRD: every claim tagged Evidence / Assumption / Opinion and linked to its source
- [edge-oracle](https://github.com/yashkkapilesh/edge-oracle): the unhappy-path generator: turns a user story into a ranked edge-case matrix and Gherkin
- [spec-drift](https://github.com/yashkkapilesh/spec-drift): did we build what we specified? Maps a PR's diff to the spec's requirements
- [trace-graph](https://github.com/yashkkapilesh/trace-graph): "why does this feature exist?" Traceability from quote to requirement to ticket to release
- [rice-calibrate](https://github.com/yashkkapilesh/rice-calibrate): a forecasting score for PMs: past RICE/ICE estimates against outcomes
- [hippo-detector](https://github.com/yashkkapilesh/hippo-detector): roadmap provenance: tags each item by where it came from
- [premortem](https://github.com/yashkkapilesh/premortem): a red-team panel of five personas that attacks a proposal before you bet on it
- [roadmap-timemachine](https://github.com/yashkkapilesh/roadmap-timemachine): churn analytics for roadmaps: what changed, what slipped, what never moved
- [statusd](https://github.com/yashkkapilesh/statusd): cross-tool status diffs, written once for execs, engineering and sales
- [decision-ledger](https://github.com/yashkkapilesh/decision-ledger): product decision records detected in Slack and docs, indexed and searchable
- [meeting-receipt](https://github.com/yashkkapilesh/meeting-receipt): the cost and outcome of every meeting, from your calendar
- [alignment-radar](https://github.com/yashkkapilesh/alignment-radar): a misalignment heatmap: do we actually agree on the goal?
- [exec-lens](https://github.com/yashkkapilesh/exec-lens): any doc rewritten as an exec brief, a sales FAQ and a risk view
- [ab-sanity](https://github.com/yashkkapilesh/ab-sanity): would your A/B test survive a stats reviewer?
- [track-audit](https://github.com/yashkkapilesh/track-audit): tracking plan against the code: missing, unplanned and renamed events
- [metric-tree](https://github.com/yashkkapilesh/metric-tree): north-star decomposition down to the events you actually log
- [launch-gate](https://github.com/yashkkapilesh/launch-gate): launch readiness checks in CI, go or no-go
- [post-launch-review](https://github.com/yashkkapilesh/post-launch-review): an open post-launch evaluation: keep, iterate or kill
- [screen2process](https://github.com/yashkkapilesh/screen2process): **this repo**
- [uat-runner](https://github.com/yashkkapilesh/uat-runner): from acceptance criteria to a recorded UAT run with an evidence pack
- [rules-archaeologist](https://github.com/yashkkapilesh/rules-archaeologist): business rules dug out of legacy code, with file:line traceability
- [change-impact](https://github.com/yashkkapilesh/change-impact): BRD diff and impact analysis across stories, tests and APIs
- [pm-wrapped](https://github.com/yashkkapilesh/pm-wrapped): your year in product, as eight story cards
- [pm-bench](https://github.com/yashkkapilesh/pm-bench): an open benchmark of LLMs on PM work
- [product-sense-daily](https://github.com/yashkkapilesh/product-sense-daily): a daily product-sense puzzle
- [pm-interview-gym](https://github.com/yashkkapilesh/pm-interview-gym): mock PM interviews with rubric scoring
- [product-md](https://github.com/yashkkapilesh/product-md): product.md and a Product Context MCP server, the anchor standard for this family

If screen2process saved you a mapping workshop, a star helps other analysts find it.

## License

[MIT](LICENSE) © 2026 yashkkapilesh

The HTML report, share card and viewer embed two fonts under the SIL Open Font License 1.1:
Schibsted Grotesk and JetBrains Mono. Their licences ship next to the font files in
[src/screen2process/assets/fonts/](src/screen2process/assets/fonts/).
