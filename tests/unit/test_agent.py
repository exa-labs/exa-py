from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from pydantic import BaseModel, Field

from exa_py import AsyncExa, Exa
from exa_py.agent import (
    AGENT_BETA_HEADER,
    AGENT_MAX_EFFORT_BETA,
    AgentDataSource,
    AgentNamespace,
    AgentRunCancelledError,
    AgentRunFailedError,
    AsyncAgentNamespace,
    AsyncBetaClient,
    BetaClient,
    ListAgentRunsResponse,
)

AGENT_BETAS = [AGENT_BETA_HEADER]


@pytest.fixture
def mock_client():
    return MagicMock()


@pytest.fixture
def run_client(mock_client):
    return AgentNamespace(mock_client).runs


def _make_run(run_id: str = "agent_run_123") -> dict:
    return {
        "id": run_id,
        "object": "agent_run",
        "status": "completed",
        "stopReason": "schema_satisfied",
        "createdAt": "2026-05-07T18:31:00.000Z",
        "completedAt": "2026-05-07T18:31:24.000Z",
        "request": {"query": "Find recent funding rounds."},
        "output": {
            "text": "Returned 1 company.",
            "structured": {"companies": [{"name": "Example AI"}]},
            "grounding": [
                {
                    "field": "structured.companies[0].name",
                    "citations": [{"url": "https://example.com", "title": "Example"}],
                    "score": 0.9,
                    "confidence": "high",
                }
            ],
        },
        "usage": {"agentComputeUnits": 0.1, "searches": 2},
        "costDollars": {"total": 0.02, "agentCompute": 0.01, "search": 0.01},
    }


class _MockAsyncSseResponse:
    def __init__(self, lines):
        self.lines = lines
        self.closed = False

    async def aiter_lines(self):
        for line in self.lines:
            yield line

    async def aclose(self):
        self.closed = True


class _CompanyOutput(BaseModel):
    company_name: str = Field(alias="companyName")


def test_create_agent_run(run_client, mock_client):
    mock_client.request.return_value = _make_run()

    result = run_client.create(
        query="Find recent funding rounds.",
        system_prompt="Prefer primary sources.",
        input={"data": [{"company": "Example AI"}]},
        output_schema={"type": "object"},
        effort="high",
        metadata={"workflow": "funding-watch"},
    )

    assert result.id == "agent_run_123"
    assert result.output.structured == {"companies": [{"name": "Example AI"}]}
    assert result.usage.agent_compute_units == 0.1
    mock_client.request.assert_called_once_with(
        "/agent/runs",
        data={
            "query": "Find recent funding rounds.",
            "systemPrompt": "Prefer primary sources.",
            "input": {"data": [{"company": "Example AI"}]},
            "outputSchema": {"type": "object"},
            "effort": "high",
            "metadata": {"workflow": "funding-watch"},
        },
        method="POST",
        params=None,
        headers={},
    )


def test_create_agent_run_serializes_data_sources(run_client, mock_client):
    mock_client.request.return_value = _make_run()

    run_client.create(
        query="Find recent funding rounds.",
        data_sources=[
            AgentDataSource(provider="financial_datasets"),
            {"provider": "custom_provider"},
        ],
    )

    payload = mock_client.request.call_args.kwargs["data"]
    assert payload["dataSources"] == [
        {"provider": "financial_datasets"},
        {"provider": "custom_provider"},
    ]


def test_agent_run_parses_data_source_usage_and_cost(run_client, mock_client):
    run = _make_run()
    run["usage"]["dataSources"] = {"financial_datasets": 3}
    run["costDollars"]["dataSources"] = {"financial_datasets": 0.05}
    mock_client.request.return_value = run

    result = run_client.create(query="Find recent funding rounds.")

    assert result.usage.data_sources == {"financial_datasets": 3}
    assert result.cost_dollars.data_sources == {"financial_datasets": 0.05}


def test_agent_run_does_not_accept_betas(run_client):
    with pytest.raises(TypeError, match="betas"):
        run_client.create(betas=AGENT_BETAS, query="Find recent funding rounds.")


