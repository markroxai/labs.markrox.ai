"""Trace recording: schema, serialization, and I/O.

Each run produces one JSONL file: one line per agent step (llm_call or tool_call), plus a final
run_summary line. Traces use ISO 8601 timestamps and record tokens, latency, and cost for every
model call. Schema version 1 is defined here; any change bumps the version number. Labs 01, 09,
10, 11, and 12 depend on the schema defined here.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = 1


class StepType(StrEnum):
    """Type of step in the trace."""

    LLM_CALL = "llm_call"
    TOOL_CALL = "tool_call"
    FINAL = "final"
    RUN_SUMMARY = "run_summary"


class TraceStep(BaseModel):
    """One step in a run: an LLM call, a tool call, or the final answer."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(default=SCHEMA_VERSION, description="Schema version for this row")
    run_id: str = Field(description="Unique run identifier")
    task_id: str = Field(description="Task being executed")
    step: int = Field(ge=0, description="0-based step index (llm_call or tool_call only)")
    type: StepType = Field(description="Step type: llm_call, tool_call, final, or run_summary")
    ts: str = Field(description="ISO 8601 timestamp in UTC")

    # LLM call fields
    model: str | None = None
    provider: str | None = None
    content: str | None = None
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)

    # Tool call fields
    tool: str | None = None
    args: dict[str, Any] | None = None
    output: Any = None
    error: dict[str, Any] | None = None

    # Bookkeeping: present in llm_call and tool_call
    latency_ms: int | None = None
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float | None = None

    # Run summary fields
    total_steps: int | None = None
    total_tokens: int | None = None
    total_cost_usd: float | None = None
    total_latency_ms: int | None = None
    success: bool | None = None
    outcome: str | None = None


class RunSummary(BaseModel):
    """Summary statistics for a complete run."""

    model_config = ConfigDict(extra="forbid")

    run_id: str
    task_id: str
    success: bool
    outcome: str
    total_steps: int
    total_tokens: int
    total_cost_usd: float
    total_latency_ms: int
    ts: str


def now_iso() -> str:
    """Current UTC time in ISO 8601 format."""
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class TraceWriter:
    """Write trace steps to a JSONL file, one line per step."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.file = self.path.open("w")

    def write_step(self, step: TraceStep) -> None:
        """Write one trace step as JSON."""
        self.file.write(json.dumps(step.model_dump(exclude_none=False)) + "\n")
        self.file.flush()

    def close(self) -> None:
        """Close the trace file."""
        self.file.close()

    def __enter__(self) -> TraceWriter:
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()


def load_trace(path: Path) -> list[TraceStep]:
    """Load all steps from a trace file."""
    steps = []
    with path.open() as f:
        for line in f:
            if line.strip():
                steps.append(TraceStep.model_validate(json.loads(line)))
    return steps
