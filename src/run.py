"""
Command line entry point.

    python -m src.run review examples/sample_contract.txt
    python -m src.run evaluate --n 20
    python -m src.run evaluate --n 50 --ingestion-only
"""

import argparse
import json
import uuid
from pathlib import Path

from .config import TARGET_CATEGORIES


def cmd_review(args) -> None:
    from .data import load_text_contract
    from .graph import build_graph
    from .llm import openai_chat

    contract = load_text_contract(args.path)
    app = build_graph(openai_chat())
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}}

    state = app.invoke({"contract_id": contract.contract_id, "text": contract.text,
                        "errors": [], "trace": []}, cfg)

    # Paused before human review: the run is checkpointed, waiting for a decision.
    if app.get_state(cfg).next == ("human_review",):
        print(f"\nHIGH risk. Paused for human review.")
        for f in state.get("flags", []):
            print(f"  [{f['level']}] {f['reason']}")
        decision = args.decision or input("Approve or reject? ").strip().lower() or "pending"
        app.update_state(cfg, {"reviewer_decision": decision})
        state = app.invoke(None, cfg)

    print("\nTrace:")
    for line in state["trace"]:
        print(f"  {line}")
    print(f"\nRisk level: {state['risk_level']}")
    for f in state.get("flags", []):
        print(f"  [{f['level']}] {f['rule']}: {f['reason']}")
    print("\nClauses found:")
    for c in state.get("findings", []):
        print(f"  {c['category']}: {c['text'][:110]}{'...' if len(c['text']) > 110 else ''}")
    if state.get("errors"):
        print(f"\n{len(state['errors'])} findings rejected (see errors in state).")


def cmd_evaluate(args) -> None:
    from .data import load_cuad
    from .evaluate import eval_extraction, eval_ingestion, eval_risk, run_extraction, to_markdown

    contracts = load_cuad(limit=args.n, categories=TARGET_CATEGORIES, local_path=args.local_path)
    print(f"Loaded {len(contracts)} contracts.")

    ingestion = eval_ingestion(contracts)
    extraction = risk = None
    if not args.ingestion_only:
        from .llm import openai_chat
        runs = run_extraction(openai_chat(), contracts)
        extraction = eval_extraction(contracts, runs)
        risk = eval_risk(contracts, runs)

    report = to_markdown(ingestion, extraction, risk, len(contracts))
    out = Path("results")
    out.mkdir(exist_ok=True)
    (out / "report.md").write_text(report, encoding="utf-8")
    (out / "metrics.json").write_text(json.dumps(
        {"ingestion": ingestion, "extraction": extraction, "risk": risk}, indent=2), encoding="utf-8")
    print("\n" + report)
    print("Saved to results/report.md and results/metrics.json")


def main() -> None:
    parser = argparse.ArgumentParser(prog="contract-review-agents")
    sub = parser.add_subparsers(dest="command", required=True)

    r = sub.add_parser("review", help="Review one plain-text contract")
    r.add_argument("path")
    r.add_argument("--decision", choices=["approve", "reject"], help="Skip the reviewer prompt")
    r.set_defaults(func=cmd_review)

    e = sub.add_parser("evaluate", help="Per-stage evaluation on CUAD")
    e.add_argument("--n", type=int, default=20, help="Number of contracts")
    e.add_argument("--local-path", help="Path to CUAD_v1.json instead of Hugging Face")
    e.add_argument("--ingestion-only", action="store_true", help="No model needed")
    e.set_defaults(func=cmd_evaluate)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
