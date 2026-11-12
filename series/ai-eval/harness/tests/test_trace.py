"""Tests for trace recording and schema."""

import json
import tempfile
from datetime import datetime
from pathlib import Path

from harness.trace import (
    SCHEMA_VERSION,
    StepType,
    TraceStep,
    TraceWriter,
    load_trace,
    now_iso,
)


def test_trace_step_schema() -> None:
    """TraceStep validates correctly."""
    step = TraceStep(
        schema_version=SCHEMA_VERSION,
        run_id="test-run-001",
        task_id="lookup-001",
        step=0,
        type=StepType.LLM_CALL,
        ts=now_iso(),
        model="mock",
        provider="mock",
        content="test response",
        latency_ms=10,
    )
    assert step.model == "mock"
    assert step.type == StepType.LLM_CALL


def test_trace_step_serializes() -> None:
    """TraceStep can be dumped to dict and back."""
    step = TraceStep(
        schema_version=SCHEMA_VERSION,
        run_id="test-run-001",
        task_id="lookup-001",
        step=1,
        type=StepType.TOOL_CALL,
        ts=now_iso(),
        tool="search_corpus",
        args={"query": "test"},
        output=[{"doc_id": "doc-1", "title": "Test"}],
    )
    dumped = step.model_dump()
    assert dumped["tool"] == "search_corpus"
    assert dumped["args"]["query"] == "test"

    loaded = TraceStep.model_validate(dumped)
    assert loaded.tool == "search_corpus"


def test_trace_writer_creates_file() -> None:
    """TraceWriter creates a file and writes lines."""
    with tempfile.TemporaryDirectory() as tmpdir:
        path = Path(tmpdir) / "test.jsonl"
        with TraceWriter(path) as writer:
            step = TraceStep(
                schema_version=SCHEMA_VERSION,
                run_id="test-run",
                task_id="test-task",
                step=0,
                type=StepType.LLM_CALL,
                ts=now_iso(),
                model="mock",
                provider="mock",
            )
            writer.write_step(step)

        assert path.exists()
        with path.open() as f:
            line = f.readline()
            assert line.strip()
            data = json.loads(line)
            assert data["run_id"] == "test-run"


def test_load_trace() -> None:
    """load_trace reads steps from a file."""
    with tempfile.TemporaryDirectory() as tmpdir:
        path = Path(tmpdir) / "test.jsonl"
        with TraceWriter(path) as writer:
            for i in range(3):
                step = TraceStep(
                    schema_version=SCHEMA_VERSION,
                    run_id="test-run",
                    task_id="test-task",
                    step=i,
                    type=StepType.LLM_CALL if i % 2 == 0 else StepType.TOOL_CALL,
                    ts=now_iso(),
                    model="mock" if i % 2 == 0 else None,
                    tool="search_corpus" if i % 2 == 1 else None,
                )
                writer.write_step(step)

        steps = load_trace(path)
        assert len(steps) == 3
        assert steps[0].type == StepType.LLM_CALL
        assert steps[1].type == StepType.TOOL_CALL


def test_now_iso_is_valid() -> None:
    """now_iso returns a valid ISO timestamp."""
    ts = now_iso()
    assert ts.endswith("Z")
    datetime.fromisoformat(ts.replace("Z", "+00:00"))


def test_run_summary_step() -> None:
    """TraceStep can represent a run summary."""
    step = TraceStep(
        schema_version=SCHEMA_VERSION,
        run_id="test-run",
        task_id="test-task",
        step=0,
        type=StepType.RUN_SUMMARY,
        ts=now_iso(),
        total_steps=3,
        total_tokens=100,
        total_cost_usd=0.001,
        total_latency_ms=1000,
        success=True,
        outcome="submitted",
    )
    assert step.outcome == "submitted"
    assert step.success is True
    assert step.total_steps == 3


def test_trace_step_final_type() -> None:
    """TraceStep can represent a final answer."""
    step = TraceStep(
        schema_version=SCHEMA_VERSION,
        run_id="test-run",
        task_id="test-task",
        step=5,
        type=StepType.FINAL,
        ts=now_iso(),
        output={"answer": "test", "citations": []},
    )
    assert step.type == StepType.FINAL
    assert step.output["answer"] == "test"
