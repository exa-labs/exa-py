"""MonitorsClient sends each call to its endpoint and parses what the API returns."""

from unittest.mock import MagicMock

import pytest

from exa_py.websets.monitors.client import MonitorsClient
from exa_py.websets.types import (
    CreateMonitorParameters,
    MonitorBehaviorRefresh,
    MonitorBehaviorSearch,
    MonitorBehaviorSearchConfig,
    MonitorCadence,
    MonitorRefreshBehaviorContentsConfig,
    MonitorRefreshBehaviorEnrichmentsConfig,
    MonitorStatus,
    UpdateMonitor,
    WebsetCompanyEntity,
)

SEARCH_BEHAVIOR = {
    "type": "search",
    "config": {
        "query": "AI startups",
        "criteria": [{"description": "Must be AI focused"}],
        "entity": {"type": "company"},
        "count": 10,
        "behavior": "append",
    },
}

MONITOR = {
    "id": "monitor_123",
    "object": "monitor",
    "status": "enabled",
    "websetId": "ws_123",
    "cadence": {"cron": "0 9 * * *", "timezone": "Etc/UTC"},
    "behavior": SEARCH_BEHAVIOR,
    "lastRun": {
        "id": "run_123",
        "object": "monitor_run",
        "status": "completed",
        "monitorId": "monitor_123",
        "type": "search",
        "completedAt": "2023-01-01T10:00:00Z",
        "failedAt": None,
        "canceledAt": None,
        "createdAt": "2023-01-01T09:00:00Z",
        "updatedAt": "2023-01-01T10:00:00Z",
    },
    "nextRunAt": "2023-01-02T09:00:00Z",
    "metadata": {"key": "value"},
    "createdAt": "2023-01-01T00:00:00Z",
    "updatedAt": "2023-01-01T00:00:00Z",
}

MONITOR_RUN = {
    "id": "run_123",
    "object": "monitor_run",
    "status": "completed",
    "monitorId": "monitor_123",
    "type": "search",
    "completedAt": "2023-01-01T10:00:00Z",
    "failedAt": None,
    "canceledAt": None,
    "createdAt": "2023-01-01T09:00:00Z",
    "updatedAt": "2023-01-01T10:00:00Z",
}

CREATE_BODY = {
    "websetId": "ws_123",
    "cadence": {"cron": "0 9 * * *", "timezone": "America/New_York"},
    "behavior": SEARCH_BEHAVIOR,
    "metadata": {"environment": "test"},
}


@pytest.fixture
def parent_mock():
    return MagicMock()


@pytest.fixture
def monitors_client(parent_mock):
    return MonitorsClient(parent_mock)


@pytest.mark.parametrize(
    "params",
    [
        CreateMonitorParameters(
            webset_id="ws_123",
            cadence=MonitorCadence(cron="0 9 * * *", timezone="America/New_York"),
            behavior=MonitorBehaviorSearch(
                type="search",
                config=MonitorBehaviorSearchConfig(
                    query="AI startups",
                    criteria=[{"description": "Must be AI focused"}],
                    entity=WebsetCompanyEntity(type="company"),
                    count=10,
                ),
            ),
            metadata={"environment": "test"},
        ),
        CREATE_BODY,
    ],
    ids=["model", "dict"],
)
def test_create_monitor_sends_its_parameters(monitors_client, parent_mock, params):
    parent_mock.request.return_value = MONITOR

    result = monitors_client.create(params)

    parent_mock.request.assert_called_once_with(
        "/websets/v0/monitors", data=CREATE_BODY, method="POST", params=None
    )
    assert result.webset_id == "ws_123"


