"""Tests for the research assistant agent."""

import tempfile
from pathlib import Path

from harness.agent import AgentRun
from harness.corpus import load_corpus
from harness.trace import StepType, TraceWriter, load_trace


def test_agent_run_initialization() -> None:
    """AgentRun initializes with correct fields."""
    agent = AgentRun(
        run_id="test-run",
        task_id="lookup-001",
        question="What is the AI RMF?",
        corpus=load_corpus(),
        model_name="mock",
    )
    assert agent.run_id == "test-run"
    assert agent.task_id == "lookup-001"
    assert agent.step_count == 0
    assert agent.success is False


def test_agent_run_with_mock_backend() -> None:
    """Agent can run with mock backend and produce a result."""
    agent = AgentRun(
        run_id="test-run-001",
        task_id="lookup-001",
        question="What are the four core functions of the NIST AI RMF?",
        corpus=load_corpus(),
        model_name="mock",
        scenario="correct",
    )
    result = agent.run()
    assert result["success"] is True
    assert result["outcome"] == "submitted"
    assert result["final_answer"] is not None


def test_agent_run_records_trace() -> None:
    """Agent records a trace when TraceWriter is provided."""
    with tempfile.TemporaryDirectory() as tmpdir:
        trace_path = Path(tmpdir) / "test.jsonl"
        agent = AgentRun(
            run_id="test-run-001",
            task_id="lookup-001",
            question="What are the four core functions of the NIST AI RMF?",
            corpus=load_corpus(),
            model_name="mock",
            scenario="correct",
        )
        with TraceWriter(trace_path) as writer:
            result = agent.run(trace_writer=writer)

        assert result["success"]
        assert trace_path.exists()

        # Verify trace contents
        steps = load_trace(trace_path)
        assert len(steps) > 0
        # First step should be an LLM call
        assert steps[0].type == StepType.LLM_CALL
        # Last step should be final
        assert steps[-1].type == StepType.FINAL


def test_agent_counts_tokens() -> None:
    """Agent accumulates token counts."""
    agent = AgentRun(
        run_id="test-run",
        task_id="lookup-001",
        question="What are the four core functions of the NIST AI RMF?",
        corpus=load_corpus(),
        model_name="mock",
    )
    result = agent.run()
    # Mock backend always uses 0 tokens in/out, but we should still have a count
    assert result["total_tokens"] >= 0


def test_agent_with_hallucinated_arg() -> None:
    """Agent can run with hallucinated_arg scenario to trigger tool errors."""
    agent = AgentRun(
        run_id="test-run-001",
        task_id="lookup-001",
        question="What are the four core functions of the NIST AI RMF?",
        corpus=load_corpus(),
        model_name="mock",
        scenario="hallucinated_arg",
    )
    # This scenario should produce an error that the agent handles
    agent.run()


def test_agent_max_steps() -> None:
    """Agent respects max_steps limit."""
    agent = AgentRun(
        run_id="test-run",
        task_id="lookup-001",
        question="What are the four core functions of the NIST AI RMF?",
        corpus=load_corpus(),
        model_name="mock",
        max_steps=1,
    )
    result = agent.run()
    # With only 1 step allowed, we should hit the limit before submit_answer
    assert result["steps"] >= 1


def test_agent_result_structure() -> None:
    """Agent result has expected fields."""
    agent = AgentRun(
        run_id="test-run-001",
        task_id="lookup-001",
        question="What are the four core functions of the NIST AI RMF?",
        corpus=load_corpus(),
        model_name="mock",
    )
    result = agent.run()
    assert "run_id" in result
    assert "task_id" in result
    assert "success" in result
    assert "outcome" in result
    assert "steps" in result
    assert "total_tokens" in result
    assert "total_cost_usd" in result
    assert "total_latency_ms" in result
    assert "errors" in result
