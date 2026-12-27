import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional


CATEGORY_RE = re.compile(r'"([^"]+)"')


def category_from_question(question: str) -> Optional[str]:
    match = CATEGORY_RE.search(question or "")
    return match.group(1) if match else None


def group_records(records: Any, categories: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    contracts: Dict[str, Dict[str, Any]] = {}

    for record in records:
        contract_id = record["title"]
        contract = contracts.setdefault(contract_id, {
            "contract_id": contract_id,
            "text":        record["context"],
            "gold":        [],
        })

        category = category_from_question(record["question"])
        if category is None or (categories and category not in categories):
            continue

        answers = record["answers"]
        for text, start in zip(answers["text"], answers["answer_start"]):
            contract["gold"].append({
                "category": category,
                "text":     text,
                "start":    int(start),
            })

    return list(contracts.values())


def read_local_cuad(path: str) -> List[Dict[str, Any]]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    records = []

    for document in raw["data"]:
        for paragraph in document["paragraphs"]:
            for qa in paragraph["qas"]:
                records.append({
                    "title":    document["title"],
                    "context":  paragraph["context"],
                    "question": qa["question"],
                    "answers": {
                        "text":         [answer["text"] for answer in qa["answers"]],
                        "answer_start": [answer["answer_start"] for answer in qa["answers"]],
                    },
                })

    return records


def load_cuad(
    split: str = "test",
    limit: Optional[int] = None,
    categories: Optional[List[str]] = None,
    local_path: Optional[str] = None,
) -> List[Dict[str, Any]]:
    if local_path:
        records = read_local_cuad(local_path)
    else:
        from datasets import load_dataset
        records = load_dataset("theatticusproject/cuad-qa", split=split)

    contracts = group_records(records, categories)
    return contracts[:limit] if limit else contracts


def read_contract_file(path: str) -> Dict[str, Any]:
    file_path = Path(path)

    return {
        "contract_id": file_path.stem,
        "text":        file_path.read_text(encoding="utf-8"),
        "gold":        [],
    }
