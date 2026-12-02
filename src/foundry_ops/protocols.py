from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from foundry_ops.models import (
    AgentRunResult,
    DocumentChunk,
    ParsedDocument,
    SafetyCheckResult,
    SearchHit,
)


@runtime_checkable
class DocumentLayoutParser(Protocol):
    def parse(self, source_path: str) -> ParsedDocument: ...


@runtime_checkable
class SearchIndexBackend(Protocol):
    def upload_chunks(self, chunks: Sequence[DocumentChunk]) -> int: ...

    def search(self, query: str, top_k: int = 3) -> list[SearchHit]: ...


@runtime_checkable
class ContentSafetyGuard(Protocol):
    def check_prompt_shield(self, user_text: str, documents: Sequence[str]) -> SafetyCheckResult: ...

    def check_groundedness(self, answer: str, evidence: Sequence[str]) -> float: ...


@runtime_checkable
class FoundryAgentRunner(Protocol):
    def run(self, query: str, top_k: int = 3) -> AgentRunResult: ...
