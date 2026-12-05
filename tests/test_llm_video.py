import json
import shutil
import subprocess

import pytest

from screen2process import llm, video
from screen2process.llm import LLMError, apply_llm, build_payload, draft_events

from helpers import example_report


def test_payload_has_no_values_or_windows():
    text = json.dumps(build_payload(example_report()))
    assert "V-10442" not in text and "5100004471" not in text
    assert "Dana Whitfield" not in text and "Inbox - Accounts Payable" not in text


def test_commentary_with_recorded_response(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    seen = {}

    def fake(url, headers, body):
        seen.update(url=url, body=body)
        return {"content": [{"type": "text", "text": "- Start with the copy-paste.\x07"}]}

    rep = example_report()
    apply_llm(rep, "anthropic", transport=fake, notify=lambda _m: None)
    assert seen["url"].startswith("https://api.anthropic.com/")
    assert seen["body"]["model"] == llm.DEFAULT_ANTHROPIC_MODEL
    assert rep.llm_commentary == "- Start with the copy-paste."
    assert "deterministically" in rep.llm_note


def test_refuses_plain_http():
    with pytest.raises(LLMError):
        llm._check_url("http://example.com/v1")
    llm._check_url("http://localhost:11434/api/chat")


def test_draft_events_parses_json(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    frame = tmp_path / "f.jpg"
    frame.write_bytes(b"\xff\xd8fake")

    def fake(url, headers, body):
        content = body["messages"][1]["content"]
        assert any(p.get("type") == "image_url" for p in content)
        return {"choices": [{"message": {"content": 'Here: [{"t": 0, "app": "ERP", '
                                                    '"action": "click"}]'}}]}

    rows = draft_events([(0.0, frame)], "openai", "m", transport=fake, notify=lambda _m: None)
    assert rows == [{"t": 0, "app": "ERP", "action": "click"}]


def test_draft_events_rejects_garbage(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    frame = tmp_path / "f.jpg"
    frame.write_bytes(b"x")
    with pytest.raises(LLMError):
        draft_events([(0.0, frame)], "openai", "m",
                     transport=lambda *a: {"choices": [{"message": {"content": "no"}}]},
                     notify=lambda _m: None)


def test_video_errors_without_file(tmp_path):
    with pytest.raises(video.VideoError):
        video.sample(tmp_path / "missing.mp4", tmp_path)


@pytest.mark.skipif(not video.tools_available(), reason="ffmpeg not installed")
def test_video_sampling(tmp_path):
    mp4 = tmp_path / "t.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    "testsrc=duration=6:size=320x240:rate=5", "-pix_fmt", "yuv420p", str(mp4)],
                   check=True, timeout=120)
    res = video.sample(mp4, tmp_path / "out", every=2)
    assert len(res.frames) == 3
    assert (tmp_path / "out" / "contact-sheet.jpg").exists()
    lines = (tmp_path / "out" / "timeline.csv").read_text().splitlines()
    assert lines[0].startswith("t,timecode,app") and len(lines) == 4


def test_shutil_reference():
    assert shutil.which("definitely-not-a-tool-s2p") is None
