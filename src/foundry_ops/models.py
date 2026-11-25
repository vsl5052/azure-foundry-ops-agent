from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ParsedDocument(BaseModel):
    source_path: str
    markdown_content: str
    tables_count: int = Field(default=0, ge=0)
    page_count: int = Field(default=1, ge=1)


class DocumentChunk(BaseModel):
    chunk_id: str
    source_path: str
    heading_path: str
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class SearchHit(BaseModel):
    chunk_id: str
    source_path: str
    heading_path: str
    content: str
    score: float = Field(ge=0.0)


class SafetyCheckResult(BaseModel):
    is_safe: bool
    prompt_injection_detected: bool = False
    groundedness_score: float | None = Field(default=None, ge=0.0, le=1.0)
    flagged_reason: str | None = None


class AgentRunResult(BaseModel):
    answer: str
    citations: list[str] = Field(default_factory=list)
    tool_calls: list[str] = Field(default_factory=list)
    safety: SafetyCheckResult
