from __future__ import annotations

import hashlib
import re

from foundry_ops.models import DocumentChunk, ParsedDocument

_HEADING_LINE_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_TABLE_BLOCK_RE = re.compile(
    r"(^\|[^\n]+\|\r?\n\|[:\-\s|]+\|\r?\n(?:^\|[^\n]+\|\r?\n?)*)",
    flags=re.MULTILINE,
)


class StructureAwareChunker:
    """Splits layout Markdown by heading hierarchy while keeping tables intact."""

    def __init__(self, max_chunk_chars: int = 1200, overlap_chars: int = 120) -> None:
        if max_chunk_chars <= 0:
            raise ValueError("max_chunk_chars must be positive")
        if overlap_chars < 0 or overlap_chars >= max_chunk_chars:
            raise ValueError("overlap_chars must satisfy 0 <= overlap_chars < max_chunk_chars")
        self.max_chunk_chars = max_chunk_chars
        self.overlap_chars = overlap_chars

    def chunk_document(self, document: ParsedDocument) -> list[DocumentChunk]:
        sections = self._split_by_headings(document.markdown_content)
        chunks: list[DocumentChunk] = []

        for heading_path, section_body in sections:
            segments = self._split_section_keeping_tables(section_body)
            for idx, segment in enumerate(segments):
                has_table = bool(_TABLE_BLOCK_RE.search(segment))
                digest = hashlib.sha1(
                    f"{document.source_path}:{heading_path}:{idx}".encode("utf-8")
                ).hexdigest()[:16]
                chunks.append(
                    DocumentChunk(
                        chunk_id=digest,
                        source_path=document.source_path,
                        heading_path=heading_path,
                        content=segment,
                        metadata={
                            "has_table": has_table,
                            "chunk_index": idx,
                            "document_tables": document.tables_count,
                        },
                    )
                )
        return chunks

    @staticmethod
    def _split_by_headings(markdown: str) -> list[tuple[str, str]]:
        stack: list[tuple[int, str]] = []
        sections: list[tuple[str, str]] = []
        buffer: list[str] = []
        current_path = "Document Root"

        for line in markdown.splitlines():
            match = _HEADING_LINE_RE.match(line)
            if match:
                body = "\n".join(buffer).strip()
                if body:
                    sections.append((current_path, body))
                    buffer = []
                level = len(match.group(1))
                title = match.group(2).strip()
                while stack and stack[-1][0] >= level:
                    stack.pop()
                stack.append((level, title))
                current_path = " > ".join(item[1] for item in stack)
            else:
                buffer.append(line)

        tail = "\n".join(buffer).strip()
        if tail:
            sections.append((current_path, tail))
        return sections

    def _split_section_keeping_tables(self, body: str) -> list[str]:
        segments: list[str] = []
        cursor = 0
        for match in _TABLE_BLOCK_RE.finditer(body):
            prose_before = body[cursor : match.start()].strip()
            if prose_before:
                segments.extend(self._chunk_prose(prose_before))
            # Never split a Markdown pipe table across chunks so row/column context stays intact.
            segments.append(match.group(1).strip())
            cursor = match.end()

        prose_after = body[cursor:].strip()
        if prose_after:
            segments.extend(self._chunk_prose(prose_after))
        return [seg for seg in segments if seg]

    def _chunk_prose(self, text: str) -> list[str]:
        if len(text) <= self.max_chunk_chars:
            return [text]

        out: list[str] = []
        start = 0
        while start < len(text):
            end = min(len(text), start + self.max_chunk_chars)
            if end < len(text):
                split_at = text.rfind("\n", start, end)
                if split_at <= start:
                    split_at = text.rfind(" ", start, end)
                if split_at > start:
                    end = split_at
            chunk_text = text[start:end].strip()
            if chunk_text:
                out.append(chunk_text)
            if end >= len(text):
                break
            start = max(end - self.overlap_chars, start + 1)
        return out
