from typing import Any, Dict, List, Optional, TypedDict


class ContractGraphState(TypedDict, total=False):
    contract_id: Optional[str]
    file_path: Optional[str]
    contract_text: Optional[str]
    clean_text: Optional[str]

    sections: List[Dict[str, Any]]
    clauses: List[Dict[str, Any]]
    rejected_clauses: List[Dict[str, Any]]

    risk_assessment: Optional[Dict[str, Any]]
    reviewer_decision: Optional[str]
    final_report: Optional[Dict[str, Any]]

    flags: List[str]
    errors: List[str]