@pytest.mark.parametrize(
    ("config", "wire"),
    [
        (MonitorRefreshBehaviorContentsConfig(target="contents"), {"target": "contents"}),
        (
            MonitorRefreshBehaviorEnrichmentsConfig(
                target="enrichments", enrichments={"ids": ["enrich_123"]}
            ),
            {"target": "enrichments", "enrichments": {"ids": ["enrich_123"]}},
        ),
    ],
    ids=["contents", "enrichments"],
)
def test_a_refresh_monitor_sends_and_reads_back_its_target(
    monitors_client, parent_mock, config, wire
):
    behavior = {"type": "refresh", "config": wire}
    parent_mock.request.return_value = {**MONITOR, "behavior": behavior}

    result = monitors_client.create(
        CreateMonitorParameters(
            webset_id="ws_123",
            cadence=MonitorCadence(cron="0 9 * * 1"),
            behavior=MonitorBehaviorRefresh(type="refresh", config=config),
        )
    )

    assert parent_mock.request.call_args.kwargs["data"]["behavior"] == behavior
    assert result.behavior.config == config


def test_get_monitor(monitors_client, parent_mock):
    parent_mock.request.return_value = MONITOR

    result = monitors_client.get("monitor_123")

    parent_mock.request.assert_called_once_with(
        "/websets/v0/monitors/monitor_123", data=None, method="GET", params=None
    )
    assert result.id == "monitor_123"
    assert result.status == "enabled"


@pytest.mark.parametrize(
    ("kwargs", "params"),
    [
        (
            {"cursor": "cursor_123", "limit": 10, "webset_id": "ws_123"},
            {"cursor": "cursor_123", "limit": 10, "websetId": "ws_123"},
        ),
        ({}, {}),
    ],
    ids=["filters", "no-filters"],
)
def test_list_monitors_sends_only_the_filters_given(monitors_client, parent_mock, kwargs, params):
    parent_mock.request.return_value = {"data": [MONITOR], "hasMore": False, "nextCursor": None}

    result = monitors_client.list(**kwargs)

    parent_mock.request.assert_called_once_with(
        "/websets/v0/monitors", data=None, method="GET", params=params
    )
    assert [monitor.id for monitor in result.data] == ["monitor_123"]


@pytest.mark.parametrize(
    "params",
    [
        UpdateMonitor(status=MonitorStatus.disabled, metadata={"updated": "true"}),
        {"status": "disabled", "metadata": {"updated": "true"}},
    ],
    ids=["model", "dict"],
)
def test_update_monitor_sends_its_parameters(monitors_client, parent_mock, params):
    parent_mock.request.return_value = {**MONITOR, "status": "disabled"}

    monitors_client.update("monitor_123", params)

    parent_mock.request.assert_called_once_with(
        "/websets/v0/monitors/monitor_123",
        data={"status": "disabled", "metadata": {"updated": "true"}},
        method="PATCH",
        params=None,
    )


def test_delete_monitor(monitors_client, parent_mock):
    parent_mock.request.return_value = {**MONITOR, "status": "disabled"}

    monitors_client.delete("monitor_123")

    parent_mock.request.assert_called_once_with(
        "/websets/v0/monitors/monitor_123", data=None, method="DELETE", params=None
    )


def test_list_monitor_runs(monitors_client, parent_mock):
    parent_mock.request.return_value = {"data": [MONITOR_RUN], "hasMore": False, "nextCursor": None}

    result = monitors_client.runs.list("monitor_123")

    parent_mock.request.assert_called_once_with(
        "/websets/v0/monitors/monitor_123/runs", data=None, method="GET", params=None
    )
    assert [(run.id, run.monitor_id) for run in result.data] == [("run_123", "monitor_123")]


def test_get_monitor_run(monitors_client, parent_mock):
    parent_mock.request.return_value = MONITOR_RUN

    result = monitors_client.runs.get("monitor_123", "run_123")

    parent_mock.request.assert_called_once_with(
        "/websets/v0/monitors/monitor_123/runs/run_123", data=None, method="GET", params=None
    )
    assert (result.id, result.monitor_id) == ("run_123", "monitor_123")
