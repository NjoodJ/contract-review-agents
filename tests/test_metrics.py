from evaluate import evaluate_extraction, evaluate_ingestion, evaluate_risk
from tools.cuad_loader import group_records
from utils.metrics import precision_recall_f1, token_f1


def test_token_f1():
    assert token_f1("the cap is ten", "the cap is ten") == 1.0
    assert token_f1("abc", "xyz") == 0.0
    assert 0 < token_f1("liability cap of ten", "the cap of liability") < 1


def test_precision_recall_f1():
    scores = precision_recall_f1(tp=8, fp=2, fn=2)

    assert round(scores["precision"], 2) == 0.8
    assert round(scores["recall"], 2) == 0.8


def test_category_parsed_from_cuad_question():
    records = [{
        "title":    "c1",
        "context":  "Governed by the laws of New York.",
        "question": 'Highlight the parts (if any) of this contract related to "Governing Law" that should be reviewed by a lawyer.',
        "answers":  {"text": ["the laws of New York"], "answer_start": [13]},
    }]

    contract = group_records(records)[0]
    assert contract["gold"][0]["category"] == "Governing Law"


def test_extraction_and_risk_evaluation():
    contract = {
        "contract_id": "c1",
        "text":        "text",
        "gold": [
            {"category": "Governing Law", "text": "laws of New York", "start": 0},
            {"category": "Uncapped Liability", "text": "unlimited liability", "start": 0},
        ],
    }
    run = {
        "contract_id": "c1",
        "clauses":     [{"category": "Governing Law", "text": "laws of New York"}],
        "rejected":    [],
        "errors":      [],
    }

    extraction = evaluate_extraction([contract], [run])
    assert extraction["per_category"]["Governing Law"]["f1"] == 1.0
    assert extraction["per_category"]["Uncapped Liability"]["recall"] == 0.0

    risk = evaluate_risk([contract], [run])
    assert risk["level_agreement"] == 0.0


def test_ingestion_evaluation():
    text = "1. Term\nThis lasts one year.\n\n2. Law\nGoverned by the laws of New York."
    contract = {
        "contract_id": "c1",
        "text":        text,
        "gold":        [{"category": "Governing Law", "text": "laws of New York", "start": text.index("laws")}],
    }

    assert evaluate_ingestion([contract], fixed_size=40)["structure_aware"] == 1.0
