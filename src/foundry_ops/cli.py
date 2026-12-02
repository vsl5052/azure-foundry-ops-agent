from __future__ import annotations

from pathlib import Path

import typer

from foundry_ops.agent import build_agent_runner
from foundry_ops.chunker import StructureAwareChunker
from foundry_ops.config import get_settings
from foundry_ops.doc_intel import AzureDocumentLayoutParser
from foundry_ops.eval_runner import load_eval_dataset, run_offline_eval
from foundry_ops.intake import run_intake
from foundry_ops.mocks import MockDocumentLayoutParser, MockSearchIndexBackend
from foundry_ops.search_index import AzureSearchIndexBackend

app = typer.Typer(
    help="Azure Foundry Ops Agent CLI for document layout parsing, chunking, and search intake."
)


def _resolve_use_mock(mock: bool | None) -> bool:
    if mock is not None:
        return mock
    return get_settings().use_mock_azure


@app.command("ingest")
def ingest(
    path: Path = typer.Argument(..., help="Document file or directory (Markdown, text, or PDF)."),
    mock: bool | None = typer.Option(
        None, "--mock/--live", help="Use offline mock adapters or live Azure Entra ID endpoints."
    ),
) -> None:
    use_mock = _resolve_use_mock(mock)
    settings = get_settings()
    chunker = StructureAwareChunker()

    if use_mock:
        parser = MockDocumentLayoutParser()
        backend = MockSearchIndexBackend()
    else:
        settings.validate_live_endpoints()
        parser = AzureDocumentLayoutParser(endpoint=settings.azure_docintel_endpoint)
        backend = AzureSearchIndexBackend(
            endpoint=settings.azure_search_endpoint,
            index_name=settings.azure_search_index,
        )
        backend.ensure_index()

    summary = run_intake(path, parser=parser, chunker=chunker, search_backend=backend)
    mode = "mock" if use_mock else "live"
    typer.echo(
        f"[{mode}] processed {summary.files_processed} file(s), "
        f"created {summary.chunks_created} chunk(s), "
        f"detected {summary.tables_detected} table(s), "
        f"uploaded {summary.chunks_uploaded} chunk(s)"
    )


@app.command("search")
def search(
    query: str = typer.Argument(..., help="Operational search query."),
    source: Path | None = typer.Option(
        None,
        "--source",
        help="Fixture file or directory to index in-memory when running in --mock mode.",
    ),
    top_k: int = typer.Option(3, "--top-k", min=1, max=10, help="Maximum search hits to return."),
    mock: bool | None = typer.Option(
        None, "--mock/--live", help="Use offline mock adapters or live Azure AI Search."
    ),
) -> None:
    use_mock = _resolve_use_mock(mock)
    settings = get_settings()

    if use_mock:
        if source is None:
            typer.echo("--source is required in --mock mode so chunks are loaded into memory.")
            raise typer.Exit(code=1)
        backend = MockSearchIndexBackend()
        run_intake(
            source,
            parser=MockDocumentLayoutParser(),
            chunker=StructureAwareChunker(),
            search_backend=backend,
        )
    else:
        settings.validate_live_endpoints()
        backend = AzureSearchIndexBackend(
            endpoint=settings.azure_search_endpoint,
            index_name=settings.azure_search_index,
        )

    hits = backend.search(query, top_k=top_k)
    if not hits:
        typer.echo("No matching chunks found.")
        return

    for idx, hit in enumerate(hits, start=1):
        first_line = " ".join(hit.content.splitlines())[:220]
        typer.echo(
            f"[{idx}] {hit.heading_path} ({hit.source_path}, score={hit.score:.3f})\n"
            f"    {first_line}"
        )


