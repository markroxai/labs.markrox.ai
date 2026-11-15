# Lab 01: Trajectory Grading Engine

**Series:** [AI Eval Labs](index.md) · **Phase:** Foundations · **Depends on:** Lab 00 · **Status:** Not started

## Goal

Compare an agent's recorded tool calls with the expected task steps and
report where its trajectory diverges. Lab 00 provides task expectations,
traces and scripted failure scenarios as starting points.

## Current progress

The grader has not been implemented. Lab 00 records submissions but does
not grade their correctness; its expected steps are a starting point, not
a finished DAG grader. There are no Lab 01 results or runnable commands yet.

## Core scope

- [ ] Define a deterministic DAG of expected tool calls for the task suite
- [ ] Score each step; fail on hallucinated API params or skipped checks
- [ ] Report the exact step where the run broke

## Stretch

- [ ] Partial credit for valid alternative orderings

## Links

- Code: [`series/ai-eval/01-trajectory-grader`](https://github.com/markroxai/labs.markrox.ai/tree/main/series/ai-eval/01-trajectory-grader)
- Demo: _coming soon_
- Write-up: _coming soon on [markrox.ai](https://markrox.ai)_
