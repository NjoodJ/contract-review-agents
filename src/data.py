"""
CUAD loading.

CUAD (Contract Understanding Atticus Dataset) has 510 commercial contracts
annotated by lawyers across 41 clause categories. It ships in SQuAD format:
one question per (contract, category) pair, with the clause spans as
answers. An empty answer list means the clause does not appear.

That gold annotation is what makes per-stage evaluation possible here: we
know exactly which clauses exist in each contract and where they are.
"""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

CATEGORY_RE = re.compile(r'"([^"]+)"')


@dataclass
class GoldClause:
    category: str
    text: str
    start: int


@dataclass
class Contract:
    contract_id: str
    text: str
    gold: list[GoldClause] = field(default_factory=list)

    def gold_categories(self) -> set[str]:
        return {g.category for g in self.gold}


def _category_from_question(question: str) -> str | None:
    match = CATEGORY_RE.search(question)
    return match.group(1) if match else None


def _from_squad_records(records, categories: set[str] | None) -> list[Contract]:
    """Group SQuAD-style records (one per question) into contracts."""
    contracts: dict[str, Contract] = {}
    for rec in records:
        cid = rec["title"]
        contract = contracts.setdefault(cid, Contract(cid, rec["context"]))
        category = _category_from_question(rec["question"])
        if category is None or (categories and category not in categories):
            continue
        answers = rec["answers"]
        for text, start in zip(answers["text"], answers["answer_start"]):
            contract.gold.append(GoldClause(category, text, int(start)))
    return list(contracts.values())


def load_cuad(
    split: str = "test",
    limit: int | None = None,
    categories: tuple[str, ...] | None = None,
    local_path: str | None = None,
) -> list[Contract]:
    """
    Load CUAD as Contract objects.

    local_path: path to CUAD_v1.json (SQuAD format) if you downloaded the
    release directly. Otherwise the Hugging Face copy is used.
    """
    cats = set(categories) if categories else None

    if local_path:
        raw = json.loads(Path(local_path).read_text(encoding="utf-8"))
        records = []
        for doc in raw["data"]:
            for para in doc["paragraphs"]:
                for qa in para["qas"]:
                    records.append({
                        "title": doc["title"],
                        "context": para["context"],
                        "question": qa["question"],
                        "answers": {
                            "text": [a["text"] for a in qa["answers"]],
                            "answer_start": [a["answer_start"] for a in qa["answers"]],
                        },
                    })
    else:
        # Imported here so the rest of the package works without `datasets`.
        from datasets import load_dataset
        records = load_dataset("theatticusproject/cuad-qa", split=split)

    contracts = _from_squad_records(records, cats)
    return contracts[:limit] if limit else contracts


def load_text_contract(path: str) -> Contract:
    """Wrap a plain-text contract for review (no gold labels)."""
    p = Path(path)
    return Contract(contract_id=p.stem, text=p.read_text(encoding="utf-8"))
