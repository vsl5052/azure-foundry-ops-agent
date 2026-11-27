"""Keyless Azure Foundry operations agent package."""

from foundry_ops.chunker import StructureAwareChunker
from foundry_ops.config import AzureOpsSettings, get_azure_credential, get_settings
from foundry_ops.doc_intel import AzureDocumentLayoutParser
from foundry_ops.intake import IntakeSummary, discover_input_files, run_intake
from foundry_ops.mocks import (
    MockContentSafetyGuard,
    MockDocumentLayoutParser,
    MockFoundryAgentRunner,
    MockSearchIndexBackend,
)
from foundry_ops.models import (
    AgentRunResult,
    DocumentChunk,
    ParsedDocument,
    SafetyCheckResult,
    SearchHit,
)
from foundry_ops.protocols import (
    ContentSafetyGuard,
    DocumentLayoutParser,
    FoundryAgentRunner,
    SearchIndexBackend,
)
from foundry_ops.search_index import AzureSearchIndexBackend, build_ops_index_schema

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AgentRunResult",
    "AzureDocumentLayoutParser",
    "AzureOpsSettings",
    "AzureSearchIndexBackend",
    "ContentSafetyGuard",
    "DocumentChunk",
    "DocumentLayoutParser",
    "FoundryAgentRunner",
    "IntakeSummary",
    "MockContentSafetyGuard",
    "MockDocumentLayoutParser",
    "MockFoundryAgentRunner",
    "MockSearchIndexBackend",
    "ParsedDocument",
    "SafetyCheckResult",
    "SearchHit",
    "SearchIndexBackend",
    "StructureAwareChunker",
    "build_ops_index_schema",
    "discover_input_files",
    "get_azure_credential",
    "get_settings",
    "run_intake",
]
