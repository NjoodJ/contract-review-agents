"""
Per-stage evaluation on CUAD.

One end-to-end score would say how often the pipeline is right. It would
not say which stage to fix. Each stage is measured on its own failure mode:

  ingestion   gold clause spans kept intact inside one section
              (structure-aware vs fixed-size baseline)
  extraction  clause detection precision / recall / F1 per category,
              plus token-F1 of the quoted text against the gold span
  risk        agreement between flags from predicted clauses and flags
              from gold clauses: how extraction errors become risk errors

The risk rules themselves are unit-tested; here we measure what reaches them.
"""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from .config import TARGET_CATEGORIES
from .data import Contract
from .extraction import extract_section
from .ingestion import span_intact, split_fixed, split_sections
from .llm import ChatFn
from .risk import assess, overall_level


# ---------- text metrics ----------

def _tokens(s: str) -> list[str]:
    return re.findall(r"\w+", s.lower())


def token_f1(pred: str, gold: str) -> float:
    p, g = _tokens(pred), _tokens(gold)
    if not p or not g:
        return float(p == g)
    common = sum((Counter(p) & Counter(g)).values())
    if common == 0:
        return 0.0
    precision, recall = common / len(p), common / len(g)
    return 2 * precision * recall / (precision + recall)


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": p, "recall": r, "f1": f, "support": tp + fn}


# ---------- stage 1: ingestion ----------

def eval_ingestion(contracts: list[Contract], fixed_size: int = 2000) -> dict:
    kept = {"structure_aware": 0, "fixed_size": 0}
    total = 0
    for c in contracts:
        structured, fixed = split_sections(c.text), split_fixed(c.text, fixed_size)
        for g in c.gold:
            total += 1
            kept["structure_aware"] += span_intact(structured, g.start, len(g.text))
            kept["fixed_size"] += span_intact(fixed, g.start, len(g.text))
    return {k: v / total if total else 0.0 for k, v in kept.items()} | {"gold_spans": total}


# ---------- stage 2 + 3: extraction and risk ----------

@dataclass
class RunResult:
    contract_id: str
    predicted: list[dict]
    errors: list[str] = field(default_factory=list)


def run_extraction(chat: ChatFn, contracts: list[Contract]) -> list[RunResult]:
    results = []
    for i, c in enumerate(contracts, 1):
        predicted, errors = [], []
        for section in split_sections(c.text):
            found, errs = extract_section(chat, section)
            predicted += found
            errors += errs
        results.append(RunResult(c.contract_id, predicted, errors))
        print(f"  [{i}/{len(contracts)}] {c.contract_id[:60]}: "
              f"{len(predicted)} clauses, {len(errors)} rejected")
    return results


def eval_extraction(contracts: list[Contract], runs: list[RunResult]) -> dict:
    counts = defaultdict(lambda: Counter(tp=0, fp=0, fn=0))
    span_scores = []

    for c, run in zip(contracts, runs):
        gold_by_cat = defaultdict(list)
        for g in c.gold:
            gold_by_cat[g.category].append(g.text)
        pred_by_cat = defaultdict(list)
        for p in run.predicted:
            pred_by_cat[p["category"]].append(p["text"])

        for cat in TARGET_CATEGORIES:
            in_gold, in_pred = bool(gold_by_cat[cat]), bool(pred_by_cat[cat])
            counts[cat]["tp"] += in_gold and in_pred
            counts[cat]["fp"] += in_pred and not in_gold
            counts[cat]["fn"] += in_gold and not in_pred
            if in_gold and in_pred:
                for pt in pred_by_cat[cat]:
                    span_scores.append(max(token_f1(pt, gt) for gt in gold_by_cat[cat]))

    per_cat = {cat: prf(**counts[cat]) for cat in TARGET_CATEGORIES}
    total = sum(counts.values(), Counter())
    return {
        "per_category": per_cat,
        "micro": prf(total["tp"], total["fp"], total["fn"]),
        "span_token_f1": sum(span_scores) / len(span_scores) if span_scores else 0.0,
        "rejected_findings": sum(len(r.errors) for r in runs),
    }


def eval_risk(contracts: list[Contract], runs: list[RunResult]) -> dict:
    tp = fp = fn = level_match = 0
    for c, run in zip(contracts, runs):
        gold_flags = assess(c.gold_categories())
        pred_flags = assess({p["category"] for p in run.predicted})
        g, p = {f.rule for f in gold_flags}, {f.rule for f in pred_flags}
        tp, fp, fn = tp + len(g & p), fp + len(p - g), fn + len(g - p)
        level_match += overall_level(gold_flags) == overall_level(pred_flags)
    return prf(tp, fp, fn) | {"overall_level_agreement": level_match / len(contracts) if contracts else 0.0}


# ---------- report ----------

def to_markdown(ingestion: dict, extraction: dict | None, risk: dict | None, n: int) -> str:
    lines = [f"# Evaluation report ({n} CUAD contracts)\n",
             "## Stage 1: ingestion\n",
             "| Splitter | Gold spans kept intact |", "|---|---|",
             f"| Structure-aware | {ingestion['structure_aware']:.1%} |",
             f"| Fixed-size (2,000 chars) | {ingestion['fixed_size']:.1%} |",
             f"\n{ingestion['gold_spans']} gold clause spans.\n"]
    if extraction:
        m = extraction["micro"]
        lines += ["## Stage 2: extraction\n",
                  f"Micro P / R / F1: **{m['precision']:.2f} / {m['recall']:.2f} / {m['f1']:.2f}**  ",
                  f"Quoted-span token F1: **{extraction['span_token_f1']:.2f}**  ",
                  f"Rejected findings (unverifiable quotes or bad JSON): {extraction['rejected_findings']}\n",
                  "| Category | Precision | Recall | F1 | Support |", "|---|---|---|---|---|"]
        for cat, s in extraction["per_category"].items():
            lines.append(f"| {cat} | {s['precision']:.2f} | {s['recall']:.2f} | {s['f1']:.2f} | {s['support']} |")
    if risk:
        lines += ["\n## Stage 3: risk\n",
                  f"Flag P / R / F1 vs flags from gold clauses: "
                  f"**{risk['precision']:.2f} / {risk['recall']:.2f} / {risk['f1']:.2f}**  ",
                  f"Overall risk level agreement: **{risk['overall_level_agreement']:.1%}**"]
    return "\n".join(lines) + "\n"
