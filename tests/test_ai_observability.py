import json
import logging
import sys

from backend.core.logging_config import StructuredJsonFormatter
from backend.core import observability


def test_json_formatter_emits_structured_log_fields():
    record = logging.LogRecord(
        name="backend.ai",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="AI operation completed",
        args=(),
        exc_info=None,
    )

    record.event = "ai_operation_completed"
    record.operation = "test-operation"
    record.component = "test"
    record.environment = "test"

    result = json.loads(StructuredJsonFormatter().format(record))

    assert result["level"] == "INFO"
    assert result["logger"] == "backend.ai"
    assert result["message"] == "AI operation completed"
    assert result["event"] == "ai_operation_completed"
    assert result["operation"] == "test-operation"
    assert result["component"] == "test"
    assert result["environment"] == "test"
    assert result["timestamp"].endswith("Z")


def test_json_formatter_does_not_expose_exception_message():
    try:
        raise RuntimeError("sensitive test exception content")
    except RuntimeError:
        exception_info = sys.exc_info()

    record = logging.LogRecord(
        name="backend.ai",
        level=logging.ERROR,
        pathname=__file__,
        lineno=20,
        msg="AI operation failed",
        args=(),
        exc_info=exception_info,
    )

    result = StructuredJsonFormatter().format(record)

    assert "RuntimeError" in result
    assert "sensitive test exception content" not in result
    assert json.loads(result)["exception_type"] == "RuntimeError"


def test_observability_decorator_attaches_langsmith_metadata_and_tags(
    monkeypatch,
    caplog,
):
    captured = {}

    def fake_traceable(**kwargs):
        captured.update(kwargs)

        def decorate(function):
            return function

        return decorate

    monkeypatch.setattr(observability, "traceable", fake_traceable)

    @observability.observe_ai_operation(
        name="test-ai-operation",
        component="test_component",
    )
    def sample_operation(value):
        return value + 1

    with caplog.at_level(logging.INFO, logger="backend.ai"):
        assert sample_operation(4) == 5

    assert captured["name"] == "test-ai-operation"
    assert captured["run_type"] == "chain"
    assert "orderbridge-ai" in captured["tags"]
    assert "test_component" in captured["tags"]
    assert captured["metadata"]["service"] == "orderbridge-ai"
    assert captured["metadata"]["component"] == "test_component"

    assert any(
        record.event == "ai_operation_started"
        for record in caplog.records
    )
    assert any(
        record.event == "ai_operation_completed"
        for record in caplog.records
    )


def test_observability_logs_failure_without_swallowing_exception(
    monkeypatch,
    caplog,
):
    def fake_traceable(**kwargs):
        def decorate(function):
            return function

        return decorate

    monkeypatch.setattr(observability, "traceable", fake_traceable)

    @observability.observe_ai_operation(
        name="test-failing-operation",
        component="test_component",
    )
    def failing_operation():
        raise ValueError("private exception content")

    with caplog.at_level(logging.ERROR, logger="backend.ai"):
        try:
            failing_operation()
        except ValueError as exc:
            assert str(exc) == "private exception content"
        else:
            raise AssertionError("Expected ValueError was not raised.")

    failures = [
        record for record in caplog.records
        if getattr(record, "event", None) == "ai_operation_failed"
    ]

    assert len(failures) == 1
    assert failures[0].error_type == "ValueError"
    assert failures[0].getMessage() == "AI operation failed"
