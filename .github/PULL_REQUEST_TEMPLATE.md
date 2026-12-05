## What does this change?

<!-- One or two sentences. Link the issue if there is one. -->

## Checklist

- [ ] `ruff check .` and `python -m pytest -q` pass
- [ ] If outputs changed: regenerated `examples/output/` (see CONTRIBUTING.md) and `web/index.html` (`screen2process --viewer web/index.html`)
- [ ] BPMN still parses and the structure test passes (`tests/test_bpmn.py`)
- [ ] No runtime dependencies added (stdlib only)
- [ ] CHANGELOG.md updated under "Unreleased"
