"""
Extraction agent: find the target clauses in each section.

This is the stage that fails on retrieval and reading, so it is the one
that needs a model. It sees one section at a time plus short category
definitions, and must quote the clause text verbatim. Verbatim quotes are
checkable: if the quoted text is not in the section, the extraction is
rejected rather than trusted.
"""

from pydantic import BaseModel, Field

from .config import CATEGORY_DEFINITIONS, TARGET_CATEGORIES
from .ingestion import Section
from .llm import ChatFn, structured_call


class Finding(BaseModel):
    category: str
    text: str = Field(min_length=10)


class Findings(BaseModel):
    findings: list[Finding]


SYSTEM_PROMPT = """You review commercial contracts.
For the contract section you are given, find clauses that belong to the listed categories.
Quote each clause exactly as written in the section. Do not paraphrase.
If no clause in the section matches a category, leave it out.
Reply with JSON only: {"findings": [{"category": "...", "text": "..."}]}"""


def _category_block(categories) -> str:
    return "\n".join(f"- {c}: {CATEGORY_DEFINITIONS[c]}" for c in categories)


def _normalise(s: str) -> str:
    return " ".join(s.split()).lower()


def extract_section(
    chat: ChatFn,
    section: Section,
    categories: tuple[str, ...] = TARGET_CATEGORIES,
    max_retries: int = 2,
) -> tuple[list[dict], list[str]]:
    """Return (accepted findings, errors) for one section."""
    user = (
        f"Categories:\n{_category_block(categories)}\n\n"
        f"Contract section:\n\"\"\"\n{section.text}\n\"\"\""
    )
    result, error = structured_call(chat, SYSTEM_PROMPT, user, Findings, max_retries)
    if result is None:
        return [], [f"section {section.section_id}: {error}"]

    accepted, errors = [], []
    haystack = _normalise(section.text)
    for f in result.findings:
        if f.category not in categories:
            errors.append(f"section {section.section_id}: unknown category {f.category!r}")
        elif _normalise(f.text) not in haystack:
            # The model quoted something that is not in the section.
            errors.append(f"section {section.section_id}: unverifiable quote for {f.category}")
        else:
            accepted.append({"category": f.category, "text": f.text,
                             "section_id": section.section_id})
    return accepted, errors
