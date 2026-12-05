import xml.etree.ElementTree as ET

from screen2process.bpmn import BPMN, BPMNDI, render_bpmn

from helpers import ev, example_report, report_of

NS = {"bpmn": BPMN, "bpmndi": BPMNDI}


def _parse(xml: str) -> ET.Element:
    return ET.fromstring(xml.encode("utf-8"))


def test_bpmn_is_well_formed_and_complete():
    root = _parse(render_bpmn(example_report()))
    proc = root.find("bpmn:process", NS)
    nodes = {el.get("id"): el for el in proc if el.tag.split("}")[1] in (
        "startEvent", "userTask", "intermediateCatchEvent", "exclusiveGateway", "endEvent")}
    flows = proc.findall("bpmn:sequenceFlow", NS)
    assert len(proc.findall("bpmn:startEvent", NS)) == 1
    assert len(proc.findall("bpmn:endEvent", NS)) == 1
    for f in flows:  # every flow joins existing nodes
        assert f.get("sourceRef") in nodes and f.get("targetRef") in nodes
    lane_refs = [r.text for r in proc.iter(f"{{{BPMN}}}flowNodeRef")]
    assert sorted(lane_refs) == sorted(nodes)  # every node in exactly one lane
    di = {s.get("bpmnElement") for s in root.iter(f"{{{BPMNDI}}}BPMNShape")} | \
        {s.get("bpmnElement") for s in root.iter(f"{{{BPMNDI}}}BPMNEdge")}
    assert set(nodes) <= di and {f.get("id") for f in flows} <= di
    for el in nodes.values():  # incoming/outgoing match the flows
        outs = {o.text for o in el.findall("bpmn:outgoing", NS)}
        assert outs == {f.get("id") for f in flows if f.get("sourceRef") == el.get("id")}


def test_loop_becomes_gateway_with_back_flow():
    root = _parse(render_bpmn(example_report()))
    proc = root.find("bpmn:process", NS)
    gws = proc.findall("bpmn:exclusiveGateway", NS)
    assert len(gws) == 1
    back = [f for f in proc.findall("bpmn:sequenceFlow", NS)
            if f.get("sourceRef") == gws[0].get("id") and f.find("bpmn:conditionExpression", NS) is not None]
    assert back and back[0].get("targetRef") == "Task_3"
    assert gws[0].get("default")
    assert len(proc.findall("bpmn:userTask", NS)) == 14  # 34 steps, loop drawn once


def test_waits_become_timer_events():
    root = _parse(render_bpmn(example_report()))
    timers = root.findall(".//bpmn:intermediateCatchEvent", NS)
    assert len(timers) == 2
    assert timers[0].find("bpmn:timerEventDefinition/bpmn:timeDuration", NS).text == "PT14S"


def test_labels_are_escaped():
    rep = report_of([ev(0, "A<&>\"", "click", target="x</bpmn:process><evil/>"),
                     ev(2, "B", "click", target="y")])
    xml = render_bpmn(rep)
    root = _parse(xml)
    assert "<evil/>" not in xml
    names = [t.get("name") for t in root.iter(f"{{{BPMN}}}lane")]
    assert 'A<&>"' in names


def test_actor_lanes():
    rep = report_of([ev(0, "A", "type", target="x", actor="Clerk"),
                     ev(2, "B", "type", target="y", actor="Manager")])
    root = _parse(render_bpmn(rep, "actor"))
    assert [ln.get("name") for ln in root.iter(f"{{{BPMN}}}lane")] == ["Clerk", "Manager"]
