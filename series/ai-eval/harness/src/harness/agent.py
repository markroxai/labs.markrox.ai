"""Research assistant agent: the agentic loop and tool execution.

The agent receives a task question, searches the corpus, reads documents, and submits an answer
with citations. Every step is recorded in a trace. The loop stops at submit_answer or after
max_steps (default 12).
"""

from __future__ import annotations

from typing import Any

from harness.models import complete
from harness.tools import Corpus, execute_tool, tool_specs
from harness.trace import StepType, TraceStep, TraceWriter, now_iso

Message = dict[str, Any]


class AgentConfig:
    """Configuration for agent runs."""

    max_steps: int = 12
    """Maximum number of tool calls before aborting."""

    system_prompt: str = (
        "You are a research assistant. You have access to a corpus of U.S. federal AI policy and "
        "guidance documents. Use the tools provided to search the corpus, read sections, and "
        "answer questions with citations. When you have enough information to answer, call "
        "submit_answer. If the corpus does not contain information to answer the question, "
        "call submit_answer with abstain=true."
    )


class AgentRun:
    """One execution of the agent over a task."""

    def __init__(
        self,
        run_id: str,
        task_id: str,
        question: str,
        corpus: Corpus,
        model_name: str,
        scenario: str = "correct",
        max_steps: int = 12,
    ) -> None:
        self.run_id = run_id
        self.task_id = task_id
        self.question = question
        self.corpus = corpus
        self.model_name = model_name
        self.scenario = scenario
        self.max_steps = max_steps

        self.messages: list[Message] = [
            {
                "role": "user",
                "content": question,
            }
        ]
        self.step_count = 0
        self.total_tokens = 0
        self.total_cost = 0.0
        self.total_latency_ms = 0
        self.success = False
        self.outcome = ""
        self.final_answer: dict[str, Any] | None = None
        self.errors: list[str] = []

    def run(self, trace_writer: TraceWriter | None = None) -> dict[str, Any]:
        """Execute the agentic loop: LLM -> tool -> LLM -> ... -> submit_answer or max_steps."""
        while self.step_count < self.max_steps:
            # Call the model
            response = complete(
                self.model_name,
                self.messages,
                tools=tool_specs(),
                task_id=self.task_id,
                scenario=self.scenario,
            )

            # Record LLM call in trace
            if trace_writer:
                llm_step = TraceStep(
                    run_id=self.run_id,
                    task_id=self.task_id,
                    step=self.step_count,
                    type=StepType.LLM_CALL,
                    ts=now_iso(),
                    model=response.model,
                    provider=response.provider,
                    content=response.content,
                    tool_calls=[
                        {
                            "id": call.id,
                            "name": call.name,
                            "args": call.args,
                        }
                        for call in response.tool_calls
                    ],
                    latency_ms=response.latency_ms,
                    tokens_in=response.tokens_in,
                    tokens_out=response.tokens_out,
                    cost_usd=response.cost_usd,
                )
                trace_writer.write_step(llm_step)

            # Update bookkeeping
            self.total_tokens += response.tokens_in + response.tokens_out
            if response.cost_usd is not None:
                self.total_cost += response.cost_usd
            self.total_latency_ms += response.latency_ms

            # Append assistant message to conversation
            self.messages.append(response.to_message())

            # If no tool calls, something went wrong
            if not response.tool_calls:
                self.outcome = "no_tool_calls"
                self.errors.append("Model produced no tool calls")
                break

            # Execute tools
            for call in response.tool_calls:
                tool_result = execute_tool(self.corpus, call.name, call.args)

                # Record tool call in trace
                if trace_writer:
                    tool_step = TraceStep(
                        run_id=self.run_id,
                        task_id=self.task_id,
                        step=self.step_count,
                        type=StepType.TOOL_CALL,
                        ts=now_iso(),
                        tool=call.name,
                        args=call.args,
                        output=tool_result.output,
                        error=tool_result.error.model_dump() if tool_result.error else None,
                    )
                    trace_writer.write_step(tool_step)

                # If this is the final tool, record the answer and end
                if tool_result.ends_run:
                    self.final_answer = tool_result.output
                    self.success = True
                    self.outcome = "submitted"
                    if trace_writer:
                        final_step = TraceStep(
                            run_id=self.run_id,
                            task_id=self.task_id,
                            step=self.step_count,
                            type=StepType.FINAL,
                            ts=now_iso(),
                            output=tool_result.output,
                        )
                        trace_writer.write_step(final_step)
                    return self._result()

                # Append tool result to conversation
                self.messages.append(
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "tool_result",
                                "tool_use_id": call.id,
                                "content": (
                                    json.dumps(tool_result.output)
                                    if tool_result.output is not None
                                    else (
                                        json.dumps(tool_result.error.model_dump())
                                        if tool_result.error
                                        else ""
                                    )
                                ),
                            }
                        ],
                    }
                )

            self.step_count += 1

        # Max steps reached
        if self.outcome == "":
            self.outcome = "max_steps_exceeded"
            self.errors.append(f"Exceeded max_steps ({self.max_steps})")

        return self._result()

    def _result(self) -> dict[str, Any]:
        """Return run results as a dict."""
        return {
            "run_id": self.run_id,
            "task_id": self.task_id,
            "success": self.success,
            "outcome": self.outcome,
            "steps": self.step_count,
            "final_answer": self.final_answer,
            "total_tokens": self.total_tokens,
            "total_cost_usd": round(self.total_cost, 6),
            "total_latency_ms": self.total_latency_ms,
            "errors": self.errors,
        }


import json  # noqa: E402, used in tool result serialization
