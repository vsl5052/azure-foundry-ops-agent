from __future__ import annotations

from pathlib import Path

from azure.ai.documentintelligence import DocumentIntelligenceClient
from azure.ai.documentintelligence.models import DocumentContentFormat
from azure.core.credentials import TokenCredential

from foundry_ops.config import get_azure_credential
from foundry_ops.models import ParsedDocument


class AzureDocumentLayoutParser:
    """Calls Azure AI Document Intelligence prebuilt-layout returning Markdown."""

    def __init__(
        self,
        endpoint: str,
        credential: TokenCredential | None = None,
    ) -> None:
        self.endpoint = endpoint
        self._credential = credential or get_azure_credential()
        self._client = DocumentIntelligenceClient(
            endpoint=self.endpoint,
            credential=self._credential,
        )

    def parse(self, source_path: str) -> ParsedDocument:
        path = Path(source_path)
        raw_bytes = path.read_bytes()
        poller = self._client.begin_analyze_document(
            "prebuilt-layout",
            body=raw_bytes,
            output_content_format=DocumentContentFormat.MARKDOWN,
        )
        result = poller.result()
        return ParsedDocument(
            source_path=str(path),
            markdown_content=result.content or "",
            tables_count=len(result.tables or []),
            page_count=max(1, len(result.pages or [])),
        )
