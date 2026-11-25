from __future__ import annotations

from functools import lru_cache

from azure.identity import DefaultAzureCredential
from pydantic_settings import BaseSettings, SettingsConfigDict


class AzureOpsSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    use_mock_azure: bool = True

    azure_foundry_project_endpoint: str = ""
    azure_openai_deployment: str = "gpt-4o-mini"
    azure_embedding_deployment: str = "text-embedding-3-small"

    azure_search_endpoint: str = ""
    azure_search_index: str = "ops-knowledge-idx"

    azure_docintel_endpoint: str = ""
    azure_content_safety_endpoint: str = ""
    applicationinsights_connection_string: str = ""

    def validate_live_endpoints(self) -> None:
        if self.use_mock_azure:
            return
        required = {
            "AZURE_FOUNDRY_PROJECT_ENDPOINT": self.azure_foundry_project_endpoint,
            "AZURE_SEARCH_ENDPOINT": self.azure_search_endpoint,
            "AZURE_DOCINTEL_ENDPOINT": self.azure_docintel_endpoint,
            "AZURE_CONTENT_SAFETY_ENDPOINT": self.azure_content_safety_endpoint,
        }
        missing = [name for name, val in required.items() if not val.strip()]
        if missing:
            raise ValueError(
                "Live Azure mode requires endpoints configured for: " + ", ".join(missing)
            )


def get_azure_credential() -> DefaultAzureCredential:
    # Managed Identity in Azure, Azure CLI (`az login`) locally; no static keys.
    return DefaultAzureCredential()


@lru_cache(maxsize=1)
def get_settings() -> AzureOpsSettings:
    return AzureOpsSettings()
