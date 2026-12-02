from __future__ import annotations

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter

DEFAULT_SERVICE_NAME = "azure-foundry-ops-agent"


def configure_telemetry(
    connection_string: str | None = None,
    service_name: str = DEFAULT_SERVICE_NAME,
    span_exporter: SpanExporter | None = None,
) -> trace.Tracer:
    """Configure Azure Monitor telemetry when a connection string is present, or a local tracer."""
    if connection_string and connection_string.strip():
        from azure.monitor.opentelemetry import configure_azure_monitor

        configure_azure_monitor(connection_string=connection_string.strip())
        return trace.get_tracer(service_name)

    resource = Resource.create({"service.name": service_name})
    provider = TracerProvider(resource=resource)
    if span_exporter is not None:
        provider.add_span_processor(SimpleSpanProcessor(span_exporter))
    # Return a tracer scoped to this provider instance so repeated test runs do not overwrite globals.
    return provider.get_tracer(service_name)


def get_tracer(service_name: str = DEFAULT_SERVICE_NAME) -> trace.Tracer:
    return trace.get_tracer(service_name)
