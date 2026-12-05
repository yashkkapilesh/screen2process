"""The as-is process model and its left-to-right swimlane layout.

The model collapses loops: the first pass of a loop is drawn once, followed by an exclusive
gateway ("More items?") whose "yes" flow goes back to the first step of the pass. Waits become
timer intermediate events in the lane of the system being waited on. Lanes are systems (or
actors with ``lanes="actor"``) in order of first appearance.

The same layout drives the BPMN diagram interchange (DI) and the SVG swimlane picture, so the
two always agree. Coordinates are pixels; every node gets its own column.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import pairwise, permutations

from .engine import fmt_dur
from .models import Report, Step


@dataclass
class Node:
    id: str
    kind: str  # start, task, timer, gateway, end
    label: str
    lane: int
    steps: list[int] = field(default_factory=list)  # step indices this node stands for
    seconds: float = 0.0  # average hands-on (task) or waiting (timer) time per pass
    automatable: bool = False
    x: float = 0.0
    y: float = 0.0
    w: float = 0.0
    h: float = 0.0

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2


@dataclass
class Flow:
    id: str
    source: str
    target: str
    label: str = ""
    back: bool = False
    points: list[tuple[float, float]] = field(default_factory=list)


@dataclass
class Lane:
    id: str
    name: str
    y: float = 0.0
    h: float = 0.0


@dataclass
class Geometry:
    """Sizes in px. The defaults suit the BPMN DI; the SVG picture passes its own."""

    left: float = 60.0  # space before the first node, inside the pool (lane label bands)
    lane_h: float = 120.0
    task_w: float = 120.0
    task_h: float = 72.0
    event: float = 36.0
    gateway: float = 50.0
    gap: float = 40.0
    pad: float = 28.0


#: Geometry of the swimlane picture in the HTML report, the viewer and the JSON output.
SVG_GEO = Geometry(left=150.0, lane_h=112.0, task_w=128.0, task_h=72.0, event=34.0,
                   gateway=46.0, gap=30.0, pad=24.0)


@dataclass
class Layout:
    lanes: list[Lane]
    nodes: list[Node]
    flows: list[Flow]
    width: float
    height: float

    def node(self, node_id: str) -> Node:
        return next(n for n in self.nodes if n.id == node_id)


def lane_key(step: Step, by: str) -> str:
    return (step.actor or "Unassigned") if by == "actor" else step.app


def order_lanes(names: list[str], sequence: list[str]) -> list[str]:
    """Order lanes so the process zigzags as little as possible: the permutation with the
    smallest total vertical travel between consecutive steps (first appearance breaks ties).
    Exhaustive up to 7 lanes, first-appearance order beyond that."""
    if len(names) <= 2 or len(names) > 7:
        return names
    moves: dict[tuple[str, str], int] = {}
    for a, b in pairwise(sequence):
        if a != b:
            moves[(a, b)] = moves.get((a, b), 0) + 1
    best, best_cost = names, None
    for perm in permutations(names):
        pos = {n: i for i, n in enumerate(perm)}
        cost = sum(abs(pos[a] - pos[b]) * k for (a, b), k in moves.items())
        if best_cost is None or cost < best_cost:
            best, best_cost = list(perm), cost
    return best


def build(report: Report, geo: Geometry | None = None, lanes_by: str = "system") -> Layout:
    geo = geo or Geometry()
    automatable = {i for c in report.candidates if c.kind in ("bridge", "rekey")
                   for i in c.steps}
    lane_names: list[str] = []
    for st in report.steps:
        k = lane_key(st, lanes_by)
        if k not in lane_names:
            lane_names.append(k)
    lane_names = order_lanes(lane_names, [lane_key(st, lanes_by) for st in report.steps])
    lanes = [Lane(id=f"Lane_{i + 1}", name=n) for i, n in enumerate(lane_names)]
    lane_of = {n: i for i, n in enumerate(lane_names)}
    loops = {lp.id: lp for lp in report.loops}
    by_index = {st.index: st for st in report.steps}

    nodes: list[Node] = []
    flows: list[Flow] = []
    first_lane = lane_of[lane_key(report.steps[0], lanes_by)]
    nodes.append(Node(id="StartEvent_1", kind="start", label="Start", lane=first_lane))
    loop_entry: dict[int, str] = {}

    def add(node: Node) -> None:
        nodes.append(node)

    for st in report.steps:
        if st.loop and st.iteration >= 2:
            continue
        lp = loops.get(st.loop)
        lane = lane_of[lane_key(st, lanes_by)]
        twins = [by_index[st.index + k * lp.length] for k in range(lp.iterations)] if lp else [st]
        active = sum(t.active for t in twins) / len(twins)
        waited = [t.wait_after for t in twins if t.wait_after]
        node = Node(id=f"Task_{st.index}", kind="task", label=st.label, lane=lane,
                    steps=[t.index for t in twins], seconds=round(active, 3),
                    automatable=any(t.index in automatable for t in twins))
        add(node)
        if lp and st.index == lp.first_step:
            loop_entry[lp.id] = node.id
        if waited:
            avg = sum(waited) / len(twins)
            on = st.wait_on or st.app
            add(Node(id=f"Timer_{st.index}", kind="timer",
                     label=f"Wait {fmt_dur(avg)} for {on}",
                     lane=lane_of.get(on, lane) if lanes_by == "system" else lane,
                     steps=[t.index for t in twins if t.wait_after], seconds=round(avg, 3)))
        if lp and st.index == lp.first_step + lp.length - 1:
            add(Node(id=f"Gateway_{lp.id}", kind="gateway", label="More items?",
                     lane=nodes[-1].lane, steps=[]))
    nodes.append(Node(id="EndEvent_1", kind="end", label="Done", lane=nodes[-1].lane))

    for a, b in pairwise(nodes):
        label = "No" if a.kind == "gateway" else ""
        flows.append(Flow(id=f"Flow_{len(flows) + 1}", source=a.id, target=b.id, label=label))
    for lp_id, entry in loop_entry.items():
        lp = loops[lp_id]
        flows.append(Flow(id=f"Flow_{len(flows) + 1}", source=f"Gateway_{lp_id}",
                          target=entry, label=f"Yes, {lp.iterations} passes", back=True))

    # ---- geometry
    for i, lane in enumerate(lanes):
        lane.y = i * geo.lane_h
        lane.h = geo.lane_h
    x = geo.left + geo.pad
    for n in nodes:
        if n.kind == "task":
            n.w, n.h = geo.task_w, geo.task_h
        elif n.kind == "gateway":
            n.w = n.h = geo.gateway
        else:
            n.w = n.h = geo.event
        n.x = x
        n.y = n.lane * geo.lane_h + (geo.lane_h - n.h) / 2
        x += n.w + geo.gap
    width = x - geo.gap + geo.pad
    height = len(lanes) * geo.lane_h
    index = {n.id: n for n in nodes}
    for f in flows:
        a, b = index[f.source], index[f.target]
        if f.back:
            span = [n for n in nodes if b.x <= n.x <= a.x]
            top = min(n.lane for n in span) * geo.lane_h + 10
            f.points = [(a.cx, a.y), (a.cx, top), (b.cx, top), (b.cx, b.y)]
        elif a.lane == b.lane:
            f.points = [(a.x + a.w, a.cy), (b.x, b.cy)]
        else:
            mx = a.x + a.w + geo.gap / 2
            f.points = [(a.x + a.w, a.cy), (mx, a.cy), (mx, b.cy), (b.x, b.cy)]
    return Layout(lanes=lanes, nodes=nodes, flows=flows, width=width, height=height)
