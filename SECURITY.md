# Security Policy

## Supported versions

| Version | Supported |
|---------|-----------|
| 0.1.x   | Yes       |
| < 0.1   | No        |

## Reporting a vulnerability

Please **do not open a public issue**. Use GitHub private vulnerability reporting:
**Security → Report a vulnerability** on https://github.com/yashkkapilesh/screen2process.

- Acknowledgement within **3 business days**.
- Triage and severity assessment within **7 days**.
- Fix or mitigation for high/critical issues targeted within **30 days**, followed by a
  coordinated disclosure and a CHANGELOG entry crediting the reporter (if desired).

## Scope

In scope: the `screen2process` CLI and library (`src/screen2process`), the generated
HTML/SVG/Markdown reports, the offline viewer (`web/index.html` and `src/screen2process/viewer/`),
the composite GitHub Action (`action.yml`) and the Agent Skill instructions.

Out of scope: vulnerabilities in third-party LLM providers, ffmpeg, GitHub-hosted runners, or
in files you choose to process.

## Threat model (local-first)

- **Inputs are untrusted.** Event logs are parsed with `json` and `csv` and plain string
  handling: no `eval`/`exec`, no `pickle`, no shell. Files are capped at 10 MiB and 50,000
  events, every cell at 500 characters, and unreadable rows become warnings.
- **Outputs are escaped.** Every value is HTML-escaped in the report and card, escaped in
  Markdown, and serialised by `xml.etree` in BPMN. The HTML report has no JavaScript and a
  strict CSP (`default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:`).
- **The viewer** runs inline scripts only, never loads anything remote and builds the page
  with `textContent` and `createElementNS`. Files are read with `FileReader` and stay local.
- **Video.** `ffmpeg`/`ffprobe` run with argument lists (no shell) and a timeout.
- **No network by default.** `--llm` sends step labels and timings only (no values, window
  titles or names); `--llm-steps` sends video frames and says so first. HTTPS only (plain HTTP
  for localhost), 90-second timeout, keys from environment variables only, never stored.
- **Values.** `--hide-values` drops typed and copied values from every output; `--redact` and
  `--redact-names` mask emails, phone numbers and names before analysis.
- **GitHub Action.** Inputs reach the shell through environment variables, globbing is off,
  and third-party actions are pinned by commit SHA.