@app.command("ask")
def ask(
    query: str = typer.Argument(..., help="Operational question for the grounded Foundry agent."),
    source: Path | None = typer.Option(
        None,
        "--source",
        help="Fixture file or directory to index in-memory when running in --mock mode.",
    ),
    top_k: int = typer.Option(3, "--top-k", min=1, max=10, help="Maximum search hits to ground answer."),
    mock: bool | None = typer.Option(
        None, "--mock/--live", help="Use offline mock adapters or live Microsoft Foundry agent."
    ),
) -> None:
    use_mock = _resolve_use_mock(mock)
    settings = get_settings()

    if use_mock:
        if source is None:
            typer.echo("--source is required in --mock mode so chunks are loaded into memory.")
            raise typer.Exit(code=1)
        backend = MockSearchIndexBackend()
        run_intake(
            source,
            parser=MockDocumentLayoutParser(),
            chunker=StructureAwareChunker(),
            search_backend=backend,
        )
    else:
        settings.validate_live_endpoints()
        backend = AzureSearchIndexBackend(
            endpoint=settings.azure_search_endpoint,
            index_name=settings.azure_search_index,
        )

    runner = build_agent_runner(settings, search_backend=backend, use_mock=use_mock)
    result = runner.run(query, top_k=top_k)

    if result.safety.is_safe:
        safety_label = f"SAFE (groundedness={result.safety.groundedness_score})"
    else:
        reason = result.safety.flagged_reason or "prompt injection detected"
        safety_label = f"BLOCKED ({reason})"

    typer.echo(f"Safety: {safety_label}")
    typer.echo(f"Answer: {result.answer}")
    if result.citations:
        typer.echo("Citations:")
        for cite in result.citations:
            typer.echo(f"  - {cite}")
    if result.tool_calls:
        typer.echo(f"Tools: {', '.join(result.tool_calls)}")


@app.command("eval")
def evaluate_cmd(
    dataset: Path = typer.Argument(..., help="JSONL evaluation dataset path."),
    source: Path | None = typer.Option(
        None,
        "--source",
        help="Fixture file or directory to index in-memory when running in --mock mode.",
    ),
    top_k: int = typer.Option(3, "--top-k", min=1, max=10, help="Maximum search hits per case."),
    mock: bool | None = typer.Option(
        None, "--mock/--live", help="Run evaluation against offline mock or live Foundry agent."
    ),
    output: Path | None = typer.Option(
        None, "--output", help="Optional JSON path to write the full EvalSummary report."
    ),
    min_pass_rate: float = typer.Option(
        0.8, "--min-pass-rate", min=0.0, max=1.0, help="Minimum required pass rate threshold."
    ),
) -> None:
    if not dataset.is_file():
        typer.echo(f"Dataset file not found: {dataset}")
        raise typer.Exit(code=1)

    use_mock = _resolve_use_mock(mock)
    settings = get_settings()

    if use_mock:
        if source is None:
            typer.echo("--source is required in --mock mode so chunks are loaded into memory.")
            raise typer.Exit(code=1)
        backend = MockSearchIndexBackend()
        run_intake(
            source,
            parser=MockDocumentLayoutParser(),
            chunker=StructureAwareChunker(),
            search_backend=backend,
        )
    else:
        settings.validate_live_endpoints()
        backend = AzureSearchIndexBackend(
            endpoint=settings.azure_search_endpoint,
            index_name=settings.azure_search_index,
        )

    cases = load_eval_dataset(dataset)
    runner = build_agent_runner(settings, search_backend=backend, use_mock=use_mock)
    summary = run_offline_eval(cases, runner=runner, top_k=top_k)

    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(summary.model_dump_json(indent=2), encoding="utf-8")

    typer.echo(
        f"Eval Summary: {summary.passed_cases}/{summary.total_cases} passed "
        f"(pass_rate={summary.pass_rate:.3f}, "
        f"avg_groundedness={summary.avg_groundedness:.3f}, "
        f"avg_relevance={summary.avg_relevance:.3f}, "
        f"avg_tool_call_accuracy={summary.avg_tool_call_accuracy:.3f}, "
        f"injection_block_rate={summary.injection_block_rate:.3f})"
    )
    if summary.pass_rate < min_pass_rate:
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
