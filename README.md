<p align="center"><img src="assets/banner.png" width="100%"></p>

# Contract Review Agents

A multi-agent contract review pipeline built on LangGraph, evaluated stage by stage on the public CUAD dataset (510 commercial contracts annotated by lawyers across 41 clause categories).

> **Disclaimer:** This project supports a lawyer's review. It does not provide legal advice.

---

## Overview

Most multi-agent demos split the work by step. This pipeline splits it by **failure mode**: each stage fails in a different way, so each stage is built and measured differently.

| Stage | Fails On | Built As | Measured By |
|-------|----------|----------|-------------|
| Section Splitting | Parsing | Plain code, structure-aware | Gold clause spans kept intact |
| Clause Extraction | Reading | LLM agent with quote verification | Per-category Precision / Recall / F1 |
| Risk Assessment | Logic | Deterministic rules | Flag agreement with rules applied to gold clauses |

The model interprets. The code decides.

---

## Project Structure

```
contract-review-agents/
│
├── app.py
├── evaluate.py
├── graph.py
├── agents.py
├── prompts.py
├── state.py
├── constants.py
├── config.py
├── llm.py
├── requirements.txt
├── .env.example
├── README.md
│
├── tools/
│   └── cuad_loader.py
│
├── utils/
│   ├── __init__.py
│   ├── sections.py
│   ├── risk_rules.py
│   └── metrics.py
│
├── examples/
│   └── sample_contract.txt
│
└── tests/
```

---

## The Agents

### Pipeline Sequence

```mermaid
flowchart TB
    I[intake_agent] --> S[section_split_agent<br/>structure-aware sections]
    S --> X[clause_extraction_agent<br/>LLM · verbatim quotes · retry on bad JSON]
    X --> R{risk_assessment_agent<br/>deterministic rules}
    R -->|high risk| H[human_review_agent<br/>interrupt + checkpoint]
    R -->|otherwise| F[final_report_agent]
    H --> F
    F --> E([END])

    style R fill:#6a3fb5,color:#fff
    style H fill:#cdbfee
```

### Agent Outputs

| # | Agent | State Key | Main Output |
|---|-------|-----------|-------------|
| 01 | Intake | `clean_text` | Normalized contract text |
| 02 | Section Split | `sections` | Sections split on headings (`ARTICLE IV`, `Section 7.2`, `12.3`) |
| 03 | Clause Extraction | `clauses` · `rejected_clauses` | Verbatim clauses per category + rejected quotes with reason |
| 04 | Risk Assessment | `risk_assessment` | risk_level · risk_flags[{rule, level, reason}] |
| 05 | Human Review | `reviewer_decision` | approve / reject (high risk only) |
| 06 | Final Report | `final_report` | clauses_by_category · missing_categories · risk_flags |

---

## Design Decisions

| Decision | Why |
|----------|-----|
| Split on contract structure, not character count | A clause cut in half is a clause the model never sees whole |
| One section per LLM call | Short context keeps open models accurate |
| Verbatim quotes only | Every quote is checked against the section; a quote not found in the text is rejected |
| Retry on invalid JSON | The parse error is sent back to the model, up to `MAX_LLM_RETRIES` |
| Risk rules in code | Same input, same flag, every time; each flag carries a reason a lawyer can review |
| Human-in-the-loop on high risk | The graph pauses before `human_review_agent`; state is checkpointed and resumes after the decision |

---

## Risk Rules

| Rule | Level | Condition |
|------|-------|-----------|
| `uncapped_liability` | High | Uncapped Liability found |
| `no_liability_cap` | Medium | No Cap On Liability and no Uncapped Liability |
| `auto_renewal_no_exit` | Medium | Renewal Term without Notice Period To Terminate Renewal |
| `non_compete` | Medium | Non-Compete found |
| `exclusivity` | Medium | Exclusivity found |
| `no_governing_law` | Medium | Governing Law missing |
| `change_of_control` | Low | Change Of Control found |

---

## Environment Variables

Create a `.env` file (see `.env.example`):

```env
OPENAI_API_KEY=EMPTY
OPENAI_BASE_URL=http://localhost:8000/v1
OPENAI_MODEL=Qwen/Qwen2.5-7B-Instruct

MOCK_MODE=false
```

Any OpenAI-compatible endpoint works: vLLM, Ollama, or a hosted API. Contracts are sensitive, so the default points to a local server.

---

## Installation & Running

```bash
conda create -n contract-review python=3.11 -y
conda activate contract-review

pip install -r requirements.txt

vllm serve Qwen/Qwen2.5-7B-Instruct --port 8000

python app.py
```

For Ollama: `OPENAI_BASE_URL=http://localhost:11434/v1` and `OPENAI_MODEL=qwen2.5:7b`.

To try the pipeline without a model, set `MOCK_MODE=true`.

---

## CLI Runner

```bash
python app.py

python app.py path/to/contract.txt

python app.py path/to/contract.txt --decision approve --output ./results
```

---

## Evaluation

```bash
python evaluate.py --n 20

python evaluate.py --n 100 --ingestion-only

python evaluate.py --n 20 --local-path CUAD_v1.json
```

The report is saved to `output/eval_report.md` and `output/eval_metrics.json`.

| Stage | Metric | Value |
|-------|--------|-------|
| Section Split | Gold spans intact — structure-aware | – |
| Section Split | Gold spans intact — fixed 2,000 chars | – |
| Clause Extraction | Micro F1 | – |
| Clause Extraction | Quoted span token F1 | – |
| Risk Assessment | Flag F1 vs gold clauses | – |
| Risk Assessment | Overall risk level agreement | – |

The risk rules are unit-tested, so any risk error on CUAD traces back to an upstream stage: either the clause was missed by extraction, or it was never intact in one section.

---

## Tests

```bash
pytest
```

Tests run in `MOCK_MODE` with no model or network: section splitting, risk rules, metrics, quote verification, JSON retry, and the human-review interrupt.

---

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Pipeline | LangGraph StateGraph |
| Checkpointing | LangGraph MemorySaver |
| LLM Serving | vLLM / Ollama (OpenAI-compatible) |
| Default Model | Qwen2.5-7B-Instruct |
| Dataset | CUAD (Hugging Face `theatticusproject/cuad-qa`) |
| CI | GitHub Actions (flake8 + pytest) |

---

## Disclaimer

The risk rules are examples of business policy, not a legal standard. CUAD is released by The Atticus Project under CC BY 4.0.
