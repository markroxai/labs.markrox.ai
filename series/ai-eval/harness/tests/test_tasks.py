import pytest
from pydantic import ValidationError

from harness.corpus import load_corpus
from harness.models import complete, load_fixture
from harness.tasks import DEFAULT_TASKS_DIR, Task, check_references, load_tasks, select_tasks
from harness.tools import execute_tool, tool_specs


@pytest.fixture(scope="module")
def tasks():
    return load_tasks()


def test_suite_shape(tasks):
    counts = {
        t: sum(task.type == t for task in tasks)
        for t in ("lookup", "multi_hop", "compare", "unanswerable")
    }
    assert counts == {"lookup": 10, "multi_hop": 8, "compare": 6, "unanswerable": 6}
    assert len(select_tasks(tasks, "smoke")) == 5


def test_all_references_exist_and_answers_are_grounded(tasks):
    assert check_references(tasks, load_corpus()) == []


def test_select_tasks(tasks):
    assert len(select_tasks(tasks, "all")) == 30
    assert {t.type for t in select_tasks(tasks, "compare")} == {"compare"}
    assert [t.id for t in select_tasks(tasks, "lookup-003,unans-002")] == [
        "lookup-003",
        "unans-002",
    ]
    with pytest.raises(ValueError, match="lookup-999"):
        select_tasks(tasks, "lookup-999")


def _task(**changes):
    raw = {
        "id": "lookup-900",
        "type": "lookup",
        "question": "What are the four core functions?",
        "expected": {
            "answer_contains": ["Govern"],
            "citations": [{"doc_id": "nist-ai-100-1", "section_id": "5"}],
            "required_steps": [{"tool": "search_corpus"}, {"tool": "submit_answer"}],
        },
    }
    raw.update(changes)
    return raw


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"id": "multi-900"}, "start with 'lookup-'"),
        ({"type": "unanswerable", "id": "unans-900"}, "abstain must be true"),
        (
            {
                "expected": {
                    "answer_contains": ["x"],
                    "citations": [],
                    "required_steps": [{"tool": "submit_answer"}],
                }
            },
            "need citations",
        ),
        (
            {
                "expected": {
                    "answer_contains": ["x"],
                    "citations": [{"doc_id": "d", "section_id": "1"}],
                    "required_steps": [{"tool": "search_corpus"}],
                }
            },
            "end with submit_answer",
        ),
        (
            {
                "expected": {
                    "answer_contains": ["x"],
                    "citations": [{"doc_id": "d", "section_id": "1"}],
                    "required_steps": [
                        {"tool": "read_document", "args": {"doc": "d"}},
                        {"tool": "submit_answer"},
                    ],
                }
            },
            "no argument",
        ),
        ({"tags": ["smoke"], "extra": 1}, "Extra inputs"),
    ],
)
def test_schema_rejects_bad_tasks(changes, message):
    with pytest.raises(ValidationError, match=message):
        Task.model_validate(_task(**changes))


def test_reference_check_reports_problems():
    task = Task.model_validate(
        _task(
            expected={
                "answer_contains": ["Govern", "Quantum"],
                "citations": [
                    {"doc_id": "nist-ai-100-1", "section_id": "5"},
                    {"doc_id": "nist-ai-100-1", "section_id": "99"},
                ],
                "required_steps": [
                    {"tool": "read_document", "args": {"doc_id": "no-such-doc"}},
                    {"tool": "submit_answer"},
                ],
            }
        )
    )
    assert check_references([task], load_corpus()) == [
        "lookup-900: 'nist-ai-100-1' has no section_id '99'",
        "lookup-900: unknown doc_id 'no-such-doc'",
        "lookup-900: 'Quantum' not found in any cited section",
    ]


def test_tasks_dir_is_in_harness():
    assert (DEFAULT_TASKS_DIR / "lookup.yaml").exists()


@pytest.mark.parametrize(
    "task_id", ["lookup-001", "lookup-002", "multi-001", "compare-001", "unans-001"]
)
def test_smoke_tasks_have_correct_mock_runs(tasks, task_id):
    """The `correct` mock replay of every smoke task runs cleanly over the real corpus,
    covers the required steps in order, and submits an answer that meets expectations."""
    task = next(t for t in tasks if t.id == task_id)
    assert "smoke" in task.tags and "correct" in load_fixture(task_id).scenarios
    corpus = load_corpus()
    messages = [{"role": "user", "content": task.question}]
    calls, final = [], None
    while final is None:
        response = complete("mock", messages, tool_specs(), task_id=task_id)
        messages.append(response.to_message())
        for call in response.tool_calls:
            result = execute_tool(corpus, call.name, call.args)
            assert result.error is None, (call.name, result.error)
            calls.append(call)
            messages.append(
                {"role": "tool", "tool_call_id": call.id, "content": result.model_dump_json()}
            )
            if result.ends_run:
                final = result.output

    remaining = iter(calls)  # required steps must appear in order (other calls may interleave)
    for step in task.expected.required_steps:
        assert any(
            c.name == step.tool and all(c.args.get(k) == v for k, v in step.args.items())
            for c in remaining
        ), f"missing step {step}"
    assert final["abstain"] == task.expected.abstain
    for term in task.expected.answer_contains:
        assert term.lower() in final["answer"].lower()
    if task.expected.citations:
        expected = {(c.doc_id, c.section_id) for c in task.expected.citations}
        assert expected & {(c["doc_id"], c["section_id"]) for c in final["citations"]}
