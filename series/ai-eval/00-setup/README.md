# Lab 00: Setup and Reference Agent

**Series:** AI Eval Labs · **Phase:** Setup · **Depends on:** None · **Status:** In progress

## Goal

Build the system under test for the whole series: a small research assistant agent that searches a public-domain corpus, reads specific sections, and answers with citations. Every action is recorded as a trace that later labs grade, replay, and compare.

Lab 00 builds the subject, not the evaluation. Keep it simple, deterministic where possible, and easy to break on purpose later.

## Core scope

- [x] Repo, issues, labs.markrox.ai, and #dsi-ai-labs
- [ ] Model registry with `mock`, local, and hosted entries behind one client
- [x] Corpus of ~40 public-domain documents, chunked by section and indexed
- [ ] Research assistant agent with 4 tools
- [x] Task suite of ~30 tasks with expected tool DAG, answer, and citations
- [ ] Trace recorder (JSONL) and `harness run` CLI
- [x] `pytest` passes offline with the `mock` backend

## Stretch

- [ ] Embedding retrieval alongside BM25
- [ ] Run a second model end to end for a first comparison

## Components

All code lives in `series/ai-eval/harness/` as an installable package (`harness`).

### 1. Model registry (`models.yaml`, `harness/models.py`)

In progress. One function, `complete(model_name, messages, tools) -> Response`, backed by LiteLLM. Real-model runs have not been verified.
- `mock` backend: replays recorded fixtures keyed by task ID and step; it never touches the network. It produces both correct runs and specific failure runs (wrong tool, hallucinated argument, missing citation), so later labs have known-bad traces to grade.
- Missing key: raises an error naming the env var. Missing Ollama: an error suggesting `ollama pull <model>`.

### 2. Corpus (`corpus/`)

✓ **Done.** 41 U.S. federal AI publications (NIST, OMB, executive orders, FDA, DHS, NTIA, Treasury, Copyright Office, USPTO, NASA, OSTP/NSTC), split into 1,172 sections.
- `corpus/manifest.yaml` records, for every document: `doc_id`, title, publisher, year, source URL, license note, and SHA-256.
- `scripts/build_corpus.py` downloads raw files, extracts text, splits by heading into sections, and writes `corpus/sections.jsonl`.
- BM25 index built at load time, so there's no index file to manage.

### 3. Tools (`harness/tools.py`)

✓ **Done.** Strict pydantic schemas. Unknown IDs return structured errors rather than raising.

| Tool | Args | Returns |
|---|---|---|
| `search_corpus` | `query: str`, `k: int = 5` (1-10) | `[{doc_id, title, section_id, snippet, score}]` |
| `list_sections` | `doc_id: str` | `[{section_id, heading}]` |
| `read_document` | `doc_id: str`, `section_id: str` | `{doc_id, section_id, heading, text}` |
| `submit_answer` | `answer: str`, `citations: [{doc_id, section_id}]`, `abstain: bool = False` | ends the run |

### 4. Task suite (`tasks/*.yaml`)

✓ **Done.** 30 tasks across four types:

| Type | Count |
|---|---|
| `lookup` | 10 |
| `multi_hop` | 8 |
| `compare` | 6 |
| `unanswerable` | 6 |

5 tasks tagged `smoke` for quick validation.

### 5. Traces (`harness/trace.py`)

In progress. The CLI writes one JSONL file per task in `traces/<run_id>_<task_id>.jsonl`, one line per event.

Schema version 1:
- `llm_call`: Model turn with content and tool calls
- `tool_call`: Tool execution with args and output/error
- `final`: Final answer submission
- `run_summary`: Aggregate stats (steps, tokens, cost, latency, outcome)

All timestamps in ISO 8601 format (UTC, millisecond precision).

### 6. Agent (`harness/agent.py`)

In progress. `AgentRun` implements the mock agent loop; real-model conversation handling needs correction:

```python
agent = AgentRun(
    run_id="run-1",
    task_id="lookup-001",
    question="What are the four core functions of the NIST AI RMF?",
    corpus=load_corpus(),
    model_name="mock",
)
result = agent.run(trace_writer=writer)
```

- Maintains conversation history and tool results.
- Records every LLM call and tool call to the trace.
- Stops at `submit_answer` or after `max_steps` (default 12).
- Records model-call tokens, cost, and latency; tool latency and unknown-cost totals need work.

### 7. CLI (`harness/cli.py`)

In progress. Three Typer commands:

```bash
harness run --model mock --tasks smoke
harness show traces/<run_id>.jsonl
harness check
```

- `run`: Execute tasks with a model, record traces to JSONL, show progress and summary.
- `show`: Pretty-print a trace file with colored tables and formatted JSON.
- `check`: Validate corpus and task references offline.

## Tests

The existing 82 tests passed offline with the `mock` backend:

- Tool schemas: reject bad args, return structured errors for unknown IDs
- Mock model: correct runs and scripted failure scenarios
- Corpus & tasks: all tasks validate, all cited sections exist
- Traces: round-trip through pydantic, record correctly with writer
- Agent: initializes, runs end-to-end, records traces, counts bookkeeping
- CLI: basic commands were exercised manually; automated CLI coverage is still needed

Run tests with:
```bash
cd series/ai-eval/harness
uv sync
uv run pytest tests/
uv run harness check
```

## Quick start

```bash
cd series/ai-eval/harness
uv sync

# Run the smoke tests (5 tasks, ~2 seconds)
uv run harness run --model mock --tasks smoke

# List traces, then replace <filename> with a trace file
ls traces/
uv run harness show traces/<filename>.jsonl

# Validate corpus and tasks
uv run harness check
```

## Deliverables

- [ ] Code + tests in `series/ai-eval/harness/` (real-model support still needs validation)
- [ ] Model registry with mock, local, and hosted backends validated end to end
- [x] Corpus of 41 documents with 1,172 sections
- [x] Task suite of 30 tasks with required steps and citations
- [ ] Trace schema (v1) and JSONL recording validated for downstream labs
- [ ] Agent implementation with full conversational loop
- [ ] CLI with run, show, and check commands and automated CLI tests
- [ ] Demo recording in `demo/`
- [ ] Write-up: "Building the subject: a research agent worth evaluating"
- [ ] Update posted in #dsi-ai-labs

---

Lab 00 is **in progress**. Mock fixtures cover only the five smoke tasks; real-model runs and downstream trace requirements still need validation. A submitted answer is not a graded result.
