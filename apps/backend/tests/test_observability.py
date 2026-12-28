from fastapi.testclient import TestClient

from jarvis.app import app
from jarvis.observability import TraceStore, redact_sensitive


def test_structured_log_redaction_masks_secrets_and_private_payloads():
    record = redact_sensitive(
        None,
        "info",
        {
            "api_key": "sk-test-secret",
            "message": "do not log this private message",
            "detail": "Authorization: Bearer abc123",
            "event": "request_finished",
        },
    )
    assert record["api_key"] == "[REDACTED]"
    assert record["message"] == "[REDACTED]"
    assert "[REDACTED]" in record["detail"]
    assert "abc123" not in record["detail"]


def test_trace_store_is_bounded_and_does_not_keep_arbitrary_attributes():
    store = TraceStore(capacity=2)
    for index in range(3):
        span = store.start_span("test.span", "corr-123")
        store.finish_span(
            span,
            0,
            status="ok",
            attributes={"route": "/api/v1/health", "private_payload": f"secret-{index}"},
        )
    snapshot = store.snapshot()
    assert snapshot["retained"] == 2
    assert all("private_payload" not in span["attributes"] for span in snapshot["spans"])
    assert all(span["correlation_id"] == "corr-123" for span in snapshot["spans"])


def test_http_correlation_ids_and_trace_headers_are_returned():
    with TestClient(app) as client:
        response = client.get(
            "/api/v1/health",
            headers={"X-Request-ID": "request-123", "X-Correlation-ID": "workflow-456"},
        )
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "request-123"
    assert response.headers["X-Correlation-ID"] == "workflow-456"
    assert response.headers["X-Trace-ID"]


def test_diagnostics_export_includes_bounded_traces_without_payloads():
    with TestClient(app) as client:
        client.get("/api/v1/health", headers={"X-Correlation-ID": "diagnostics-test"})
        response = client.get("/api/v1/diagnostics")
    assert response.status_code == 200
    body = response.json()
    assert body["traces"]["scope"] == "bounded_process_local"
    assert body["privacy"]["trace_payloads_included"] is False
    assert any(
        span["correlation_id"] == "diagnostics-test"
        for span in body["traces"]["spans"]
    )


def test_child_span_inherits_trace_and_parent_span_ids():
    store = TraceStore()
    parent = store.start_span("http.request", "corr-parent")
    token = store.activate(parent)
    try:
        child = store.start_span("task.worker", "corr-parent")
    finally:
        store.deactivate(token)
    assert child["trace_id"] == parent["trace_id"]
    assert child["parent_span_id"] == parent["span_id"]
