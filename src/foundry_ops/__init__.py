"""Keyless Azure Foundry operations agent package."""

from foundry_ops.config import AzureOpsSettings, get_azure_credential, get_settings

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "AzureOpsSettings",
    "get_azure_credential",
    "get_settings",
]
