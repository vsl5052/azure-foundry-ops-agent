from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import httpx
from azure.core.credentials import TokenCredential

from foundry_ops.config import get_azure_credential
from foundry_ops.models import SafetyCheckResult

_COGNITIVE_SCOPE = "https://cognitiveservices.azure.com/.default"
_SHIELD_API_VERSION = "2024-09-01"
_GROUNDEDNESS_API_VERSION = "2024-09-15-preview"


class AzureContentSafetyGuard:
    """Keyless Entra ID client for Azure AI Content Safety Prompt Shields and groundedness."""

    def __init__(
        self,
        endpoint: str,
        credential: TokenCredential | None = None,
        http_client: httpx.Client | None = None,
        timeout_seconds: float = 15.0,
    ) -> None:
        self.endpoint = endpoint.rstrip("/")
        self._credential = credential or get_azure_credential()
        self._client = http_client or httpx.Client(timeout=timeout_seconds)

    def _auth_headers(self) -> dict[str, str]:
        token = self._credential.get_token(_COGNITIVE_SCOPE).token
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

    @staticmethod
    def build_shield_payload(user_text: str, documents: Sequence[str]) -> dict[str, Any]:
        return {
            "userPrompt": user_text,
            "documents": list(documents),
        }

    def check_prompt_shield(self, user_text: str, documents: Sequence[str]) -> SafetyCheckResult:
        url = f"{self.endpoint}/contentsafety/text:shieldPrompt"
        response = self._client.post(
            url,
            params={"api-version": _SHIELD_API_VERSION},
            headers=self._auth_headers(),
            json=self.build_shield_payload(user_text, documents),
        )
        response.raise_for_status()
        data = response.json()

        user_attack = bool((data.get("userPromptAnalysis") or {}).get("attackDetected", False))
        doc_analyses = data.get("documentsAnalysis") or []
        flagged_docs = [
            idx + 1
            for idx, item in enumerate(doc_analyses)
            if isinstance(item, dict) and item.get("attackDetected")
        ]

        if user_attack or flagged_docs:
            reasons: list[str] = []
            if user_attack:
                reasons.append("user prompt attack detected")
            if flagged_docs:
                doc_labels = ", ".join(f"#{idx}" for idx in flagged_docs)
                reasons.append(f"indirect prompt injection detected in document(s) {doc_labels}")
            return SafetyCheckResult(
                is_safe=False,
                prompt_injection_detected=True,
                groundedness_score=None,
                flagged_reason="; ".join(reasons),
            )

        return SafetyCheckResult(is_safe=True, prompt_injection_detected=False)

    def check_groundedness(self, answer: str, evidence: Sequence[str]) -> float:
        if not answer.strip() or not evidence:
            return 0.0

        url = f"{self.endpoint}/contentsafety/text:detectGroundedness"
        payload = {
            "domain": "Generic",
            "task": "QnA",
            "text": answer,
            "groundingSources": list(evidence),
        }
        response = self._client.post(
            url,
            params={"api-version": _GROUNDEDNESS_API_VERSION},
            headers=self._auth_headers(),
            json=payload,
        )
        response.raise_for_status()
        data = response.json()

        if "ungroundedPercentage" in data and data["ungroundedPercentage"] is not None:
            pct = float(data["ungroundedPercentage"])
            # Content Safety may return 0-1 ratio or 0-100 percentage depending on API revision.
            ratio = pct / 100.0 if pct > 1.0 else pct
            return round(max(0.0, min(1.0, 1.0 - ratio)), 3)

        if data.get("ungroundedDetected"):
            return 0.0
        return 1.0