def test_beta_create_agent_run_sends_legacy_betas_as_header(mock_client):
    mock_client.request.return_value = _make_run()
    run_client = BetaClient(mock_client).agent.runs

    run_client.create(betas=AGENT_BETAS, query="Find recent funding rounds.")

    mock_client.request.assert_called_once_with(
        "/agent/runs",
        data={"query": "Find recent funding rounds."},
        method="POST",
        params=None,
        headers={"Exa-Beta": AGENT_BETA_HEADER},
    )


def test_create_agent_run_sends_ultra_effort_and_budget(run_client, mock_client):
    mock_client.request.return_value = _make_run()

    run_client.create(
        query="Find recent funding rounds.",
        effort="ultra",
        budget={"maxCostDollars": 10, "maxDurationSeconds": 1800},
    )

    mock_client.request.assert_called_once_with(
        "/agent/runs",
        data={
            "query": "Find recent funding rounds.",
            "effort": "ultra",
            "budget": {"maxCostDollars": 10.0, "maxDurationSeconds": 1800},
        },
        method="POST",
        params=None,
        headers={},
    )


def test_beta_create_agent_run_omits_header_for_empty_betas(mock_client):
    mock_client.request.return_value = _make_run()
    run_client = BetaClient(mock_client).agent.runs

    run_client.create(betas=[], query="Find recent funding rounds.")

    mock_client.request.assert_called_once_with(
        "/agent/runs",
        data={"query": "Find recent funding rounds."},
        method="POST",
        params=None,
        headers={},
    )


def test_create_agent_run_converts_pydantic_output_schema(run_client, mock_client):
    mock_client.request.return_value = _make_run()

    run_client.create(
        query="Find recent funding rounds.",
        output_schema=_CompanyOutput,
    )

    payload = mock_client.request.call_args.kwargs["data"]
    assert payload["outputSchema"]["type"] == "object"
    assert "company_name" in payload["outputSchema"]["properties"]


def test_get_cancel_and_delete_agent_run_paths(run_client, mock_client):
    mock_client.request.side_effect = [
        _make_run(),
        {**_make_run(), "status": "cancelled", "stopReason": "cancelled"},
        {"id": "agent_run_123", "object": "agent_run.deleted", "deleted": True},
    ]

    assert run_client.get("agent_run_123").id == "agent_run_123"
    assert run_client.cancel("agent_run_123").status == "cancelled"
    assert run_client.delete("agent_run_123").deleted is True

    assert mock_client.request.call_args_list[0].args == ("/agent/runs/agent_run_123",)
    assert mock_client.request.call_args_list[0].kwargs["method"] == "GET"
    assert mock_client.request.call_args_list[1].args == (
        "/agent/runs/agent_run_123/cancel",
    )
    assert mock_client.request.call_args_list[1].kwargs["method"] == "POST"
    assert mock_client.request.call_args_list[2].args == ("/agent/runs/agent_run_123",)
    assert mock_client.request.call_args_list[2].kwargs["method"] == "DELETE"


def test_stop_agent_run_uses_no_beta_header(run_client, mock_client):
    mock_client.request.return_value = {**_make_run(), "stopReason": "stopped"}

    stopped = run_client.stop("agent_run_123")

    assert stopped.stop_reason == "stopped"
    call = mock_client.request.call_args_list[0]
    assert call.args == ("/agent/runs/agent_run_123/stop",)
    assert call.kwargs["method"] == "POST"
    assert call.kwargs["headers"] == {}


def test_list_agent_runs(run_client, mock_client):
    mock_client.request.return_value = {
        "object": "list",
        "data": [_make_run("agent_run_1")],
        "hasMore": False,
        "nextCursor": None,
    }

    result = run_client.list(cursor="c1", limit=10)

    assert isinstance(result, ListAgentRunsResponse)
    assert result.data[0].id == "agent_run_1"
    mock_client.request.assert_called_once_with(
        "/agent/runs",
        data=None,
        method="GET",
        params={"cursor": "c1", "limit": "10"},
        headers={},
    )


