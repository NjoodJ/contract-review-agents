import json

import pytest

import agents
from agents import (
    clause_extraction_node,
    extract_clauses_from_section,
    intake_node,
    risk_assessment_node,
    section_split_node,
)
from llm import safe_json_loads


SAMPLE_PATH = "examples/sample_contract.txt"


@pytest.fixture(autouse=True)
def mock_mode(monkeypatch):
    monkeypatch.setenv("MOCK_MODE", "true")


def run_nodes(state):
    for node in [intake_node, section_split_node, clause_extraction_node, risk_assessment_node]:
        state.update(node(state))
    return state


def test_safe_json_loads_handles_code_fences():
    assert safe_json_loads('```json\n{"clauses": []}\n```') == {"clauses": []}
    assert "_parse_error" in safe_json_loads("not json")


def test_mock_pipeline_flags_high_risk():
    state = run_nodes({"file_path": SAMPLE_PATH, "flags": [], "errors": []})
    categories = state["risk_assessment"]["categories_found"]

    assert "Uncapped Liability" in categories
    assert "Exclusivity" in categories
    assert state["risk_assessment"]["risk_level"] == "high"
    assert "requires_human_review" in state["flags"]


def test_hallucinated_quote_is_rejected(monkeypatch):
    section = {"section_id": 0, "start": 0, "end": 60, "text": "Customer shall purchase services exclusively from Provider."}
    reply = {
        "clauses": [
            {"category": "Exclusivity", "text": "Customer shall purchase services exclusively from Provider."},
            {"category": "Non-Compete", "text": "Customer shall never compete with Provider anywhere."},
        ]
    }
    monkeypatch.setattr(agents, "run_json_llm", lambda system, user: reply)

    accepted, rejected, errors = extract_clauses_from_section(section)

    assert [clause["category"] for clause in accepted] == ["Exclusivity"]
    assert rejected[0]["reason"] == "Quote not found in the section."
    assert errors == []


def test_bad_json_is_retried(monkeypatch):
    replies = iter([safe_json_loads("not json"), json.loads('{"clauses": []}')])
    monkeypatch.setattr(agents, "run_json_llm", lambda system, user: next(replies))

    section = {"section_id": 0, "start": 0, "end": 10, "text": "Some text."}
    accepted, rejected, errors = extract_clauses_from_section(section)

    assert accepted == [] and errors == []


def test_graph_pauses_for_human_review():
    pytest.importorskip("langgraph")
    from graph import after_risk_assessment, build_graph

    assert after_risk_assessment({"risk_assessment": {"risk_level": "high"}}) == "human_review_agent"
    assert after_risk_assessment({"risk_assessment": {"risk_level": "medium"}}) == "final_report_agent"

    graph = build_graph()
    config = {"configurable": {"thread_id": "test"}}
    graph.invoke({"file_path": SAMPLE_PATH, "flags": [], "errors": []}, config)

    assert graph.get_state(config).next == ("human_review_agent",)

    graph.update_state(config, {"reviewer_decision": "approve"})
    graph.invoke(None, config)

    report = graph.get_state(config).values["final_report"]
    assert report["reviewer_decision"] == "approve"
    assert report["risk_level"] == "high"
