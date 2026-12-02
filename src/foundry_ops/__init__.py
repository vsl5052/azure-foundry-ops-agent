"""Keyless Azure Foundry operations agent package."""

from foundry_ops.agent import MicrosoftFoundryAgentRunner, build_agent_runner
from foundry_ops.chunker import StructureAwareChunker
from foundry_ops.config import AzureOpsSettings, get_azure_credential, get_settings
from foundry_ops.content_safety import AzureContentSafetyGuard
from foundry_ops.doc_intel import AzureDocumentLayoutParser
from foundry_ops.eval_runner import (
    EvalCase,
    EvalCaseResult,
    EvalSummary,
    load_eval_dataset,
    run_azure_ai_evaluation,
    run_offline_eval,
)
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
from foundry_ops.telemetry import configure_telemetry, get_tracer
from foundry_ops.tools import (
    OPS_TOOL_FUNCTIONS,
    check_vendor_approval_tier,
    lookup_sla_target,
    verify_po_invoice_totals,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AgentRunResult",
    "AzureContentSafetyGuard",
    "AzureDocumentLayoutParser",
    "AzureOpsSettings",
    "AzureSearchIndexBackend",
    "ContentSafetyGuard",
    "DocumentChunk",
    "DocumentLayoutParser",
    "EvalCase",
    "EvalCaseResult",
    "EvalSummary",
    "FoundryAgentRunner",
    "IntakeSummary",
    "MicrosoftFoundryAgentRunner",
    "MockContentSafetyGuard",
    "MockDocumentLayoutParser",
    "MockFoundryAgentRunner",
    "MockSearchIndexBackend",
    "OPS_TOOL_FUNCTIONS",
    "ParsedDocument",
    "SafetyCheckResult",
    "SearchHit",
    "SearchIndexBackend",
    "StructureAwareChunker",
    "build_agent_runner",
    "build_ops_index_schema",
    "check_vendor_approval_tier",
    "configure_telemetry",
    "discover_input_files",
    "get_azure_credential",
    "get_settings",
    "get_tracer",
    "load_eval_dataset",
    "lookup_sla_target",
    "run_azure_ai_evaluation",
    "run_intake",
    "run_offline_eval",
    "verify_po_invoice_totals",
]