def test_get_agent_run_keeps_unlisted_status_and_stop_reason(run_client, mock_client):
    mock_client.request.return_value = {
        **_make_run(),
        "status": "paused",
        "stopReason": "timeout_partial",
    }

    run = run_client.get("agent_run_123")

    assert run.status == "paused"
    assert run.stop_reason == "timeout_partial"


def test_agent_run_events(run_client, mock_client):
    mock_client.request.return_value = {
        "object": "list",
        "data": [
            {
                "id": "1",
                "event": "agent_run.created",
                "data": {"id": "agent_run_123", "status": "queued"},
                "createdAt": "2026-05-07T18:31:00.000Z",
            }
        ],
        "hasMore": False,
        "nextCursor": None,
    }

    result = run_client.events.list("agent_run_123", limit=20)

    assert result.data[0].event == "agent_run.created"
    mock_client.request.assert_called_once_with(
        "/agent/runs/agent_run_123/events",
        data=None,
        method="GET",
        params={"limit": "20"},
        headers={},
    )


def test_beta_cancel_and_delete_agent_run_send_legacy_betas_as_header(mock_client):
    mock_client.request.side_effect = [
        {**_make_run(), "status": "cancelled", "stopReason": "cancelled"},
        {"id": "agent_run_123", "object": "agent_run.deleted", "deleted": True},
    ]
    run_client = BetaClient(mock_client).agent.runs

    cancelled = run_client.cancel("agent_run_123", betas=AGENT_BETAS)
    deleted = run_client.delete("agent_run_123", betas=AGENT_BETAS)

    assert cancelled.status == "cancelled"
    assert deleted.deleted is True
    assert mock_client.request.call_args_list[0].kwargs["headers"] == {
        "Exa-Beta": AGENT_BETA_HEADER
    }
    assert mock_client.request.call_args_list[1].kwargs["headers"] == {
        "Exa-Beta": AGENT_BETA_HEADER
    }


def test_beta_stop_agent_run_uses_max_effort_beta_by_default(mock_client):
    mock_client.request.return_value = {**_make_run(), "stopReason": "stopped"}
    run_client = BetaClient(mock_client).agent.runs

    stopped = run_client.stop("agent_run_123")

    assert stopped.stop_reason == "stopped"
    mock_client.request.assert_called_once_with(
        "/agent/runs/agent_run_123/stop",
        data=None,
        method="POST",
        params=None,
        headers={"Exa-Beta": AGENT_MAX_EFFORT_BETA},
    )


def test_stream_create_sets_sse_headers(run_client, mock_client):
    response = MagicMock()
    response.iter_lines.return_value = []
    mock_client.request.return_value = response

    events = run_client.create(query="Find companies.", stream=True)

    assert list(events) == []
    mock_client.request.assert_called_once_with(
        "/agent/runs",
        data={"query": "Find companies."},
        method="POST",
        params=None,
        headers={"Accept": "text/event-stream"},
    )
    response.close.assert_called_once()


def test_beta_stream_create_sets_sse_and_beta_headers(mock_client):
    response = MagicMock()
    response.iter_lines.return_value = []
    mock_client.request.return_value = response
    run_client = BetaClient(mock_client).agent.runs

    events = run_client.create(
        betas=AGENT_BETAS, query="Find companies.", stream=True
    )

    assert list(events) == []
    mock_client.request.assert_called_once_with(
        "/agent/runs",
        data={"query": "Find companies."},
        method="POST",
        params=None,
        headers={"Accept": "text/event-stream", "Exa-Beta": AGENT_BETA_HEADER},
    )
    response.close.assert_called_once()


def test_sync_streaming_request_raises_and_closes_error_response(monkeypatch):
    exa = Exa(api_key="test-api-key")
    response = MagicMock(status_code=400, text="beta header missing")
    post = MagicMock(return_value=response)
    monkeypatch.setattr("exa_py.api.requests.post", post)

    with pytest.raises(ValueError, match="beta header missing"):
        exa.request(
            "/agent/runs",
            data={"query": "Find companies."},
            headers={"Accept": "text/event-stream"},
        )

    response.close.assert_called_once()


