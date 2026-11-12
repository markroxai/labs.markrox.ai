"""Command-line interface: run tasks, show traces, validate corpus and tasks.

Commands:
  run        Execute tasks with a given model, record traces
  show       Pretty-print one trace file
  check      Validate corpus + tasks references
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import typer
from rich.console import Console
from rich.syntax import Syntax
from rich.table import Table

from harness.agent import AgentRun
from harness.corpus import load_corpus
from harness.models import get_model
from harness.tasks import check_references, load_tasks, select_tasks
from harness.trace import TraceStep, TraceWriter, load_trace, now_iso

app = typer.Typer(help="AI Eval harness CLI")
console = Console()

HARNESS_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TRACES_DIR = HARNESS_ROOT / "traces"


@app.command()
def run(
    model: str = typer.Option("mock", "--model", "-m", help="Model name (from models.yaml)"),
    tasks: str = typer.Option(
        "smoke",
        "--tasks",
        "-t",
        help="Task selector: 'all', a tag, a type, or comma-separated task ids",
    ),
    out: Path | None = typer.Option(
        None,
        "--out",
        "-o",
        help="Output directory for traces (default: harness/traces/)",
    ),
    max_steps: int = typer.Option(12, "--max-steps", help="Max steps per task"),
) -> None:
    """Execute tasks with a model and record traces.

    Examples:
      harness run --model mock --tasks smoke
      harness run --model local-llama --tasks all --out traces/
      harness run --model mock --tasks lookup-001,lookup-002
    """
    traces_dir = Path(out) if out else DEFAULT_TRACES_DIR
    traces_dir.mkdir(parents=True, exist_ok=True)

    # Load corpus and tasks
    try:
        corpus = load_corpus()
        all_tasks = load_tasks()
    except Exception as exc:
        console.print(f"[red]Error loading corpus or tasks:[/red] {exc}")
        raise typer.Exit(1)

    # Select tasks
    try:
        selected = select_tasks(all_tasks, tasks)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1)

    # Validate model
    try:
        get_model(model)
    except Exception as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1)

    console.print(f"[bold]Running {len(selected)} task(s) with model '{model}'[/bold]")

    # Run tasks
    run_id = datetime.now().strftime("%Y-%m-%dT%H-%M-%S") + f"_{model}"
    results = []

    for i, task in enumerate(selected, 1):
        console.print(f"\n[cyan]({i}/{len(selected)})[/cyan] {task.id}: {task.question[:60]}...")

        trace_path = traces_dir / f"{run_id}_{task.id}.jsonl"

        # Determine scenario for mock model
        scenario = "correct"

        try:
            with TraceWriter(trace_path) as writer:
                agent = AgentRun(
                    run_id=run_id,
                    task_id=task.id,
                    question=task.question,
                    corpus=corpus,
                    model_name=model,
                    scenario=scenario,
                    max_steps=max_steps,
                )
                result = agent.run(trace_writer=writer)

                # Write run summary
                summary_step = TraceStep(
                    schema_version=1,
                    run_id=run_id,
                    task_id=task.id,
                    step=0,
                    type="run_summary",
                    ts=now_iso(),
                    total_steps=result["steps"],
                    total_tokens=result["total_tokens"],
                    total_cost_usd=result["total_cost_usd"],
                    total_latency_ms=result["total_latency_ms"],
                    success=result["success"],
                    outcome=result["outcome"],
                )
                writer.write_step(summary_step)

                results.append(result)
                status = "[green]✓[/green]" if result["success"] else "[red]✗[/red]"
                console.print(
                    f"  {status} {result['outcome']} | {result['steps']} steps | "
                    f"{result['total_tokens']} tokens | {result['total_latency_ms']}ms"
                )
                if result["errors"]:
                    for err in result["errors"]:
                        console.print(f"    [yellow]Warning:[/yellow] {err}")

        except Exception as exc:
            console.print(f"  [red]✗ Error:[/red] {exc}")
            results.append(
                {
                    "run_id": run_id,
                    "task_id": task.id,
                    "success": False,
                    "outcome": "error",
                    "error": str(exc),
                }
            )

    # Summary
    console.print("\n[bold]Summary[/bold]")
    success_count = sum(1 for r in results if r.get("success"))
    trace_display = traces_dir
    if traces_dir.is_relative_to(HARNESS_ROOT):
        trace_display = traces_dir.relative_to(HARNESS_ROOT)
    console.print(
        f"  {success_count}/{len(results)} successful | " f"Traces in {trace_display}"
    )


@app.command()
def show(
    trace_file: Path = typer.Argument(..., help="Path to trace JSONL file"),
) -> None:
    """Pretty-print one trace file."""
    if not trace_file.exists():
        console.print(f"[red]File not found: {trace_file}[/red]")
        raise typer.Exit(1)

    try:
        steps = load_trace(trace_file)
    except Exception as exc:
        console.print(f"[red]Error loading trace:[/red] {exc}")
        raise typer.Exit(1)

    if not steps:
        console.print("[yellow]Trace is empty[/yellow]")
        return

    # Show header
    first = steps[0]
    console.print(f"[bold]Trace:[/bold] {trace_file.name}")
    console.print(f"[bold]Run ID:[/bold] {first.run_id}")
    console.print(f"[bold]Task:[/bold] {first.task_id}")
    console.print()

    # Show steps
    for step in steps:
        if step.type == "run_summary":
            console.print("[bold cyan]Run Summary[/bold cyan]")
            table = Table(show_header=False)
            table.add_row("Outcome", step.outcome or "")
            table.add_row("Success", "Yes" if step.success else "No")
            table.add_row("Steps", str(step.total_steps))
            table.add_row("Tokens", str(step.total_tokens))
            table.add_row(
                "Cost (USD)", f"{step.total_cost_usd:.6f}" if step.total_cost_usd else "0"
            )
            table.add_row("Latency (ms)", str(step.total_latency_ms))
            console.print(table)
            continue

        if step.type == "llm_call":
            console.print(f"[bold yellow]Step {step.step}: LLM Call[/bold yellow]")
            table = Table(show_header=False)
            table.add_row("Model", step.model or "")
            table.add_row("Provider", step.provider or "")
            if step.content:
                table.add_row(
                    "Content",
                    step.content[:100] + ("..." if len(step.content) > 100 else ""),
                )
            if step.tool_calls:
                for call in step.tool_calls:
                    table.add_row("Tool", call.get("name", "?"))
            table.add_row("Tokens", f"in={step.tokens_in}, out={step.tokens_out}")
            table.add_row("Latency (ms)", str(step.latency_ms))
            table.add_row("Cost (USD)", f"{step.cost_usd:.6f}" if step.cost_usd else "0")
            console.print(table)

        elif step.type == "tool_call":
            console.print(f"[bold green]Step {step.step}: Tool Call[/bold green]")
            table = Table(show_header=False)
            table.add_row("Tool", step.tool or "")
            if step.args:
                args_str = json.dumps(step.args, indent=2)[:200]
                table.add_row("Args", args_str)
            if step.error:
                table.add_row(
                    "Error",
                    f"{step.error.get('code', '?')}: {step.error.get('message', '')}",
                )
            elif step.output:
                output_str = json.dumps(step.output, indent=2)[:200]
                table.add_row("Output", output_str)
            console.print(table)

        elif step.type == "final":
            console.print("[bold magenta]Final Answer[/bold magenta]")
            if step.output:
                answer_str = json.dumps(step.output, indent=2)
                console.print(Syntax(answer_str, "json", theme="monokai"))

        console.print()


@app.command()
def check() -> None:
    """Validate corpus and tasks references."""
    try:
        corpus = load_corpus()
        tasks = load_tasks()
    except Exception as exc:
        console.print(f"[red]Error loading corpus or tasks:[/red] {exc}")
        raise typer.Exit(1)

    console.print("[bold]Checking corpus and tasks...[/bold]")

    # Check references
    problems = check_references(tasks, corpus)

    if problems:
        console.print(f"[red]Found {len(problems)} problem(s):[/red]")
        for problem in problems:
            console.print(f"  [red]✗[/red] {problem}")
        raise typer.Exit(1)

    console.print(f"[green]✓ Corpus:[/green] {len(corpus.doc_ids)} documents")
    console.print(f"[green]✓ Tasks:[/green] {len(tasks)} tasks, all references valid")
    console.print("[green]✓ All checks passed[/green]")


if __name__ == "__main__":
    app()
