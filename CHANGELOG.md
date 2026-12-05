# Changelog

## Unreleased

- Improve report navigation, keyboard focus, mobile controls, and print behavior while retaining the tool-specific visual system.

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-05

### Added
- Event log loader for JSON, JSON Lines and CSV with loose field aliases, clock, epoch and ISO
  times, size caps and warnings for unreadable rows.
- Deterministic engine: steps, kinds and labels, waits and pauses, system and people handoffs,
  clipboard transfers and re-keying, loop detection, ranked automation candidates with savings
  per run and per year.
- BPMN 2.0 XML with diagram interchange: lanes per system or actor, loops as an exclusive
  gateway, waits as timer events. Checked with bpmn-moddle and rendered in bpmn-js.
- SOP Markdown, HTML report (film contact sheet and swimlane picture, light and dark), 1200x630
  SVG share card, terminal output, Markdown, JSON and a shields.io badge.
- Video path with ffmpeg: frames, contact sheet and a timeline skeleton; optional BYOK step
  drafting from frames (`--llm-steps`).
- Offline web viewer for `process.json`, optional BYOK commentary (`--llm`), `--redact`,
  `--redact-names`, `--hide-values`, CI gates, composite GitHub Action and Agent Skill.
