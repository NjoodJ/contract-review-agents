"""
Risk classification: deterministic rules over extracted clauses.

The model interprets, the code decides. Whether a contract has uncapped
liability is a judgement the business has already made; it should not
change because a model sampled differently today. Keeping the rules in code
makes every risk flag explainable, testable, and reviewable by a lawyer.

This stage fails on logic, so it is evaluated on logic: given the gold
clauses, do the rules produce the expected flags?
"""

from dataclasses import dataclass

LEVELS = {"NONE": 0, "LOW": 1, "MEDIUM": 2, "HIGH": 3}


@dataclass(frozen=True)
class RiskFlag:
    rule: str
    level: str
    reason: str


def assess(categories_found: set[str]) -> list[RiskFlag]:
    """Apply the rule set to the set of clause categories present."""
    has = categories_found.__contains__
    flags: list[RiskFlag] = []

    if has("Uncapped Liability"):
        flags.append(RiskFlag("uncapped_liability", "HIGH",
                              "Liability is explicitly uncapped or excluded from the cap."))
    elif not has("Cap On Liability"):
        flags.append(RiskFlag("no_liability_cap", "MEDIUM",
                              "No limitation of liability clause was found."))

    if has("Renewal Term") and not has("Notice Period To Terminate Renewal"):
        flags.append(RiskFlag("auto_renewal_no_exit", "MEDIUM",
                              "Contract auto-renews with no notice window to stop it."))

    if has("Non-Compete"):
        flags.append(RiskFlag("non_compete", "MEDIUM",
                              "A non-compete restricts future business."))

    if has("Exclusivity"):
        flags.append(RiskFlag("exclusivity", "MEDIUM",
                              "An exclusivity commitment limits other partners."))

    if has("Change Of Control"):
        flags.append(RiskFlag("change_of_control", "LOW",
                              "Rights are triggered on acquisition or merger."))

    if not has("Governing Law"):
        flags.append(RiskFlag("no_governing_law", "MEDIUM",
                              "No governing law clause was found."))

    return flags


def overall_level(flags: list[RiskFlag]) -> str:
    if not flags:
        return "NONE"
    return max(flags, key=lambda f: LEVELS[f.level]).level