def test_poll_until_finished_returns_terminal_run(run_client, mock_client, monkeypatch):
    mock_client.request.side_effect = [
        {**_make_run(), "status": "running"},
        {**_make_run(), "status": "completed"},
    ]
    sleep = MagicMock()
    monkeypatch.setattr("exa_py.agent.client.time.sleep", sleep)

    result = run_client.poll_until_finished(
        "agent_run_123", poll_interval=5, timeout_ms=1000
    )

    assert result.status == "completed"
    sleep.assert_called_once_with(0.005)


def test_create_and_wait_creates_then_polls(run_client, mock_client):
    mock_client.request.side_effect = [
        {**_make_run(), "status": "running"},
        {**_make_run(), "status": "completed"},
    ]

    result = run_client.create_and_wait(
        query="Find companies.",
        output_schema={"type": "object"},
        poll_interval=5,
        timeout_ms=600000,
    )

    assert result.status == "completed"
    assert mock_client.request.call_args_list[0].args == ("/agent/runs",)
    assert mock_client.request.call_args_list[0].kwargs["data"] == {
        "query": "Find companies.",
        "outputSchema": {"type": "object"},
    }
    assert mock_client.request.call_args_list[1].args == (
        "/agent/runs/agent_run_123",
    )


def test_create_and_wait_polls_every_second_for_two_minutes_by_default(
    run_client, mock_client, monkeypatch
):
    mock_client.request.return_value = {**_make_run(), "status": "running"}
    times = iter([0.0, 118.0, 120.0])
    monkeypatch.setattr("exa_py.agent.client.time.monotonic", lambda: next(times))
    sleep = MagicMock()
    monkeypatch.setattr("exa_py.agent.client.time.sleep", sleep)

    with pytest.raises(TimeoutError, match="within 120000ms"):
        run_client.create_and_wait(query="Find companies.")

    sleep.assert_called_once_with(1.0)


def test_create_and_wait_raises_for_failed_run(run_client, mock_client):
    failed_run = {
        **_make_run(),
        "status": "failed",
        "error": {"message": "Could not produce a final answer."},
    }
    mock_client.request.side_effect = [
        {**_make_run(), "status": "running"},
        failed_run,
    ]

    with pytest.raises(AgentRunFailedError) as exc_info:
        run_client.create_and_wait(
            query="Find companies.",
            poll_interval=5,
            timeout_ms=600000,
        )

    assert str(exc_info.value) == "Could not produce a final answer."
    assert exc_info.value.run.status == "failed"
    assert exc_info.value.run.id == "agent_run_123"


def test_create_and_wait_raises_for_cancelled_run(run_client, mock_client):
    mock_client.request.side_effect = [
        {**_make_run(), "status": "running"},
        {**_make_run(), "status": "cancelled", "stopReason": "cancelled"},
    ]

    with pytest.raises(AgentRunCancelledError) as exc_info:
        run_client.create_and_wait(
            query="Find companies.",
            poll_interval=5,
            timeout_ms=600000,
        )

    assert str(exc_info.value) == "Agent run agent_run_123 was cancelled"
    assert exc_info.value.run.status == "cancelled"


def test_beta_poll_until_finished_sends_legacy_betas_as_header(
    mock_client, monkeypatch
):
    mock_client.request.side_effect = [
        {**_make_run(), "status": "running"},
        {**_make_run(), "status": "completed"},
    ]
    sleep = MagicMock()
    monkeypatch.setattr("exa_py.agent.client.time.sleep", sleep)
    run_client = BetaClient(mock_client).agent.runs

    result = run_client.poll_until_finished(
        "agent_run_123", betas=AGENT_BETAS, poll_interval=5, timeout_ms=1000
    )

    assert result.status == "completed"
    assert mock_client.request.call_args_list[0].kwargs["headers"] == {
        "Exa-Beta": AGENT_BETA_HEADER
    }
    assert mock_client.request.call_args_list[1].kwargs["headers"] == {
        "Exa-Beta": AGENT_BETA_HEADER
    }


