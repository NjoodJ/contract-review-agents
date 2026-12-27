r"""
The review pipeline as a LangGraph state machine.

    ingest -> extract -> assess_risk -> (HIGH?) -> human_review -> report
                                     \-> report

Three stages, split by failure mode rather than by step: ingestion fails on
parsing, extraction fails on reading, risk fails on logic. Only extraction
uses a model. Each stage writes its result to shared state, so a failure is
always traceable to one stage.

High-risk contracts pause before human review. The checkpointer keeps the
run's state, so a reviewer can approve or reject and the graph resumes
exactly where it stopped.
"""

from typing import Annotated, TypedDict

from .extraction import extract_section
from .ingestion import split_sections
from .llm import ChatFn
from .risk import assess, overall_level


def _concat(a: list, b: list) -> list:
    return a + b


class ReviewState(TypedDict, total=False):
    contract_id: str
    text: str
    sections: list[dict]
    findings: list[dict]
    flags: list[dict]
    risk_level: str
    reviewer_decision: str
    errors: Annotated[list[str], _concat]
    trace: Annotated[list[str], _concat]


# ---------- nodes ----------

def ingest(state: ReviewState) -> dict:
    sections = split_sections(state["text"])
    return {
        "sections": [{"section_id": s.section_id, "start": s.start,
                      "end": s.end, "text": s.text} for s in sections],
        "trace": [f"ingest: {len(sections)} sections"],
    }


def make_extract(chat: ChatFn):
    from .ingestion import Section

    def extract(state: ReviewState) -> dict:
        findings, errors = [], []
        for s in state["sections"]:
            found, errs = extract_section(chat, Section(**s))
            findings += found
            errors += errs
        return {"findings": findings, "errors": errors,
                "trace": [f"extract: {len(findings)} clauses, {len(errors)} rejected"]}

    return extract


def assess_risk(state: ReviewState) -> dict:
    cats = {f["category"] for f in state.get("findings", [])}
    flags = assess(cats)
    level = overall_level(flags)
    return {
        "flags": [f.__dict__ for f in flags],
        "risk_level": level,
        "trace": [f"assess_risk: {level} ({len(flags)} flags)"],
    }


def human_review(state: ReviewState) -> dict:
    # Runs only after a reviewer resumes the graph with a decision.
    decision = state.get("reviewer_decision", "pending")
    return {"trace": [f"human_review: {decision}"]}


def report(state: ReviewState) -> dict:
    return {"trace": ["report: done"]}


# ---------- routing ----------

def route_after_risk(state: ReviewState) -> str:
    """HIGH risk goes to a human. Everything else goes straight to report."""
    return "human_review" if state.get("risk_level") == "HIGH" else "report"


def build_graph(chat: ChatFn, checkpointer=None):
    from langgraph.checkpoint.memory import MemorySaver
    from langgraph.graph import END, START, StateGraph

    g = StateGraph(ReviewState)
    g.add_node("ingest", ingest)
    g.add_node("extract", make_extract(chat))
    g.add_node("assess_risk", assess_risk)
    g.add_node("human_review", human_review)
    g.add_node("report", report)

    g.add_edge(START, "ingest")
    g.add_edge("ingest", "extract")
    g.add_edge("extract", "assess_risk")
    g.add_conditional_edges("assess_risk", route_after_risk,
                            {"human_review": "human_review", "report": "report"})
    g.add_edge("human_review", "report")
    g.add_edge("report", END)

    return g.compile(checkpointer=checkpointer or MemorySaver(),
                     interrupt_before=["human_review"])
