from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from foundry_ops import (
    AzureDocumentLayoutParser,
    AzureSearchIndexBackend,
    DocumentLayoutParser,
    MockDocumentLayoutParser,
    MockSearchIndexBackend,
    SearchIndexBackend,
    StructureAwareChunker,
    build_ops_index_schema,
    run_intake,
)
from foundry_ops.cli import app

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures"
SOP_PATH = FIXTURES_DIR / "sops" / "incident_escalation_sop.md"
INVOICE_PATH = FIXTURES_DIR / "invoices" / "sample_cloud_invoice.md"


def test_chunker_preserves_sop_and_invoice_tables_with_heading_hierarchy() -> None:
    parser = MockDocumentLayoutParser()
    chunker = StructureAwareChunker(max_chunk_chars=600, overlap_chars=60)

    sop_doc = parser.parse(str(SOP_PATH))
    sop_chunks = chunker.chunk_document(sop_doc)
    sop_tables = [c for c in sop_chunks if c.metadata.get("has_table")]
    assert len(sop_tables) == 1
    assert "Severity Classification & Response Targets" in sop_tables[0].heading_path
    for sev in ("SEV-1", "SEV-2", "SEV-3", "SEV-4"):
        assert sev in sop_tables[0].content

    inv_doc = parser.parse(str(INVOICE_PATH))
    inv_chunks = chunker.chunk_document(inv_doc)
    inv_tables = [c for c in inv_chunks if c.metadata.get("has_table")]
    assert len(inv_tables) == 1
    assert "Line Item Breakdown" in inv_tables[0].heading_path
    assert "CLD-GPU-01" in inv_tables[0].content
    assert "LOG-TEL-03" in inv_tables[0].content


def test_build_ops_index_schema_configures_hnsw_and_semantic_fields() -> None:
    schema = build_ops_index_schema("ops-knowledge-idx", vector_dimensions=1536)
    assert schema.name == "ops-knowledge-idx"

    fields_by_name = {f.name: f for f in schema.fields}
    assert fields_by_name["chunk_id"].key is True
    assert fields_by_name["content_vector"].vector_search_dimensions == 1536
    assert fields_by_name["content_vector"].vector_search_profile_name == "ops-hnsw-profile"

    assert schema.vector_search is not None
    assert [p.name for p in schema.vector_search.profiles] == ["ops-hnsw-profile"]
    assert [a.name for a in schema.vector_search.algorithms] == ["ops-hnsw"]

    assert schema.semantic_search is not None
    sem_cfg = schema.semantic_search.configurations[0]
    assert sem_cfg.name == "ops-semantic-config"
    assert sem_cfg.prioritized_fields.title_field.field_name == "heading_path"
    assert [c.field_name for c in sem_cfg.prioritized_fields.content_fields] == ["content"]


def test_live_adapters_satisfy_protocols_offline() -> None:
    doc_parser = AzureDocumentLayoutParser("https://example.cognitiveservices.azure.com")
    search_backend = AzureSearchIndexBackend("https://example.search.windows.net", "ops-idx")
    assert isinstance(doc_parser, DocumentLayoutParser)
    assert isinstance(search_backend, SearchIndexBackend)


def test_run_intake_indexes_all_fixtures_and_answers_queries() -> None:
    parser = MockDocumentLayoutParser()
    chunker = StructureAwareChunker()
    backend = MockSearchIndexBackend()

    summary = run_intake(FIXTURES_DIR, parser=parser, chunker=chunker, search_backend=backend)
    assert summary.files_processed == 4
    assert summary.tables_detected == 3
    assert summary.chunks_created == summary.chunks_uploaded
    assert summary.chunks_uploaded >= 7

    sev_hits = backend.search("SEV-1 initial ack SLA", top_k=2)
    assert sev_hits
    assert "SEV-1" in sev_hits[0].content

    inv_hits = backend.search("PO-88412 IGST", top_k=2)
    assert inv_hits
    assert "183,726.00" in inv_hits[0].content or "PO-88412" in inv_hits[0].content


def test_cli_ingest_and_search_mock_mode() -> None:
    runner = CliRunner()

    ingest_res = runner.invoke(app, ["ingest", str(FIXTURES_DIR), "--mock"])
    assert ingest_res.exit_code == 0, ingest_res.output
    assert "processed 4 file(s)" in ingest_res.output
    assert "detected 3 table(s)" in ingest_res.output

    search_res = runner.invoke(
        app,
        ["search", "SEV-1 outage SLA", "--source", str(FIXTURES_DIR), "--mock", "--top-k", "2"],
    )
    assert search_res.exit_code == 0, search_res.output
    assert "SEV-1" in search_res.output
