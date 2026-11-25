"""Keyless Azure Foundry operations agent package."""

from foundry_ops.config import AzureOpsSettings, get_azure_credential, get_settings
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

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AgentRunResult",
    "AzureOpsSettings",
    "ContentSafetyGuard",
    "DocumentChunk",
    "DocumentLayoutParser",
    "FoundryAgentRunner",
    "MockContentSafetyGuard",
    "MockDocumentLayoutParser",
    "MockFoundryAgentRunner",
    "MockSearchIndexBackend",
    "ParsedDocument",
    "SafetyCheckResult",
    "SearchHit",
    "SearchIndexBackend",
    "get_azure_credential",
    "get_settings",
]