def test_beta_create_and_wait_sends_legacy_betas_as_header(mock_client):
    mock_client.request.side_effect = [
        {**_make_run(), "status": "running"},
        {**_make_run(), "status": "completed"},
    ]
    run_client = BetaClient(mock_client).agent.runs

    result = run_client.create_and_wait(
        betas=AGENT_BETAS,
        query="Find companies.",
        poll_interval=5,
        timeout_ms=1000,
    )

    assert result.status == "completed"
    assert mock_client.request.call_args_list[0].kwargs["headers"] == {
        "Exa-Beta": AGENT_BETA_HEADER
    }
    assert mock_client.request.call_args_list[1].kwargs["headers"] == {
        "Exa-Beta": AGENT_BETA_HEADER
    }


@pytest.mark.parametrize("beta", [False, True])
def test_poll_until_finished_caps_sleep_and_skips_late_poll(mock_client, monkeypatch, beta):
    mock_client.request.side_effect = [{**_make_run(), "status": "running"}, _make_run()]
    clock = SimpleNamespace(monotonic=MagicMock(side_effect=[0.0, 0.125, 0.25]), sleep=MagicMock())
    monkeypatch.setattr("exa_py.agent.client.time", clock)
    agent = BetaClient(mock_client).agent if beta else AgentNamespace(mock_client)

    with pytest.raises(TimeoutError, match="within 250ms"):
        agent.runs.poll_until_finished("agent_run_123", poll_interval=1000, timeout_ms=250)

    clock.sleep.assert_called_once_with(0.125)
    mock_client.request.assert_called_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("beta", [False, True])
async def test_async_poll_until_finished_caps_sleep_and_skips_late_poll(monkeypatch, beta):
    client = MagicMock()
    client.async_request = AsyncMock(side_effect=[{**_make_run(), "status": "running"}, _make_run()])
    loop = SimpleNamespace(time=MagicMock(side_effect=[0.0, 0.125, 0.25]))
    clock = SimpleNamespace(get_event_loop=lambda: loop, sleep=AsyncMock())
    monkeypatch.setattr("exa_py.agent.async_client.asyncio", clock)
    agent = AsyncBetaClient(client).agent if beta else AsyncAgentNamespace(client)

    with pytest.raises(TimeoutError, match="within 250ms"):
        await agent.runs.poll_until_finished("agent_run_123", poll_interval=1000, timeout_ms=250)

    clock.sleep.assert_awaited_once_with(0.125)
    client.async_request.assert_awaited_once()


def test_poll_until_finished_times_out(run_client, mock_client, monkeypatch):
    mock_client.request.return_value = {**_make_run(), "status": "running"}
    times = iter([0.0, 2.0])
    monkeypatch.setattr("exa_py.agent.client.time.monotonic", lambda: next(times))
    monkeypatch.setattr("exa_py.agent.client.time.sleep", MagicMock())

    with pytest.raises(TimeoutError):
        run_client.poll_until_finished(
            "agent_run_123", poll_interval=5, timeout_ms=1
        )


@pytest.mark.asyncio
async def test_async_agent_create():
    client = MagicMock()
    client.async_request = AsyncMock(return_value=_make_run())
    run = AsyncAgentNamespace(client).runs

    result = await run.create(query="Find recent funding rounds.", effort="auto")

    assert result.id == "agent_run_123"
    client.async_request.assert_awaited_once_with(
        "/agent/runs",
        data={"query": "Find recent funding rounds.", "effort": "auto"},
        method="POST",
        params=None,
        headers={},
    )


@pytest.mark.asyncio
async def test_async_agent_create_serializes_data_sources():
    client = MagicMock()
    client.async_request = AsyncMock(return_value=_make_run())
    run = AsyncAgentNamespace(client).runs

    await run.create(
        query="Find recent funding rounds.",
        data_sources=[AgentDataSource(provider="similar_web")],
    )

    assert client.async_request.await_args is not None
    payload = client.async_request.await_args.kwargs["data"]
    assert payload["dataSources"] == [{"provider": "similar_web"}]


