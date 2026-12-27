TARGET_CATEGORIES = [
    "Governing Law",
    "Cap On Liability",
    "Uncapped Liability",
    "Non-Compete",
    "Exclusivity",
    "Renewal Term",
    "Notice Period To Terminate Renewal",
    "Termination For Convenience",
    "Change Of Control",
    "Anti-Assignment",
]

CATEGORY_DEFINITIONS = {
    "Governing Law":                      "Which state or country's law governs the contract.",
    "Cap On Liability":                   "A limit on the amount of damages a party can be liable for.",
    "Uncapped Liability":                 "Liability that is explicitly unlimited or excluded from a cap.",
    "Non-Compete":                        "A restriction on a party competing with the counterparty.",
    "Exclusivity":                        "An exclusive dealing commitment, such as exclusive supply or territory.",
    "Renewal Term":                       "The contract renews automatically after the initial term.",
    "Notice Period To Terminate Renewal": "Notice required to stop an automatic renewal.",
    "Termination For Convenience":        "A party may terminate without cause.",
    "Change Of Control":                  "Rights triggered when a party is acquired or merges.",
    "Anti-Assignment":                    "Assignment requires consent or is prohibited.",
}

RISK_LEVELS = [
    "none",
    "low",
    "medium",
    "high",
]

RISK_ORDER = {
    "none":   0,
    "low":    1,
    "medium": 2,
    "high":   3,
}

HEADING_PATTERN = r"""^\s*(
    (ARTICLE|Article)\s+[IVXLC\d]+
  | (SECTION|Section)\s+\d+(\.\d+)*
  | \d{1,2}(\.\d{1,2}){0,3}\.?\s+\S
  | [A-Z][A-Z \-&]{3,60}$
)"""

MOCK_KEYWORDS = {
    "Governing Law":                      ["governed by", "laws of the state", "governing law"],
    "Cap On Liability":                   ["shall not exceed", "aggregate liability", "maximum liability"],
    "Uncapped Liability":                 ["unlimited", "shall not be subject to any cap"],
    "Non-Compete":                        ["shall not compete", "non-compete", "competing business"],
    "Exclusivity":                        ["exclusively", "exclusive"],
    "Renewal Term":                       ["automatically renew"],
    "Notice Period To Terminate Renewal": ["notice of non-renewal", "prior to the end of the then-current term"],
    "Termination For Convenience":        ["for convenience", "without cause"],
    "Change Of Control":                  ["change of control", "merger", "acquisition of"],
    "Anti-Assignment":                    ["may not assign", "may assign this agreement", "without the prior written consent"],
}

AGENT_NAMES = {
    "intake_agent":           "Contract Intake",
    "section_split_agent":    "Section Splitting",
    "clause_extraction_agent": "Clause Extraction",
    "risk_assessment_agent":  "Risk Assessment",
    "human_review_agent":     "Human Review",
    "final_report_agent":     "Final Report",
}
