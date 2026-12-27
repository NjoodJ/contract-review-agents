from typing import Any, Dict, Iterable, List

from constants import RISK_ORDER


def _flag(rule: str, level: str, reason: str) -> Dict[str, str]:
    return {
        "rule":   rule,
        "level":  level,
        "reason": reason,
    }


def assess_risk(categories_found: Iterable[str]) -> List[Dict[str, str]]:
    found = set(categories_found or [])
    flags: List[Dict[str, str]] = []

    if "Uncapped Liability" in found:
        flags.append(_flag("uncapped_liability", "high",
                           "Liability is explicitly unlimited or excluded from the cap."))
    elif "Cap On Liability" not in found:
        flags.append(_flag("no_liability_cap", "medium",
                           "No limitation of liability clause was found."))

    if "Renewal Term" in found and "Notice Period To Terminate Renewal" not in found:
        flags.append(_flag("auto_renewal_no_exit", "medium",
                           "The contract renews automatically with no notice window to stop it."))

    if "Non-Compete" in found:
        flags.append(_flag("non_compete", "medium",
                           "A non-compete clause restricts future business."))

    if "Exclusivity" in found:
        flags.append(_flag("exclusivity", "medium",
                           "An exclusivity commitment limits working with other partners."))

    if "Change Of Control" in found:
        flags.append(_flag("change_of_control", "low",
                           "Rights are triggered on acquisition or merger."))

    if "Governing Law" not in found:
        flags.append(_flag("no_governing_law", "medium",
                           "No governing law clause was found."))

    return flags


def overall_risk_level(flags: List[Dict[str, Any]]) -> str:
    if not flags:
        return "none"

    return max((flag["level"] for flag in flags), key=lambda level: RISK_ORDER[level])
