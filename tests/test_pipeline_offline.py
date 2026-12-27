"""
The full ingest -> extract -> risk path with a scripted model in place of a
real one. It checks the wiring and the guards (JSON retry, quote
verification) without needing a server.
"""

import json
from pathlib import Path

from src.extraction import extract_section
from src.graph import assess_risk, ingest, route_after_risk
from src.ingestion import Section
from src.llm import parse_json, structured_call
from src.extraction import Findings

SAMPLE = (Path(__file__).parent.parent / "examples" / "sample_contract.txt").read_text()


def scripted(*replies):
    it = iter(replies)
    return lambda system, user: next(it)


def test_parse_json_handles_code_fences():
    assert parse_json('```json\n{"findings": []}\n```') == {"findings": []}


def test_structured_call_retries_after_bad_json():
    chat = scripted("not json", '{"findings": []}')
    result, error = structured_call(chat, "s", "u", Findings, max_retries=1)
    assert result is not None and error is None


def test_structured_call_gives_up():
    chat = scripted("nope", "still nope")
    result, error = structured_call(chat, "s", "u", Findings, max_retries=1)
    assert result is None and error


def test_hallucinated_quote_is_rejected():
    section = Section(0, 0, len(SAMPLE), SAMPLE)
    reply = json.dumps({"findings": [
        {"category": "Exclusivity", "text": "Customer shall purchase analytics services exclusively from Provider"},
        {"category": "Non-Compete", "text": "Customer shall never compete with Provider anywhere"},
    ]})
    found, errors = extract_section(scripted(reply), section)
    assert [f["category"] for f in found] == ["Exclusivity"]
    assert len(errors) == 1


def test_high_risk_routes_to_human():
    state = {"text": SAMPLE, "trace": [], "errors": []}
    state |= ingest(state)
    state["findings"] = [{"category": "Uncapped Liability", "text": "x", "section_id": 0}]
    state |= assess_risk(state)
    assert state["risk_level"] == "HIGH"
    assert route_after_risk(state) == "human_review"


def test_medium_risk_goes_to_report():
    state = {"findings": [{"category": "Exclusivity", "text": "x", "section_id": 0},
                          {"category": "Cap On Liability", "text": "x", "section_id": 0},
                          {"category": "Governing Law", "text": "x", "section_id": 0}]}
    state |= assess_risk(state)
    assert state["risk_level"] == "MEDIUM"
    assert route_after_risk(state) == "report"
