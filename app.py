import argparse
import json
import uuid
from datetime import datetime
from pathlib import Path

from constants import AGENT_NAMES


DEFAULT_CONTRACT = "examples/sample_contract.txt"


def print_result(node_name, data):
    if not isinstance(data, dict):
        return

    print(f"[{AGENT_NAMES.get(node_name, node_name)}]")

    if node_name == "section_split_agent":
        print(f"  sections: {len(data.get('sections') or [])}")
    elif node_name == "clause_extraction_agent":
        print(f"  clauses found: {len(data.get('clauses') or [])}")
        print(f"  clauses rejected: {len(data.get('rejected_clauses') or [])}")
    elif node_name == "risk_assessment_agent":
        risk = data.get("risk_assessment") or {}
        print(f"  risk level: {risk.get('risk_level')}")
        for flag in risk.get("risk_flags") or []:
            print(f"  - [{flag['level']}] {flag['reason']}")
    elif node_name == "human_review_agent":
        print(f"  decision: {data.get('reviewer_decision')}")
    elif node_name == "final_report_agent":
        report = data.get("final_report") or {}
        for category, texts in (report.get("clauses_by_category") or {}).items():
            print(f"  {category}: {texts[0][:100]}{'...' if len(texts[0]) > 100 else ''}")

    print()


def run_stream(graph, payload, config):
    for event in graph.stream(payload, config):
        for node_name, data in event.items():
            print_result(node_name, data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("contract", nargs="?", default=DEFAULT_CONTRACT)
    ap.add_argument("--decision", "-d", choices=["approve", "reject"], default=None)
    ap.add_argument("--output", "-o", default="./output")
    args = ap.parse_args()

    from graph import build_graph

    print("=" * 60)
    print("  Contract Review Agents")
    print("=" * 60)
    print(f"Contract : {args.contract}")
    print(f"Started  : {datetime.now().strftime('%H:%M:%S')}")
    print("=" * 60)
    print()

    graph = build_graph()
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    initial = {
        "file_path": args.contract,
        "flags":     [],
        "errors":    [],
    }

    run_stream(graph, initial, config)

    if graph.get_state(config).next == ("human_review_agent",):
        print("=" * 60)
        print("  HIGH RISK — paused for human review")
        print("=" * 60)

        decision = args.decision
        if decision is None:
            decision = input("Approve or reject? ").strip().lower() or "pending"

        graph.update_state(config, {"reviewer_decision": decision})
        run_stream(graph, None, config)

    final_state = graph.get_state(config).values
    report = final_state.get("final_report") or {}

    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"contract_review_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    output_file.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    print("=" * 60)
    print(f"Risk level : {report.get('risk_level')}")
    print(f"Decision   : {report.get('reviewer_decision') or '-'}")
    print(f"Saved      : {output_file}")
    print("=" * 60)


if __name__ == "__main__":
    main()
