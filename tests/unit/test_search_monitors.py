import pytest
from unittest.mock import MagicMock

from exa_py.monitors.client import SearchMonitorsClient
from exa_py.monitors.types import (
    SearchMonitor,
    TriggerSearchMonitorResponse,
    UpdateSearchMonitorParams,
)


@pytest.fixture
def mock_client():
    return MagicMock()


@pytest.fixture
def monitors_client(mock_client):
    return SearchMonitorsClient(mock_client)


def _make_monitor(id: str) -> dict:
    return {
        "id": id,
        "name": f"Monitor {id}",
        "status": "active",
        "search": {"query": "test"},
        "trigger": {"type": "interval", "period": "1d"},
        "outputSchema": None,
        "metadata": None,
        "webhook": {"url": "https://example.com/hook"},
        "nextRunAt": None,
        "createdAt": "2026-01-01T00:00:00Z",
        "updatedAt": "2026-01-01T00:00:00Z",
    }


class TestSearchMonitorsListAll:
    def test_list_all_sends_the_status_filter_with_every_page(self, monitors_client, mock_client):
        mock_client.request.side_effect = [
            {"data": [_make_monitor("sm_1")], "hasMore": True, "nextCursor": "cursor_1"},
            {"data": [_make_monitor("sm_2")], "hasMore": False, "nextCursor": None},
        ]

        results = list(monitors_client.list_all(status="archived"))

        assert [monitor.id for monitor in results] == ["sm_1", "sm_2"]
        assert [call.kwargs["params"] for call in mock_client.request.call_args_list] == [
            {"status": "archived"},
            {"cursor": "cursor_1", "status": "archived"},
        ]

    def test_monitor_status_passes_back_as_update_params(self):
        monitor = SearchMonitor.model_validate({**_make_monitor("sm_1"), "status": "archived"})
        assert UpdateSearchMonitorParams(status=monitor.status).status == "archived"


def _make_run(id: str) -> dict:
    return {
        "id": id,
        "monitorId": "sm_123",
        "status": "completed",
        "output": None,
        "failReason": None,
        "startedAt": "2026-01-01T00:00:00Z",
        "completedAt": "2026-01-01T00:05:00Z",
        "failedAt": None,
        "cancelledAt": None,
        "durationMs": 300000,
        "createdAt": "2026-01-01T00:00:00Z",
        "updatedAt": "2026-01-01T00:05:00Z",
    }


class TestTriggerResponse:
    def test_trigger_returns_typed_response(self, monitors_client, mock_client):
        mock_client.request.return_value = {"triggered": True}
        result = monitors_client.trigger("sm_123")
        assert isinstance(result, TriggerSearchMonitorResponse)
        assert result.triggered is True


class TestSearchMonitorRunOutputContent:
    """``output.content`` is text for a text ``outputSchema`` and otherwise JSON
    matching the schema, so the field accepts any JSON value."""

    def _make_run_with_content(self, content) -> dict:
        run = _make_run("run_1")
        run["output"] = {"results": None, "content": content, "grounding": None}
        return run

    def test_get_run_with_structured_content(self, monitors_client, mock_client):
        structured = {"summary": "AI breakthroughs", "count": 3}
        mock_client.request.return_value = self._make_run_with_content(structured)
        run = monitors_client.runs.get("sm_123", "run_1")
        assert run.output is not None
        assert run.output.content == structured

    def test_get_run_with_string_content(self, monitors_client, mock_client):
        mock_client.request.return_value = self._make_run_with_content("plain text")
        run = monitors_client.runs.get("sm_123", "run_1")
        assert run.output is not None
        assert run.output.content == "plain text"

    def test_list_runs_with_structured_content(self, monitors_client, mock_client):
        structured = {"summary": "AI breakthroughs"}
        mock_client.request.return_value = {
            "data": [self._make_run_with_content(structured)],
            "hasMore": False,
            "nextCursor": None,
        }
        runs = monitors_client.runs.list("sm_123")
        assert runs.data[0].output.content == structured

    def test_get_run_with_list_content(self, monitors_client, mock_client):
        structured_list = [
            {"title": "First hit", "url": "https://example.com/1"},
            {"title": "Second hit", "url": "https://example.com/2"},
        ]
        mock_client.request.return_value = self._make_run_with_content(structured_list)
        run = monitors_client.runs.get("sm_123", "run_1")
        assert run.output is not None
        assert run.output.content == structured_list

    @pytest.mark.parametrize("content", [3, 2.5, True])
    def test_get_run_with_scalar_content(self, monitors_client, mock_client, content):
        mock_client.request.return_value = self._make_run_with_content(content)
        run = monitors_client.runs.get("sm_123", "run_1")
        assert run.output is not None
        assert run.output.content == content
        assert type(run.output.content) is type(content)


class TestSearchMonitorRunFailReason:
    """``failReason`` is open: a reason this SDK does not list still parses."""

    def _make_failed_run(self, fail_reason: str) -> dict:
        run = _make_run("run_1")
        run.update(
            status="failed",
            failReason=fail_reason,
            completedAt=None,
            failedAt="2026-01-01T00:05:00Z",
        )
        return run

    def test_get_failed_run_with_unlisted_reason(self, monitors_client, mock_client):
        mock_client.request.return_value = self._make_failed_run("some_future_reason")
        run = monitors_client.runs.get("sm_123", "run_1")
        assert run.fail_reason == "some_future_reason"