@pytest.mark.asyncio
async def test_async_beta_agent_create_sends_legacy_betas_as_header():
    client = MagicMock()
    client.async_request = AsyncMock(return_value=_make_run())
    run = AsyncBetaClient(client).agent.runs

    result = await run.create(
        betas=AGENT_BETAS, query="Find recent funding rounds.", effort="auto"
    )

    assert result.id == "agent_run_123"
    client.async_request.assert_awaited_once_with(
        "/agent/runs",
        data={"query": "Find recent funding rounds.", "effort": "auto"},
        method="POST",
        params=None,
        headers={"Exa-Beta": AGENT_BETA_HEADER},
    )


@pytest.mark.asyncio
async def test_async_create_stream_parses_sse():
    client = MagicMock()
    client.async_request = AsyncMock(
        return_value=_MockAsyncSseResponse(
            [
                "id: 1",
                "event: agent_run.created",
                'data: {"id":"agent_run_123","status":"queued"}',
                "",
            ]
        )
    )
    run = AsyncAgentNamespace(client).runs

    stream = await run.create(query="Find companies.", stream=True)
    events = [event async for event in stream]

    assert events[0].event == "agent_run.created"
    assert events[0].data == {"id": "agent_run_123", "status": "queued"}
    assert client.async_request.return_value.closed is True
    client.async_request.assert_awaited_once_with(
        "/agent/runs",
        data={"query": "Find companies."},
        method="POST",
        params=None,
        headers={"Accept": "text/event-stream"},
    )


@pytest.mark.asyncio
async def test_async_beta_create_stream_sets_sse_and_beta_headers():
    client = MagicMock()
    client.async_request = AsyncMock(return_value=_MockAsyncSseResponse([]))
    run = AsyncBetaClient(client).agent.runs

    stream = await run.create(betas=AGENT_BETAS, query="Find companies.", stream=True)
    assert [event async for event in stream] == []
    assert client.async_request.return_value.closed is True
    client.async_request.assert_awaited_once_with(
        "/agent/runs",
        data={"query": "Find companies."},
        method="POST",
        params=None,
        headers={"Accept": "text/event-stream", "Exa-Beta": AGENT_BETA_HEADER},
    )


@pytest.mark.asyncio
async def test_async_streaming_request_raises_and_closes_error_response():
    exa = AsyncExa(api_key="test-api-key")
    response = httpx.Response(
        400,
        content=b"beta header missing",
        request=httpx.Request("POST", "https://api.exa.ai/agent/runs"),
    )
    client = MagicMock()
    client.send = AsyncMock(return_value=response)
    exa._client = client

    with pytest.raises(ValueError, match="beta header missing"):
        await exa.async_request(
            "/agent/runs",
            data={"query": "Find companies."},
            headers={"Accept": "text/event-stream"},
        )

    assert response.is_closed


@pytest.mark.asyncio
async def test_async_poll_until_finished_returns_terminal_run(monkeypatch):
    client = MagicMock()
    client.async_request = AsyncMock(
        side_effect=[
            {**_make_run(), "status": "running"},
            {**_make_run(), "status": "completed"},
        ]
    )
    sleep = AsyncMock()
    monkeypatch.setattr("exa_py.agent.async_client.asyncio.sleep", sleep)
    run = AsyncBetaClient(client).agent.runs

    result = await run.poll_until_finished(
        "agent_run_123", betas=AGENT_BETAS, poll_interval=5, timeout_ms=1000
    )

    assert result.status == "completed"
    sleep.assert_awaited_once_with(0.005)


@pytest.mark.asyncio
async def test_async_create_and_wait_creates_then_polls():
    client = MagicMock()
    client.async_request = AsyncMock(
        side_effect=[
            {**_make_run(), "status": "running"},
            {**_make_run(), "status": "completed"},
        ]
    )
    run = AsyncAgentNamespace(client).runs

    result = await run.create_and_wait(
        query="Find companies.",
        output_schema={"type": "object"},
        poll_interval=5,
        timeout_ms=600000,
    )

    assert result.status == "completed"
    assert client.async_request.call_args_list[0].args == ("/agent/runs",)
    assert client.async_request.call_args_list[0].kwargs["data"] == {
        "query": "Find companies.",
        "outputSchema": {"type": "object"},
    }
    assert client.async_request.call_args_list[1].args == (
        "/agent/runs/agent_run_123",
    )


