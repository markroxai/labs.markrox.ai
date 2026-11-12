"""Task suite: schema, loading, selection, and reference checks.

Tasks live in `tasks/*.yaml`, one list of tasks per file. Each task names the citations
that support its answer and a partial order of required tool steps; Lab 01 grades runs
against these.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from harness.tools import ARG_SCHEMAS, FINAL_TOOL, Citation, Corpus

HARNESS_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TASKS_DIR = HARNESS_ROOT / "tasks"

TaskType = Literal["lookup", "multi_hop", "compare", "unanswerable"]
ID_PREFIX: dict[str, str] = {
    "lookup": "lookup",
    "multi_hop": "multi",
    "compare": "compare",
    "unanswerable": "unans",
}
ToolName = Literal["search_corpus", "list_sections", "read_document", "submit_answer"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RequiredStep(_Strict):
    """A tool call the run must contain. `args` is a partial match: listed keys must equal."""

    tool: ToolName
    args: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _args_belong_to_tool(self) -> RequiredStep:
        unknown = set(self.args) - set(ARG_SCHEMAS[self.tool].model_fields)
        if unknown:
            raise ValueError(f"{self.tool} has no argument(s) {sorted(unknown)}")
        return self


class Expected(_Strict):
    answer_contains: list[str] = Field(default_factory=list)
    abstain: bool = False
    citations: list[Citation] = Field(default_factory=list)  # citing any one is enough
    required_steps: list[RequiredStep] = Field(min_length=1)

    @model_validator(mode="after")
    def _consistent(self) -> Expected:
        if self.abstain and (self.citations or self.answer_contains):
            raise ValueError("abstain tasks have no citations or answer_contains")
        if not self.abstain and not (self.citations and self.answer_contains):
            raise ValueError("answerable tasks need citations and answer_contains")
        if self.required_steps[-1].tool != FINAL_TOOL:
            raise ValueError(f"required_steps must end with {FINAL_TOOL}")
        return self


class Task(_Strict):
    id: str = Field(pattern=r"^[a-z]+-\d{3}$")
    type: TaskType
    question: str = Field(min_length=10)
    expected: Expected
    tags: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _id_matches_type(self) -> Task:
        prefix = ID_PREFIX[self.type]
        if not self.id.startswith(f"{prefix}-"):
            raise ValueError(f"{self.type} task ids start with '{prefix}-' (got {self.id})")
        if (self.type == "unanswerable") != self.expected.abstain:
            raise ValueError("expected.abstain must be true exactly for unanswerable tasks")
        return self


def load_tasks(tasks_dir: Path = DEFAULT_TASKS_DIR) -> list[Task]:
    """All tasks from tasks/*.yaml, in file then list order. Task ids must be unique."""
    tasks: list[Task] = []
    for path in sorted(tasks_dir.glob("*.yaml")):
        tasks += [Task.model_validate(raw) for raw in yaml.safe_load(path.read_text())]
    ids = [t.id for t in tasks]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        raise ValueError(f"Duplicate task ids: {duplicates}")
    return tasks


def select_tasks(tasks: list[Task], selector: str) -> list[Task]:
    """`all`, a tag (`smoke`), a type (`lookup`), or comma-separated task ids."""
    if selector == "all":
        return tasks
    chosen = [t for t in tasks if selector in t.tags or t.type == selector]
    if chosen:
        return chosen
    wanted = [s.strip() for s in selector.split(",")]
    by_id = {t.id: t for t in tasks}
    missing = [w for w in wanted if w not in by_id]
    if missing:
        raise ValueError(f"No tasks match {missing} (try all, a tag, a type, or task ids)")
    return [by_id[w] for w in wanted]


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).lower()


def check_references(tasks: list[Task], corpus: Corpus) -> list[str]:
    """Problems with task references, as readable strings; empty means all good.

    Checks that every cited section and every doc_id/section_id in required_steps exists,
    and that each `answer_contains` term appears in the text of the cited sections, so
    every expected answer is grounded in the corpus.
    """
    problems: list[str] = []

    def section_text(task_id: str, doc_id: str, section_id: str | None) -> str | None:
        sections = corpus.sections(doc_id)
        if sections is None:
            problems.append(f"{task_id}: unknown doc_id '{doc_id}'")
            return None
        if section_id is None:
            return ""
        for section in sections:
            if section.section_id == section_id:
                return f"{section.heading} {section.text}"
        problems.append(f"{task_id}: '{doc_id}' has no section_id '{section_id}'")
        return None

    for task in tasks:
        cited = [section_text(task.id, c.doc_id, c.section_id) for c in task.expected.citations]
        for step in task.expected.required_steps:
            if "doc_id" in step.args:
                section_text(task.id, step.args["doc_id"], step.args.get("section_id"))
        evidence = _squash(" ".join(t for t in cited if t))
        for term in task.expected.answer_contains:
            if _squash(term) not in evidence:
                problems.append(f"{task.id}: '{term}' not found in any cited section")
    return problems
