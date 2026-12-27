import re
from typing import Any, Dict, List, Tuple

from config import MAX_LLM_RETRIES
from constants import CATEGORY_DEFINITIONS, TARGET_CATEGORIES
from llm import run_json_llm
from prompts import CLAUSE_EXTRACTION_PROMPT, RETRY_NOTE
from tools.cuad_loader import read_contract_file
from utils.risk_rules import assess_risk, overall_risk_level
from utils.sections import split_sections


def normalize_text(text: str) -> str:
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    return text.strip()


def normalize_for_match(text: str) -> str:
    return " ".join((text or "").split()).lower()


def ensure_list(value: Any) -> list:
    if value is None:
        return []

    if isinstance(value, list):
        return value

    if isinstance(value, str):
        text = value.strip()
        if not text:
            return []
        return [text]

    return [str(value)]


def ensure_dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def build_extraction_prompt(section_text: str) -> str:
    categories = "\n".join(
        f"- {category}: {CATEGORY_DEFINITIONS[category]}"
        for category in TARGET_CATEGORIES
    )

    return f"""
Categories:
{categories}

Contract section:
\"\"\"
{section_text}
\"\"\"
""".strip()


def call_extraction_llm(section_text: str) -> Tuple[Dict[str, Any], str]:
    user_prompt = build_extraction_prompt(section_text)
    error = ""

    for _ in range(MAX_LLM_RETRIES + 1):
        result = ensure_dict(run_json_llm(CLAUSE_EXTRACTION_PROMPT, user_prompt))

        if "error" in result:
            return {}, result["error"]

        if "_parse_error" in result:
            error = result["_parse_error"]
        elif not isinstance(result.get("clauses"), list):
            error = "Missing 'clauses' list."
        else:
            return result, ""

        user_prompt = build_extraction_prompt(section_text) + "\n" + RETRY_NOTE.format(error=error)

    return {}, error


def extract_clauses_from_section(section: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[str]]:
    result, error = call_extraction_llm(section["text"])

    if error:
        return [], [], [f"Section {section['section_id']}: {error}"]

    accepted: List[Dict[str, Any]] = []
    rejected: List[Dict[str, Any]] = []
    haystack = normalize_for_match(section["text"])

    for item in ensure_list(result.get("clauses")):
        item = ensure_dict(item)
        category = str(item.get("category") or "").strip()
        text = str(item.get("text") or "").strip()

        clause = {
            "category":   category,
            "text":       text,
            "section_id": section["section_id"],
        }

        if category not in TARGET_CATEGORIES:
            rejected.append({**clause, "reason": "Unknown category."})
        elif len(text) < 10:
            rejected.append({**clause, "reason": "Quote is too short."})
        elif normalize_for_match(text) not in haystack:
            rejected.append({**clause, "reason": "Quote not found in the section."})
        else:
            accepted.append(clause)

    return accepted, rejected, []


def intake_node(state: Dict[str, Any]) -> Dict[str, Any]:
    errors = list(state.get("errors") or [])
    contract_id = state.get("contract_id")
    contract_text = state.get("contract_text")

    if state.get("file_path"):
        contract = read_contract_file(state["file_path"])
        contract_id = contract_id or contract["contract_id"]
        contract_text = contract["text"]

    if not (contract_text or "").strip():
        errors.append("Contract text is empty.")

    return {
        "contract_id":   contract_id or "contract",
        "contract_text": contract_text or "",
        "clean_text":    normalize_text(contract_text),
        "flags":         list(state.get("flags") or []),
        "errors":        errors,
    }


def section_split_node(state: Dict[str, Any]) -> Dict[str, Any]:
    sections = split_sections(state.get("clean_text") or "")

    return {
        "sections": sections,
    }


def clause_extraction_node(state: Dict[str, Any]) -> Dict[str, Any]:
    errors = list(state.get("errors") or [])
    clauses: List[Dict[str, Any]] = []
    rejected: List[Dict[str, Any]] = []

    for section in state.get("sections") or []:
        accepted, dropped, section_errors = extract_clauses_from_section(section)
        clauses.extend(accepted)
        rejected.extend(dropped)
        errors.extend(section_errors)

    return {
        "clauses":          clauses,
        "rejected_clauses": rejected,
        "errors":           errors,
    }


def risk_assessment_node(state: Dict[str, Any]) -> Dict[str, Any]:
    categories_found = sorted({clause["category"] for clause in state.get("clauses") or []})
    risk_flags = assess_risk(categories_found)
    risk_level = overall_risk_level(risk_flags)

    flags = list(state.get("flags") or [])
    if risk_level == "high":
        flags.append("requires_human_review")

    return {
        "risk_assessment": {
            "risk_level":       risk_level,
            "categories_found": categories_found,
            "risk_flags":       risk_flags,
        },
        "flags": flags,
    }


def human_review_node(state: Dict[str, Any]) -> Dict[str, Any]:
    decision = state.get("reviewer_decision") or "pending"

    return {
        "reviewer_decision": decision,
    }


def final_report_node(state: Dict[str, Any]) -> Dict[str, Any]:
    risk = ensure_dict(state.get("risk_assessment"))
    clauses = state.get("clauses") or []

    clauses_by_category: Dict[str, List[str]] = {}
    for clause in clauses:
        clauses_by_category.setdefault(clause["category"], []).append(clause["text"])

    missing_categories = [
        category for category in TARGET_CATEGORIES
        if category not in clauses_by_category
    ]

    return {
        "final_report": {
            "contract_id":         state.get("contract_id"),
            "risk_level":          risk.get("risk_level", "none"),
            "risk_flags":          risk.get("risk_flags", []),
            "reviewer_decision":   state.get("reviewer_decision"),
            "clauses_by_category": clauses_by_category,
            "missing_categories":  missing_categories,
            "sections_reviewed":   len(state.get("sections") or []),
            "rejected_clauses":    len(state.get("rejected_clauses") or []),
            "errors":              state.get("errors") or [],
            "disclaimer":          "This review supports a lawyer's work and is not legal advice.",
        }
    }
