from typing import Any, Dict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

from agents import (
    clause_extraction_node,
    final_report_node,
    human_review_node,
    intake_node,
    risk_assessment_node,
    section_split_node,
)
from state import ContractGraphState


def after_risk_assessment(state: Dict[str, Any]) -> str:
    risk = state.get("risk_assessment") or {}

    if risk.get("risk_level") == "high":
        return "human_review_agent"

    return "final_report_agent"


def build_graph():
    workflow = StateGraph(ContractGraphState)

    workflow.add_node("intake_agent",            intake_node)
    workflow.add_node("section_split_agent",     section_split_node)
    workflow.add_node("clause_extraction_agent", clause_extraction_node)
    workflow.add_node("risk_assessment_agent",   risk_assessment_node)
    workflow.add_node("human_review_agent",      human_review_node)
    workflow.add_node("final_report_agent",      final_report_node)

    workflow.set_entry_point("intake_agent")

    workflow.add_edge("intake_agent",            "section_split_agent")
    workflow.add_edge("section_split_agent",     "clause_extraction_agent")
    workflow.add_edge("clause_extraction_agent", "risk_assessment_agent")

    workflow.add_conditional_edges(
        "risk_assessment_agent",
        after_risk_assessment,
        {
            "human_review_agent": "human_review_agent",
            "final_report_agent": "final_report_agent",
        },
    )

    workflow.add_edge("human_review_agent",      "final_report_agent")
    workflow.add_edge("final_report_agent",      END)

    return workflow.compile(
        checkpointer=MemorySaver(),
        interrupt_before=["human_review_agent"],
    )


app_graph = build_graph()
