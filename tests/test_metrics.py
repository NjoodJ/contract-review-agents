from src.data import Contract, GoldClause, _from_squad_records
from src.evaluate import RunResult, eval_extraction, eval_ingestion, eval_risk, prf, token_f1


def test_token_f1():
    assert token_f1("the cap is ten", "the cap is ten") == 1.0
    assert token_f1("abc", "xyz") == 0.0
    assert 0 < token_f1("liability cap of ten", "the cap of liability") < 1


def test_prf():
    s = prf(tp=8, fp=2, fn=2)
    assert round(s["precision"], 2) == 0.8 and round(s["recall"], 2) == 0.8


def test_category_parsed_from_cuad_question():
    records = [{
        "title": "c1", "context": "Governed by the laws of New York.",
        "question": 'Highlight the parts (if any) of this contract related to "Governing Law" that should be reviewed by a lawyer.',
        "answers": {"text": ["the laws of New York"], "answer_start": [13]},
    }]
    [c] = _from_squad_records(records, None)
    assert c.gold[0].category == "Governing Law"


def test_extraction_and_risk_eval():
    gold = Contract("c1", "text", [GoldClause("Governing Law", "laws of New York", 0),
                                    GoldClause("Uncapped Liability", "unlimited liability", 0)])
    run = RunResult("c1", [{"category": "Governing Law", "text": "laws of New York"}])
    ext = eval_extraction([gold], [run])
    assert ext["per_category"]["Governing Law"]["f1"] == 1.0
    assert ext["per_category"]["Uncapped Liability"]["recall"] == 0.0
    risk = eval_risk([gold], [run])
    assert risk["overall_level_agreement"] == 0.0   # HIGH missed -> MEDIUM


def test_ingestion_eval_runs():
    text = "1. Term\nThis lasts one year.\n\n2. Law\nGoverned by the laws of New York."
    c = Contract("c1", text, [GoldClause("Governing Law", "laws of New York", text.index("laws"))])
    out = eval_ingestion([c], fixed_size=40)
    assert out["structure_aware"] == 1.0
