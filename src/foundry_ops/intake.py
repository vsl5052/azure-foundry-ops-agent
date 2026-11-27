from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from foundry_ops.chunker import StructureAwareChunker
from foundry_ops.models import DocumentChunk
from foundry_ops.protocols import DocumentLayoutParser, SearchIndexBackend

_SUPPORTED_EXTS = {".md", ".markdown", ".txt", ".pdf"}


class IntakeSummary(BaseModel):
    files_processed: int = Field(ge=0)
    chunks_created: int = Field(ge=0)
    tables_detected: int = Field(ge=0)
    chunks_uploaded: int = Field(ge=0)


def discover_input_files(target: Path) -> list[Path]:
    if target.is_file():
        if target.suffix.lower() not in _SUPPORTED_EXTS:
            raise ValueError(f"Unsupported input file format: {target.suffix}")
        return [target]
    if target.is_dir():
        return sorted(
            p for p in target.rglob("*") if p.is_file() and p.suffix.lower() in _SUPPORTED_EXTS
        )
    raise FileNotFoundError(f"Target path does not exist: {target}")


def run_intake(
    target: Path,
    parser: DocumentLayoutParser,
    chunker: StructureAwareChunker,
    search_backend: SearchIndexBackend,
) -> IntakeSummary:
    files = discover_input_files(target)
    all_chunks: list[DocumentChunk] = []
    tables_detected = 0

    for file_path in files:
        parsed = parser.parse(str(file_path))
        tables_detected += parsed.tables_count
        all_chunks.extend(chunker.chunk_document(parsed))

    uploaded = search_backend.upload_chunks(all_chunks) if all_chunks else 0
    return IntakeSummary(
        files_processed=len(files),
        chunks_created=len(all_chunks),
        tables_detected=tables_detected,
        chunks_uploaded=uploaded,
    )
