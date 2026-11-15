# Lab 00: Setup and Reference Agent

**Series:** [AI Eval Labs](index.md) · **Phase:** Setup · **Depends on:** None · **Status:** In progress

## Current progress

The shared harness includes 41 documents, 30 tasks and an offline mock
agent that records JSONL traces. The five smoke tasks have mock fixtures.
A submitted answer is not a graded result.

## Try it

From the repository root, with [uv](https://docs.astral.sh/uv/) installed:

```bash
cd series/ai-eval/harness
uv sync
uv run pytest
uv run harness check
uv run harness run --model mock --tasks smoke
ls traces/
uv run harness show traces/<filename>.jsonl
```

Replace `<filename>` with a trace listed by `ls`. Mock fixtures currently
cover only the five smoke tasks, not the entire suite. The CLI runs
predefined tasks; it is not an interactive chat interface. Real-model
runs have not been verified and conversation handling needs correction.
Demo and write-up are still pending.

## Core scope

- [ ] Repo, issues, labs.markrox.ai, and #dsi-ai-labs (done)
- [ ] Model registry (models.yaml) with mock, local, and hosted entries behind one client
- [ ] Research corpus of ~40 public-domain US federal AI documents, chunked and indexed
- [ ] Research assistant agent with 4 tools: search_corpus, read_document, list_sections, submit_answer
- [ ] Task suite of ~30 tasks with expected tool DAG, answer, and citations
- [ ] Trace recorder (JSONL) and a run CLI; tests pass offline with the mock backend

## Stretch

- [ ] Embedding retrieval alongside BM25
- [ ] Second model run end to end for a first comparison

## Links

- Code: [`series/ai-eval/harness`](https://github.com/markroxai/labs.markrox.ai/tree/main/series/ai-eval/harness)
- Demo: _coming soon_
- Write-up: _coming soon on [markrox.ai](https://markrox.ai)_
