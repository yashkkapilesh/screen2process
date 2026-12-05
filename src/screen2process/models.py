"""Plain data classes shared by the loader, the engine and every renderer."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

#: Actions the loader understands. Anything else is mapped through ``load.ACTION_ALIASES``.
ACTIONS = ("open", "click", "type", "copy", "paste", "read", "scroll", "submit", "send",
           "wait", "switch")


@dataclass
class Event:
    """One thing the person did on screen, at ``t`` seconds from the start."""

    t: float
    app: str
    window: str = ""
    action: str = "click"
    target: str = ""
    text: str = ""
    actor: str = ""
    duration: float = 0.0  # explicit length (only used for ``wait`` events)
    step: str = ""  # optional label from an annotator; equal labels group into one step
    frame: str = ""  # optional path to a screenshot for this moment
    verb: str = ""  # the recorder's own action word, normalized ("upload", "save")
    index: int = 0  # position in the sorted log


@dataclass
class Recording:
    title: str = ""
    recorded: str = ""
    recorder: str = ""
    actor: str = ""
    source: str = ""


@dataclass
class Log:
    events: list[Event]
    recording: Recording = field(default_factory=Recording)
    warnings: list[str] = field(default_factory=list)


@dataclass
class Step:
    """Consecutive events in one window that make one unit of work."""

    index: int  # 1-based
    app: str
    window: str
    actor: str
    kind: str  # the dominant action, see engine.KIND_ORDER
    label: str
    start: float
    end: float
    active: float  # seconds of hands-on time
    wait_after: float = 0.0  # seconds spent waiting on the system right after this step
    wait_on: str = ""
    events: list[Event] = field(default_factory=list)
    signature: tuple[str, ...] = ()
    iteration: int = 0  # 1-based pass number inside a loop, 0 if not in a loop
    loop: int = 0  # 1-based loop id, 0 if not in a loop
    marks: list[str] = field(default_factory=list)  # grease-pencil notes for the contact sheet
    frame: str = ""

    @property
    def fields(self) -> list[str]:
        out: list[str] = []
        for ev in self.events:
            if ev.action in ("copy", "paste", "type", "read") and ev.target and \
                    ev.target not in out:
                out.append(ev.target)
        return out


@dataclass
class Transfer:
    """A value that left one system and was entered into another."""

    value: str
    field: str
    from_app: str
    to_app: str
    from_step: int
    to_step: int
    method: str  # "clipboard" or "rekey"
    to_field: str = ""


@dataclass
class Wait:
    after_step: int
    seconds: float
    on: str  # the system being waited on


@dataclass
class Loop:
    id: int
    first_step: int  # 1-based index of the first step of the first pass
    length: int  # steps per pass
    iterations: int
    seconds: float  # total time across all passes, waits included

    @property
    def last_step(self) -> int:
        return self.first_step + self.length * self.iterations - 1


@dataclass
class Candidate:
    """A ranked automation opportunity with the evidence behind it."""

    rank: int
    kind: str  # bridge, rekey, loop, wait, switching
    title: str
    detail: str
    fix: str
    systems: list[str]
    steps: list[int]
    occurrences: int
    seconds: float  # time per run this pattern takes
    fraction: float  # share of that time a tool could plausibly remove
    saving: float  # seconds per run
    hours_per_year: float


@dataclass
class System:
    name: str
    steps: int
    active: float
    waiting: float
    entries: int  # how many times the person switched into it


@dataclass
class Report:
    log: Log
    steps: list[Step]
    systems: list[System]
    transfers: list[Transfer]
    waits: list[Wait]
    loops: list[Loop]
    candidates: list[Candidate]
    handoffs: int
    people_handoffs: list[tuple[int, str, str]]  # (step, from, to)
    duration: float
    active: float
    waiting: float
    automatable: float  # seconds per run a tool could plausibly remove (no double counting)
    title: str
    hero: str
    context: str
    settings: dict[str, Any]
    llm_commentary: str = ""
    llm_note: str = ""

    @property
    def wait_share(self) -> float:
        return self.waiting / self.duration if self.duration else 0.0

    @property
    def automatable_share(self) -> float:
        return self.automatable / self.duration if self.duration else 0.0