@pytest.mark.asyncio
async def test_async_create_and_wait_polls_every_second_for_two_minutes_by_default(monkeypatch):
    client = MagicMock()
    client.async_request = AsyncMock(
        return_value={**_make_run(), "status": "running"}
    )
    times = iter([0.0, 118.0, 120.0])
    clock = SimpleNamespace(
        get_event_loop=lambda: SimpleNamespace(time=lambda: next(times)),
        sleep=AsyncMock(),
    )
    monkeypatch.setattr("exa_py.agent.async_client.asyncio", clock)
    run = AsyncAgentNamespace(client).runs

    with pytest.raises(TimeoutError, match="within 120000ms"):
        await run.create_and_wait(query="Find companies.")

    clock.sleep.assert_awaited_once_with(1.0)


@pytest.mark.asyncio
async def test_async_create_and_wait_raises_for_failed_run():
    client = MagicMock()
    client.async_request = AsyncMock(
        side_effect=[
            {**_make_run(), "status": "running"},
            {
                **_make_run(),
                "status": "failed",
                "error": {"message": "Could not produce a final answer."},
            },
        ]
    )
    run = AsyncAgentNamespace(client).runs

    with pytest.raises(AgentRunFailedError) as exc_info:
        await run.create_and_wait(
            query="Find companies.",
            poll_interval=5,
            timeout_ms=600000,
        )

    assert str(exc_info.value) == "Could not produce a final answer."
    assert exc_info.value.run.status == "failed"


def _browsed_run() -> dict:
    run = _make_run()
    run["costDollars"]["browse"] = 0.0087
    return run


def test_create_agent_run_sends_browse_without_beta_header(run_client, mock_client):
    mock_client.request.side_effect = [
        _make_run(),
        {**_make_run(), "status": "running"},
        _browsed_run(),
    ]

    unbrowsed = run_client.create(
        query="Inspect pricing page without browser.", effort="auto", browse=False
    )
    browsed = run_client.create_and_wait(
        query="Inspect pricing page.", effort="ultra", browse=True, poll_interval=5
    )

    assert [
        (call.args, call.kwargs["method"], call.kwargs["data"], call.kwargs["headers"])
        for call in mock_client.request.call_args_list
    ] == [
        (
            ("/agent/runs",),
            "POST",
            {"query": "Inspect pricing page without browser.", "effort": "auto", "browse": False},
            {},
        ),
        (
            ("/agent/runs",),
            "POST",
            {"query": "Inspect pricing page.", "effort": "ultra", "browse": True},
            {},
        ),
        (("/agent/runs/agent_run_123",), "GET", None, {}),
    ]
    assert unbrowsed.cost_dollars is not None
    assert unbrowsed.cost_dollars.browse is None
    assert browsed.cost_dollars is not None
    assert browsed.cost_dollars.browse == 0.0087


@pytest.mark.asyncio
async def test_async_create_agent_run_sends_browse_without_beta_header():
    client = MagicMock()
    client.async_request = AsyncMock(
        side_effect=[
            _make_run(),
            {**_make_run(), "status": "running"},
            _browsed_run(),
        ]
    )
    runs = AsyncAgentNamespace(client).runs

    unbrowsed = await runs.create(
        query="Inspect pricing page without browser.", effort="auto", browse=False
    )
    browsed = await runs.create_and_wait(
        query="Inspect pricing page.", effort="ultra", browse=True, poll_interval=5
    )

    assert [
        (call.args, call.kwargs["method"], call.kwargs["data"], call.kwargs["headers"])
        for call in client.async_request.call_args_list
    ] == [
        (
            ("/agent/runs",),
            "POST",
            {"query": "Inspect pricing page without browser.", "effort": "auto", "browse": False},
            {},
        ),
        (
            ("/agent/runs",),
            "POST",
            {"query": "Inspect pricing page.", "effort": "ultra", "browse": True},
            {},
        ),
        (("/agent/runs/agent_run_123",), "GET", None, {}),
    ]
    assert unbrowsed.cost_dollars is not None
    assert unbrowsed.cost_dollars.browse is None
    assert browsed.cost_dollars is not None
    assert browsed.cost_dollars.browse == 0.0087
