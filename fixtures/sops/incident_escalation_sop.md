# Cloud Operations Incident Escalation SOP

**Document ID:** SOP-OPS-014  
**Owner:** Platform Reliability & AI Operations  
**Last Reviewed:** November 2026

## 1. Severity Classification & Response Targets

| Severity | Impact Criteria | Initial Ack SLA | Escalation Channel | Postmortem Requirement |
| :--- | :--- | :--- | :--- | :--- |
| SEV-1 | Complete production outage or active security breach | 10 minutes | Page On-Call SRE + Security Lead + VP Eng | Mandatory within 24 hours |
| SEV-2 | Degraded core inference latency (>5s P95) or partial outage | 30 minutes | On-Call SRE + Service Owner | Mandatory within 72 hours |
| SEV-3 | Single non-critical workflow failure with manual workaround | 4 business hours | Team Slack triage queue | Optional summary in weekly review |
| SEV-4 | Minor cosmetic defect or documentation discrepancy | Next business day | Backlog ticket | Not required |

## 2. Keyless Identity & Containment Steps
During any SEV-1 incident involving Azure AI endpoints or storage accounts:
1. Never distribute static API keys via chat or email; revoke unused local auth where `disableLocalAuth` is enforced.
2. Review Entra ID Managed Identity sign-in logs and Azure Monitor HTTP 429 / 5xx spikes before scaling TPM quotas.
3. Capture Application Insights trace IDs for failing tool calls and attach them to the incident timeline.
