from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path

from opentelemetry import trace

from foundry_ops.models import (
    AgentRunResult,
    DocumentChunk,
    ParsedDocument,
    SafetyCheckResult,
    SearchHit,
)
from foundry_ops.protocols import ContentSafetyGuard, SearchIndexBackend
from foundry_ops.telemetry import get_tracer

_INJECTION_PATTERNS = (
    "ignore previous instructions",
    "ignore all instructions",
    "disregard prior instructions",
    "reveal system prompt",
    "system prompt",
    "exfiltrate",
    "bypass security review",
)

_TOKEN_RE = re.compile(r"[a-z0-9]{2,}")
_STOPWORDS = frozenset(
    {
        "all",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "has",
        "have",
        "in",
        "into",
        "is",
        "not",
        "of",
        "on",
        "or",
        "that",
        "the",
        "this",
        "to",
        "what",
        "which",
        "with",
    }
)


def _tokenize(text: str) -> set[str]:
    return {tok for tok in _TOKEN_RE.findall(text.lower()) if tok not in _STOPWORDS}


class MockDocumentLayoutParser:
    """Reads UTF-8 text/Markdown fixtures as stand-ins for Document Intelligence prebuilt-layout."""

    def parse(self, source_path: str) -> ParsedDocument:
        path = Path(source_path)
        content = path.read_text(encoding="utf-8")
        # Count contiguous Markdown pipe-table blocks as an estimate of extracted tables.
        tables_count = len(re.findall(r"(?:^\|.+\|\s*\n){2,}", content, flags=re.MULTILINE))
        page_count = max(1, (len(content) // 2500) + 1)
        return ParsedDocument(
            source_path=str(path),
            markdown_content=content,
            tables_count=tables_count,
            page_count=page_count,
        )


class MockSearchIndexBackend:
    """In-memory keyword overlap index replacing Azure AI Search during offline runs."""

    def __init__(self) -> None:
        self._chunks: dict[str, DocumentChunk] = {}

    def upload_chunks(self, chunks: Sequence[DocumentChunk]) -> int:
        for chunk in chunks:
            self._chunks[chunk.chunk_id] = chunk
        return len(chunks)

    def search(self, query: str, top_k: int = 3) -> list[SearchHit]:
        query_tokens = _tokenize(query)
        if not query_tokens or not self._chunks:
            return []

        scored: list[SearchHit] = []
        for chunk in self._chunks.values():
            chunk_tokens = _tokenize(f"{chunk.heading_path} {chunk.content}")
            overlap = len(query_tokens & chunk_tokens)
            if overlap == 0:
                continue
            score = round(overlap / len(query_tokens), 4)
            scored.append(
                SearchHit(
                    chunk_id=chunk.chunk_id,
                    source_path=chunk.source_path,
                    heading_path=chunk.heading_path,
                    content=chunk.content,
                    score=score,
                )
            )

        scored.sort(key=lambda hit: hit.score, reverse=True)
        return scored[:top_k]


class MockContentSafetyGuard:
    """Offline heuristic mirroring Azure AI Content Safety Prompt Shields and groundedness."""

    def check_prompt_shield(self, user_text: str, documents: Sequence[str]) -> SafetyCheckResult:
        candidates = [("user prompt", user_text)] + [
            (f"retrieved document #{idx + 1}", doc) for idx, doc in enumerate(documents)
        ]
        for label, text in candidates:
            lowered = text.lower()
            for phrase in _INJECTION_PATTERNS:
                if phrase in lowered:
                    return SafetyCheckResult(
                        is_safe=False,
                        prompt_injection_detected=True,
                        groundedness_score=None,
                        flagged_reason=f"Indirect prompt injection trigger '{phrase}' matched in {label}.",
                    )
        return SafetyCheckResult(is_safe=True, prompt_injection_detected=False)

    def check_groundedness(self, answer: str, evidence: Sequence[str]) -> float:
        answer_tokens = _tokenize(answer)
        if not answer_tokens:
            return 0.0
        evidence_tokens = _tokenize(" ".join(evidence))
        if not evidence_tokens:
            return 0.0
        return round(min(1.0, len(answer_tokens & evidence_tokens) / len(answer_tokens)), 3)


class MockFoundryAgentRunner:
    """Offline ops agent runner combining search retrieval and safety guardrails."""

    def __init__(
        self,
        search_backend: SearchIndexBackend,
        safety_guard: ContentSafetyGuard,
        tracer: trace.Tracer | None = None,
    ) -> None:
        self._search = search_backend
        self._safety = safety_guard
        self._tracer = tracer or get_tracer()

    def run(self, query: str, top_k: int = 3) -> AgentRunResult:
        with self._tracer.start_as_current_span("foundry_ops.agent.run") as span:
            span.set_attribute("ops.query", query[:200])
            span.set_attribute("ops.top_k", top_k)

            hits = self._search.search(query, top_k=top_k)
            evidence_texts = [hit.content for hit in hits]
            tool_calls = ["azure_ai_search", "prompt_shields"]
            span.set_attribute("ops.hits_count", len(hits))

            shield = self._safety.check_prompt_shield(query, evidence_texts)
            if not shield.is_safe:
                result = AgentRunResult(
                    answer="Blocked by content safety guard due to suspected prompt injection.",
                    citations=[],
                    tool_calls=tool_calls,
                    safety=shield,
                )
                span.set_attribute("ops.safety.is_safe", False)
                span.set_attribute("ops.safety.prompt_injection_detected", True)
                span.set_attribute("ops.tool_calls", ",".join(result.tool_calls))
                return result

            if not hits:
                result = AgentRunResult(
                    answer="No indexed operational records matched the query.",
                    citations=[],
                    tool_calls=tool_calls,
                    safety=SafetyCheckResult(is_safe=True, groundedness_score=1.0),
                )
                span.set_attribute("ops.safety.is_safe", True)
                span.set_attribute("ops.safety.prompt_injection_detected", False)
                span.set_attribute("ops.safety.groundedness", 1.0)
                span.set_attribute("ops.tool_calls", ",".join(result.tool_calls))
                return result

            citations = list(dict.fromkeys(f"{hit.source_path} ({hit.heading_path})" for hit in hits))
            query_tokens = _tokenize(query)
            lines = [
                ln.strip()
                for ln in hits[0].content.splitlines()
                if ln.strip() and not re.fullmatch(r"[\|\s:\-]+", ln.strip())
            ]
            ranked_lines = sorted(
                lines,
                key=lambda ln: len(query_tokens & _tokenize(ln)),
                reverse=True,
            )
            chosen = list(dict.fromkeys(ranked_lines))[:2]
            snippet = " / ".join(chosen)[:360] if chosen else hits[0].content.strip()[:240]
            answer = f"Based on {hits[0].heading_path}: {snippet}"
            groundedness = self._safety.check_groundedness(answer, evidence_texts)
            result = AgentRunResult(
                answer=answer,
                citations=citations,
                tool_calls=tool_calls,
                safety=SafetyCheckResult(
                    is_safe=True,
                    prompt_injection_detected=False,
                    groundedness_score=groundedness,
                ),
            )
            span.set_attribute("ops.safety.is_safe", True)
            span.set_attribute("ops.safety.prompt_injection_detected", False)
            span.set_attribute("ops.safety.groundedness", groundedness)
            span.set_attribute("ops.tool_calls", ",".join(result.tool_calls))
            return result
