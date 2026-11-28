from __future__ import annotations

import json

_SLA_MATRIX: dict[str, dict[str, str]] = {
    "SEV-1": {
        "severity": "SEV-1",
        "impact": "Complete production outage or active security breach",
        "initial_ack_sla": "10 minutes",
        "escalation_channel": "Page On-Call SRE + Security Lead + VP Eng",
        "postmortem_requirement": "Mandatory within 24 hours",
    },
    "SEV-2": {
        "severity": "SEV-2",
        "impact": "Degraded core inference latency (>5s P95) or partial outage",
        "initial_ack_sla": "30 minutes",
        "escalation_channel": "On-Call SRE + Service Owner",
        "postmortem_requirement": "Mandatory within 72 hours",
    },
    "SEV-3": {
        "severity": "SEV-3",
        "impact": "Single non-critical workflow failure with manual workaround",
        "initial_ack_sla": "4 business hours",
        "escalation_channel": "Team Slack triage queue",
        "postmortem_requirement": "Optional summary in weekly review",
    },
    "SEV-4": {
        "severity": "SEV-4",
        "impact": "Minor cosmetic defect or documentation discrepancy",
        "initial_ack_sla": "Next business day",
        "escalation_channel": "Backlog ticket",
        "postmortem_requirement": "Not required",
    },
}


def lookup_sla_target(severity: str) -> str:
    """Return initial acknowledgement SLA, escalation channel, and postmortem rules for SEV-1..SEV-4."""
    key = severity.strip().upper()
    if key not in _SLA_MATRIX:
        return json.dumps({"error": f"Unknown severity '{severity}'. Expected SEV-1 through SEV-4."})
    return json.dumps(_SLA_MATRIX[key])


def check_vendor_approval_tier(annual_value_usd: float, handles_pii: bool = False) -> str:
    """Determine required procurement/security approvers per SOP-SEC-008."""
    if annual_value_usd > 50_000 or handles_pii:
        return json.dumps(
            {
                "tier": "Tier 3 (High / Regulated)",
                "data_classification": "Confidential / Regulated PII",
                "required_approvers": ["CISO Delegate", "Legal Counsel", "VP Finance"],
                "max_turnaround_business_days": 14,
            }
        )
    if annual_value_usd >= 10_000:
        return json.dumps(
            {
                "tier": "Tier 2 (Standard)",
                "data_classification": "Internal Operational Data",
                "required_approvers": ["Security Analyst", "Procurement Lead"],
                "max_turnaround_business_days": 7,
            }
        )
    return json.dumps(
        {
            "tier": "Tier 1 (Low Spend)",
            "data_classification": "Public / Non-PII",
            "required_approvers": ["Department Manager"],
            "max_turnaround_business_days": 3,
        }
    )


def verify_po_invoice_totals(subtotal: float, tax_rate_pct: float, invoiced_total: float) -> str:
    """Verify invoice arithmetic against subtotal, tax percentage, and billed total."""
    expected_tax = round(subtotal * (tax_rate_pct / 100.0), 2)
    expected_total = round(subtotal + expected_tax, 2)
    delta = round(invoiced_total - expected_total, 2)
    return json.dumps(
        {
            "subtotal": round(subtotal, 2),
            "tax_rate_pct": tax_rate_pct,
            "expected_tax": expected_tax,
            "expected_total": expected_total,
            "invoiced_total": round(invoiced_total, 2),
            "delta": delta,
            "matches": abs(delta) <= 0.01,
        }
    )


OPS_TOOL_FUNCTIONS = {
    lookup_sla_target,
    check_vendor_approval_tier,
    verify_po_invoice_totals,
}
