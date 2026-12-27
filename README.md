# contract-review-agents

Multi-agent contract review with LangGraph, evaluated **per stage** on the public
[CUAD](https://www.atticusprojectai.org/cuad) dataset (510 contracts annotated by lawyers).

Most multi-agent demos split work by step: one agent reads, one summarises, one writes.
This project splits it by **failure mode**. Each stage fails in a different way, so each
stage is built and measured differently:

| Stage | Fails on | Built as | Measured by |
|---|---|---|---|
| Ingestion | parsing | plain code, structure-aware splitting | gold clause spans kept intact |
| Extraction | reading | LLM agent, verbatim quotes, schema validation | per-category P / R / F1, span token-F1 |
| Risk | logic | deterministic rules | flag agreement vs rules applied to gold clauses |

The model interprets. The code decides.

## Architecture

```mermaid
flowchart LR
    A[Contract text] --> B[ingest<br/>structure-aware sections]
    B --> C[extract<br/>LLM agent per section]
    C --> D[assess_risk<br/>deterministic rules]
    D -- HIGH --> E[human_review<br/>interrupt + checkpoint]
    D -- otherwise --> F[report]
    E --> F
```

- **Ingestion** splits on contract structure (`ARTICLE IV`, `Section 7.2`, `12.3`, all-caps headings),
  merges fragments and caps section size on paragraph breaks. A clause cut in half is a clause the
  model never sees whole.
- **Extraction** runs one section at a time with short category definitions. Every quote is checked
  against the source section; a quote that is not in the text is rejected, not trusted. Malformed
  JSON is sent back to the model with the parse error, up to a retry limit, and failures are recorded.
- **Risk** is ordinary Python: uncapped liability is HIGH, a missing liability cap or governing law is
  MEDIUM, auto-renewal without a notice window is MEDIUM, and so on. Every flag carries a reason a
  lawyer can read and disagree with.
- **Human in the loop**: HIGH-risk contracts pause before `human_review`. State is checkpointed, so
  the run resumes exactly where it stopped once a reviewer decides.

## Quickstart

Any OpenAI-compatible endpoint works. Contracts are sensitive, so the default is a local server.

```bash
pip install -r requirements.txt

# serve an open model locally (vLLM shown; Ollama works too)
vllm serve Qwen/Qwen2.5-7B-Instruct --port 8000

export LLM_BASE_URL=http://localhost:8000/v1
export LLM_MODEL=Qwen/Qwen2.5-7B-Instruct

# review one contract
python -m src.run review examples/sample_contract.txt

# per-stage evaluation on CUAD
python -m src.run evaluate --n 20
python -m src.run evaluate --n 100 --ingestion-only   # no model needed
```

For Ollama: `LLM_BASE_URL=http://localhost:11434/v1 LLM_MODEL=qwen2.5:7b`.

Results are written to `results/report.md` and `results/metrics.json`.

## Results

> Run `python -m src.run evaluate` and paste `results/report.md` here.
> Numbers below are intentionally left empty until measured.

| Stage | Metric | Value |
|---|---|---|
| Ingestion | gold spans intact, structure-aware | – |
| Ingestion | gold spans intact, fixed 2,000 chars | – |
| Extraction | micro F1 | – |
| Extraction | quoted-span token F1 | – |
| Risk | flag F1 vs gold-clause flags | – |
| Risk | overall level agreement | – |

## Why evaluate per stage

An end-to-end score says how often the pipeline is right. It does not say what to fix.
Here, if risk agreement is low, you can check whether extraction missed the clause
(extraction recall) or whether the clause was never intact in one section (ingestion).
The risk rules themselves are unit-tested, so a risk error on CUAD is always an upstream error.

## Project layout

```
src/
  config.py       endpoint settings, target categories and definitions
  data.py         CUAD loading (Hugging Face or local SQuAD JSON)
  ingestion.py    structure-aware and fixed-size splitting
  llm.py          OpenAI-compatible client, JSON parsing, validated retries
  extraction.py   extraction agent with quote verification
  risk.py         deterministic risk rules
  graph.py        LangGraph state machine with human-in-the-loop
  evaluate.py     per-stage metrics and report
  run.py          CLI
tests/            offline tests, no model or network needed
examples/         a fictional sample contract
```

## Tests

```bash
pytest -q
```

The tests run without a model: a scripted chat function stands in for the LLM to check JSON
retries, quote verification, risk rules, routing and metrics.

## Limitations

- Ten of CUAD's 41 categories are reviewed; adding one means a definition in `config.py` and,
  if it carries risk, a rule in `risk.py`.
- Extraction scores clause presence per contract, not every span.
- Not legal advice. The rules are examples of business policy, not a legal standard.

## License

MIT. CUAD is released by The Atticus Project under CC BY 4.0.
