---
name: screen2process
description: Turns a screen recording's event log (click log, recorder export, or a frames timeline) into the as-is process - steps, systems, handoffs, wait times, BPMN 2.0 XML, an SOP and ranked automation candidates - and states the finding plainly ("47% of invoice entry is copying data between systems"). Use when asked to map an as-is process, document how a task is really done, write an SOP from a recording, produce BPMN from clicks, find RPA or automation candidates, or analyse a task-mining or click log export.
---

# screen2process: as-is processes from screen recordings

The numbers come from a deterministic CLI. Do not segment steps or estimate savings yourself:
run the tool, then add your commentary on top.

## 1. Run the CLI (deterministic, local, no API key)

```bash
pip install screen2process            # stdlib only
screen2process events.json -f json -o /tmp/process.json
screen2process events.json --out-dir process   # HTML, BPMN, SOP, JSON, SVG card, badge
```

- Events need a time (`t`, seconds or clock or ISO) and an `app`; `window`, `action`
  (open, click, type, copy, paste, read, scroll, submit, send, wait), `target`, `text` and
  `actor` make it much better. CSV works with loose headers.
- Only a video? `screen2process --video rec.mp4 --out-dir process` writes frames, a contact
  sheet and `timeline.csv` to fill in (needs ffmpeg).
- Sensitive data: add `--hide-values` and `--redact-names "Name One,Name Two"`.
- Want to see it first? `screen2process --demo`.

## 2. Read the JSON

`finding`, `summary` (duration, waiting, handoffs, automatable_share), `steps` (label, app,
active, wait_after, loop/iteration), `systems`, `transfers` (clipboard or typed again),
`loops`, `candidates` (ranked, with `saving`, `hours_per_year`, `fix`).

## 3. Write the commentary (your value-add)

1. **What the process really is**, in two sentences, from the steps.
2. **Where the time goes**: hands-on vs waiting, the system that dominates.
3. **Start here**: the top one or two candidates, why, and what to check first (volumes,
   exceptions the recording did not show, who owns the target system).
4. **Questions for the people who do the work** before automating (two or three).
5. Point to `process.bpmn` (opens in bpmn.io) and `process.sop.md` for review.

Rules: critique the process, never the person recorded. Savings are ranking estimates, not
quotes. Never change the CLI's numbers; if a threshold looks wrong, suggest `--wait`.

## Fallback if the CLI cannot be installed

Say clearly that it is a manual estimate. Group consecutive events in the same window into
steps (a submit or a gap of 8s or more after a system action ends a step), count app switches
as handoffs, list every copy in one app followed by a paste in another, and rank those
transfers by the time their steps take.
