import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from config import FIXED_CHUNK_CHARS
from constants import TARGET_CATEGORIES
from utils.metrics import precision_recall_f1, token_f1
from utils.risk_rules import assess_risk, overall_risk_level
from utils.sections import span_intact, split_fixed, split_sections


def evaluate_ingestion(contracts: List[Dict[str, Any]], fixed_size: int = FIXED_CHUNK_CHARS) -> Dict[str, Any]:
    kept = {"structure_aware": 0, "fixed_size": 0}
    total = 0

    for contract in contracts:
        structured = split_sections(contract["text"])
        fixed = split_fixed(contract["text"], fixed_size)

        for gold in contract["gold"]:
            total += 1
            kept["structure_aware"] += span_intact(structured, gold["start"], len(gold["text"]))
            kept["fixed_size"] += span_intact(fixed, gold["start"], len(gold["text"]))

    return {
        "structure_aware": kept["structure_aware"] / total if total else 0.0,
        "fixed_size":      kept["fixed_size"] / total if total else 0.0,
        "gold_spans":      total,
    }


def run_extraction(contracts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    from agents import extract_clauses_from_section

    runs = []

    for index, contract in enumerate(contracts, 1):
        clauses, rejected, errors = [], [], []

        for section in split_sections(contract["text"]):
            accepted, dropped, section_errors = extract_clauses_from_section(section)
            clauses.extend(accepted)
            rejected.extend(dropped)
            errors.extend(section_errors)

        runs.append({
            "contract_id": contract["contract_id"],
            "clauses":     clauses,
            "rejected":    rejected,
            "errors":      errors,
        })

        print(f"[{index}/{len(contracts)}] {contract['contract_id'][:55]} "
              f"| clauses: {len(clauses)} | rejected: {len(rejected)} | errors: {len(errors)}")

    return runs


def evaluate_extraction(contracts: List[Dict[str, Any]], runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    counts = defaultdict(Counter)
    span_scores = []

    for contract, run in zip(contracts, runs):
        gold_by_category = defaultdict(list)
        for gold in contract["gold"]:
            gold_by_category[gold["category"]].append(gold["text"])

        pred_by_category = defaultdict(list)
        for clause in run["clauses"]:
            pred_by_category[clause["category"]].append(clause["text"])

        for category in TARGET_CATEGORIES:
            in_gold = bool(gold_by_category[category])
            in_pred = bool(pred_by_category[category])

            counts[category]["tp"] += in_gold and in_pred
            counts[category]["fp"] += in_pred and not in_gold
            counts[category]["fn"] += in_gold and not in_pred

            if in_gold and in_pred:
                for predicted in pred_by_category[category]:
                    span_scores.append(max(token_f1(predicted, gold) for gold in gold_by_category[category]))

    total = Counter()
    for category in TARGET_CATEGORIES:
        total.update(counts[category])

    return {
        "per_category": {
            category: precision_recall_f1(counts[category]["tp"], counts[category]["fp"], counts[category]["fn"])
            for category in TARGET_CATEGORIES
        },
        "micro":         precision_recall_f1(total["tp"], total["fp"], total["fn"]),
        "span_token_f1": sum(span_scores) / len(span_scores) if span_scores else 0.0,
        "rejected":      sum(len(run["rejected"]) for run in runs),
        "errors":        sum(len(run["errors"]) for run in runs),
    }


def evaluate_risk(contracts: List[Dict[str, Any]], runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    tp = fp = fn = level_match = 0

    for contract, run in zip(contracts, runs):
        gold_flags = assess_risk({gold["category"] for gold in contract["gold"]})
        pred_flags = assess_risk({clause["category"] for clause in run["clauses"]})

        gold_rules = {flag["rule"] for flag in gold_flags}
        pred_rules = {flag["rule"] for flag in pred_flags}

        tp += len(gold_rules & pred_rules)
        fp += len(pred_rules - gold_rules)
        fn += len(gold_rules - pred_rules)
        level_match += overall_risk_level(gold_flags) == overall_risk_level(pred_flags)

    scores = precision_recall_f1(tp, fp, fn)
    scores["level_agreement"] = level_match / len(contracts) if contracts else 0.0
    return scores


def build_markdown_report(
    ingestion: Dict[str, Any],
    extraction: Optional[Dict[str, Any]],
    risk: Optional[Dict[str, Any]],
    n_contracts: int,
) -> str:
    lines = [
        f"# Evaluation Report — {n_contracts} CUAD contracts",
        "",
        "## Stage 1: Ingestion",
        "",
        "| Splitter | Gold spans kept intact |",
        "|----------|------------------------|",
        f"| Structure-aware | {ingestion['structure_aware']:.1%} |",
        f"| Fixed-size ({FIXED_CHUNK_CHARS} chars) | {ingestion['fixed_size']:.1%} |",
        "",
        f"Gold clause spans: {ingestion['gold_spans']}",
    ]

    if extraction:
        micro = extraction["micro"]
        lines += [
            "",
            "## Stage 2: Clause Extraction",
            "",
            f"- Micro Precision / Recall / F1: **{micro['precision']:.2f} / {micro['recall']:.2f} / {micro['f1']:.2f}**",
            f"- Quoted span token F1: **{extraction['span_token_f1']:.2f}**",
            f"- Rejected quotes: {extraction['rejected']}",
            f"- LLM errors: {extraction['errors']}",
            "",
            "| Category | Precision | Recall | F1 | Support |",
            "|----------|-----------|--------|----|---------|",
        ]
        for category, scores in extraction["per_category"].items():
            lines.append(
                f"| {category} | {scores['precision']:.2f} | {scores['recall']:.2f} "
                f"| {scores['f1']:.2f} | {scores['support']} |"
            )

    if risk:
        lines += [
            "",
            "## Stage 3: Risk Assessment",
            "",
            f"- Flag Precision / Recall / F1 vs gold clauses: "
            f"**{risk['precision']:.2f} / {risk['recall']:.2f} / {risk['f1']:.2f}**",
            f"- Overall risk level agreement: **{risk['level_agreement']:.1%}**",
        ]

    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--local-path", default=None)
    ap.add_argument("--ingestion-only", action="store_true")
    ap.add_argument("--output", "-o", default="./output")
    args = ap.parse_args()

    from tools.cuad_loader import load_cuad

    print("=" * 60)
    print("  Contract Review Agents — Evaluation")
    print("=" * 60)

    contracts = load_cuad(limit=args.n, categories=TARGET_CATEGORIES, local_path=args.local_path)
    print(f"Contracts : {len(contracts)}")
    print(f"Started   : {datetime.now().strftime('%H:%M:%S')}")
    print("=" * 60)

    ingestion = evaluate_ingestion(contracts)
    extraction = None
    risk = None

    if not args.ingestion_only:
        runs = run_extraction(contracts)
        extraction = evaluate_extraction(contracts, runs)
        risk = evaluate_risk(contracts, runs)

    report = build_markdown_report(ingestion, extraction, risk, len(contracts))

    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "eval_report.md").write_text(report, encoding="utf-8")
    (output_dir / "eval_metrics.json").write_text(
        json.dumps({"ingestion": ingestion, "extraction": extraction, "risk": risk}, indent=2),
        encoding="utf-8",
    )

    print()
    print(report)
    print(f"Saved : {output_dir / 'eval_report.md'}")


if __name__ == "__main__":
    main()
