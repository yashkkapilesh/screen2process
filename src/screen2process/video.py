"""The video path: sample an MP4 into frames, a contact sheet and a timeline skeleton.

Needs ``ffmpeg`` and ``ffprobe`` on PATH; nothing else in screen2process does. Commands are
run with an argument list (never a shell) and a timeout. The output is a starting point for
the deterministic path: fill in ``timeline.csv`` (app, window, action, target) by watching the
contact sheet, or let ``--llm-steps`` draft it from the frames with your own key, then run
screen2process on it.
"""

from __future__ import annotations

import csv
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from .engine import timecode

MAX_FRAMES = 240
TIMEOUT = 600


class VideoError(RuntimeError):
    pass


@dataclass
class Sample:
    video: str
    duration: float
    every: float
    frames: list[tuple[float, str]] = field(default_factory=list)  # (t, relative path)
    scene_changes: list[float] = field(default_factory=list)
    contact_sheet: str = ""
    timeline: str = ""


def tools_available() -> bool:
    return bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def _run(args: list[str]) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=TIMEOUT,  # noqa: S603
                              check=True)
    except FileNotFoundError:
        raise VideoError(f"{args[0]} is not on PATH; install ffmpeg to use --video") from None
    except subprocess.TimeoutExpired:
        raise VideoError(f"{args[0]} took longer than {TIMEOUT}s") from None
    except subprocess.CalledProcessError as exc:
        tail = (exc.stderr or "").strip().splitlines()[-1:] or ["no output"]
        raise VideoError(f"{args[0]} failed: {tail[0][:200]}") from None


def probe_duration(video: Path) -> float:
    out = _run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=nw=1:nk=1", str(video)]).stdout.strip()
    try:
        return float(out)
    except ValueError:
        raise VideoError(f"could not read the duration of {video.name}") from None


_PTS = re.compile(r"pts_time:([0-9.]+)")


def scene_changes(video: Path, threshold: float = 0.25) -> list[float]:
    res = _run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(video), "-vf",
                f"select='gt(scene,{threshold})',showinfo", "-f", "null", "-"])
    return [round(float(m), 2) for m in _PTS.findall(res.stderr)][:5000]


def sample(video: str | Path, out_dir: str | Path, every: float = 5.0,
           columns: int = 6) -> Sample:
    """Write ``frames/frame_0001.jpg``..., ``contact-sheet.jpg`` and ``timeline.csv``."""
    src = Path(video)
    if not src.is_file():
        raise VideoError(f"{src}: no such file")
    if not tools_available():
        raise VideoError("ffmpeg and ffprobe are needed for --video (https://ffmpeg.org)")
    root = Path(out_dir)
    frames_dir = root / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    duration = probe_duration(src)
    every = max(0.5, every, duration / MAX_FRAMES)
    _run(["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(src), "-vf",
          f"fps=1/{every:g},scale=480:-2", "-frames:v", str(MAX_FRAMES),
          str(frames_dir / "frame_%04d.jpg")])
    files = sorted(frames_dir.glob("frame_*.jpg"))
    result = Sample(video=src.name, duration=duration, every=every)
    result.frames = [(round(i * every, 2), f"frames/{f.name}") for i, f in enumerate(files)]
    rows = max(1, -(-len(files) // columns))
    sheet = root / "contact-sheet.jpg"
    _run(["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(src), "-vf",
          f"fps=1/{every:g},scale=240:-2,drawtext=text='%{{pts\\:hms}}':x=8:y=h-24:"
          f"fontcolor=0xE8A33D:fontsize=14:box=1:boxcolor=0x151311,"
          f"tile={columns}x{rows}:padding=8:margin=16:color=0x151311",
          "-frames:v", "1", str(sheet)]) if _has_drawtext() else \
        _run(["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", str(src), "-vf",
              f"fps=1/{every:g},scale=240:-2,tile={columns}x{rows}:padding=8:margin=16:"
              "color=0x151311", "-frames:v", "1", str(sheet)])
    result.contact_sheet = sheet.name if sheet.exists() else ""
    try:
        result.scene_changes = scene_changes(src)
    except VideoError:
        result.scene_changes = []
    result.timeline = write_timeline(result, root / "timeline.csv")
    return result


def _has_drawtext() -> bool:
    try:
        res = _run(["ffmpeg", "-hide_banner", "-filters"])
    except VideoError:
        return False
    return " drawtext " in res.stdout


def write_timeline(result: Sample, path: Path) -> str:
    """A CSV skeleton, one row per sampled frame, to be filled in and fed back in."""
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["t", "timecode", "app", "window", "action", "target", "text", "frame",
                    "scene_change"])
        cuts = result.scene_changes
        for i, (t, frame) in enumerate(result.frames):
            nxt = result.frames[i + 1][0] if i + 1 < len(result.frames) else result.duration
            changed = any(t <= c < nxt for c in cuts)
            w.writerow([f"{t:g}", timecode(t), "", "", "", "", "", frame,
                        "yes" if changed else ""])
    return path.name
