import asyncio
import json
import logging
import sys
from types import SimpleNamespace
from unittest.mock import Mock, patch

from starlette.requests import Request
from starlette.responses import Response

from core.audit import add_audit_event, changed_fields
from core.erp_auth import _deny
from core.erp_batch import ErpItemError, log_erp_item_failure
from core.logging import JsonFormatter, effective_log_format, normalize_request_id, request_id_context
from core.request_context import request_id


def test_json_formatter_emits_correlation_and_safe_erp_fields_only():
    token = request_id_context.set("request-123")
    try:
        record = logging.LogRecord("hrms.erp", logging.WARNING, __file__, 10, "sync failed", (), None)
        record.event = "erp_item_failed"
        record.erp_batch_id = "batch-12345"
        record.erp_endpoint = "employees.bulk"
        record.error_code = "VALIDATION_ERROR"
        record.error_class = "ErpItemError"
        record.retryable = False
        record.erp_item_key = "EMPLOYEE-SECRET"
        record.password = "never-log-this"

        output = json.loads(JsonFormatter().format(record))

        assert output["request_id"] == "request-123"
        assert output["event"] == "erp_item_failed"
        assert output["erp_batch_id"] == "batch-12345"
        assert output["error_code"] == "VALIDATION_ERROR"
        assert "erp_item_key" not in output
        assert "password" not in output
    finally:
        request_id_context.reset(token)


def test_request_id_is_bounded_and_rejects_log_control_characters():
    assert normalize_request_id(" gateway-req:123 ") == "gateway-req:123"
    assert normalize_request_id("bad\nrequest-id") is None
    assert normalize_request_id("x" * 101) is None
    assert normalize_request_id(None) is None


def test_audit_request_context_prefers_canonical_middleware_id():
    request = Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": [(b"x-correlation-id", b"upstream-id")],
            "query_string": b"",
            "scheme": "http",
            "server": ("example.test", 80),
            "client": ("127.0.0.1", 1234),
            "http_version": "1.1",
        }
    )
    request.state.request_id = "canonical-id"
    assert request_id(request) == "canonical-id"


def test_audit_field_diff_omits_unchanged_fields_and_keeps_aliases():
    entity = SimpleNamespace(unit_id=12, is_active=True)
    assert changed_fields(entity, {"unit_id": 12, "is_active": True}) == []
    assert changed_fields(entity, {"unit_id": 13}, aliases={"unit_id": "unit_erp_id"}) == ["unit_erp_id"]


def test_deployed_environments_always_use_json_logs():
    assert effective_log_format("console", "production") == "json"
    assert effective_log_format("console", "uat") == "json"
    assert effective_log_format("json", "development") == "json"
    assert effective_log_format("", "development") == "console"


def test_json_formatter_keeps_trace_frames_without_exception_message():
    try:
        raise RuntimeError("employee private data")
    except RuntimeError:
        record = logging.LogRecord("hrms", logging.ERROR, __file__, 10, "unexpected failure", (), sys.exc_info())

    output = json.loads(JsonFormatter().format(record))
    assert output["exception_class"] == "RuntimeError"
    assert output["stacktrace"]
    assert "employee private data" not in json.dumps(output)


def test_erp_item_failure_never_logs_item_key():
    exc = ErpItemError("UNKNOWN_UNIT_ERP_ID", "Unknown unit", retryable=True)

    with patch("core.erp_batch.logger") as logger:
        log_erp_item_failure("EMPLOYEE-SECRET", exc, "batch-12345", "employees.bulk")

    extra = logger.warning.call_args.kwargs["extra"]
    assert extra["error_code"] == "UNKNOWN_UNIT_ERP_ID"
    assert "erp_item_key" not in extra
    assert "EMPLOYEE-SECRET" not in repr(extra)


def test_erp_auth_denial_logs_only_reason_and_safe_request_metadata():
    request = Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/integrations/erp/employees/EMPLOYEE-SECRET",
            "headers": [],
            "query_string": b"token=secret",
            "scheme": "https",
            "server": ("example.test", 443),
            "client": ("203.0.113.9", 4567),
            "http_version": "1.1",
        }
    )
    request.scope["route"] = SimpleNamespace(path="/api/v1/integrations/erp/employees/{erp_id}")

    with patch("core.erp_auth.logger") as logger:
        _deny(request, "invalid_signature")

    extra = logger.warning.call_args.kwargs["extra"]
    assert extra["event"] == "erp_auth_denied"
    assert extra["reason"] == "invalid_signature"
    assert extra["route_template"].endswith("{erp_id}")
    assert "EMPLOYEE-SECRET" not in repr(extra)
    assert "secret" not in repr(extra)


def test_audit_event_uses_request_context_when_request_id_is_omitted():
    session = Mock()
    token = request_id_context.set("audit-request-123")
    try:
        add_audit_event(
            session,
            actor=None,
            action="EMPLOYEE_DEACTIVATED",
            entity_type="employee",
            entity_id="42",
        )
    finally:
        request_id_context.reset(token)

    audit_row = session.add.call_args.args[0]
    assert audit_row.request_id == "audit-request-123"


def test_request_middleware_logs_route_template_and_returns_safe_request_id():
    from main import log_requests

    request = Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/api/v1/employees/EMPLOYEE-SECRET",
            "headers": [(b"x-request-id", b"request-456")],
            "query_string": b"token=secret",
            "scheme": "https",
            "server": ("example.test", 443),
            "client": ("203.0.113.9", 4567),
            "http_version": "1.1",
        }
    )
    request.scope["route"] = SimpleNamespace(path="/api/v1/employees/{employee_id}")

    async def call_next(_request):
        assert request_id_context.get() == "request-456"
        return Response(status_code=200)

    with patch("main.logger") as logger:
        response = asyncio.run(log_requests(request, call_next))

    assert response.headers["X-Request-ID"] == "request-456"
    completed = next(call.kwargs["extra"] for call in logger.info.call_args_list if call.args[0] == "request_completed")
    assert completed["route_template"] == "/api/v1/employees/{employee_id}"
    assert "path" not in completed
    assert "EMPLOYEE-SECRET" not in repr(completed)
    assert "secret" not in repr(completed)
    assert request_id_context.get() is None
