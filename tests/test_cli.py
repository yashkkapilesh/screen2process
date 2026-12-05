import json

from screen2process.cli import main

from helpers import INVOICE, ROOT, write


def test_demo_runs(capsys):
    assert main(["--demo", "--no-color"]) == 0
    assert "47% of vendor invoice entry" in capsys.readouterr().out


def test_out_dir_writes_everything(tmp_path):
    assert main([str(INVOICE), "-q", "--out-dir", str(tmp_path)]) == 0
    names = sorted(p.name for p in tmp_path.iterdir())
    assert names == sorted(["process.html", "process.md", "process.json", "process.svg",
                            "process.txt", "process.bpmn", "process.sop.md", "process.badge.md"])


def test_format_to_file(tmp_path):
    out = tmp_path / "x.bpmn"
    assert main([str(INVOICE), "-f", "bpmn", "-o", str(out)]) == 0
    assert out.read_text().startswith("<?xml")


def test_gates(capsys):
    assert main([str(INVOICE), "-q", "--max-automatable", "50"]) == 1
    assert main([str(INVOICE), "-q", "--max-handoffs", "100"]) == 0
    assert "gate failed" in capsys.readouterr().err


def test_bad_input_exit_2(tmp_path, capsys):
    assert main([str(write(tmp_path, "x.json", "{nope"))]) == 2
    assert main([]) == 2
    assert main([str(INVOICE), "--wait", "0"]) == 2
    assert "error" in capsys.readouterr().err


def test_hide_values_and_redact(tmp_path):
    out = tmp_path / "p.json"
    assert main([str(INVOICE), "-f", "json", "-o", str(out), "--hide-values",
                 "--redact-names", "Dana Whitfield"]) == 0
    text = out.read_text()
    assert "V-10442" not in text and "Dana Whitfield" not in text
    assert json.loads(text)["transfers"][0]["value"] == "[value]"


def test_summary_appends(tmp_path):
    s = tmp_path / "summary.md"
    main([str(INVOICE), "-q", "--summary", str(s)])
    assert s.read_text().startswith("# 47%")


def test_video_needs_out_dir(capsys):
    assert main(["--video", "x.mp4"]) == 2


def test_llm_without_key_fails_cleanly(monkeypatch, capsys):
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OLLAMA_HOST"):
        monkeypatch.delenv(k, raising=False)
    assert main(["--demo", "-q", "--llm"]) == 2


def test_demo_copy_matches_example():
    demo = ROOT / "src" / "screen2process" / "demo" / "invoice-entry.json"
    assert demo.read_text() == INVOICE.read_text()
