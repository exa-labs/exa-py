"""URL monitors on the Monitors API: requests sent and responses parsed by type, sync and async."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, Dict, Iterator, List, Union
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError
from typing_extensions import assert_type

from exa_py.monitors import (
    AnyMonitor,
    AsyncSearchMonitorsClient,
    CreateSearchMonitorParams,
    CreateSearchMonitorResponse,
    CreateUrlMonitorParams,
    CreateUrlMonitorResponse,
    ListMonitorsResponse,
    ListSearchMonitorsResponse,
    ListUrlMonitorsResponse,
    SearchMonitor,
    SearchMonitorRun,
    SearchMonitorsClient,
    UnknownCreateMonitorResponse,
    UnknownMonitor,
    UnknownMonitorRun,
    UnknownUrlChangePage,
    UpdateSearchMonitorParams,
    UpdateUrlMonitorParams,
    UrlChangeOutput,
    UrlChangePageChanged,
    UrlChangePageError,
    UrlChangePageUnchanged,
    UrlMonitor,
    UrlMonitorRun,
)

WEBHOOK = {"url": "https://example.com/hook"}
CREATED = "2026-01-01T00:00:00Z"


def _search_monitor(**overrides: Any) -> Dict[str, Any]:
    monitor = {
        "id": "mon_search",
        "type": "search",
        "name": None,
        "status": "active",
        "search": {"query": "AI funding rounds"},
        "trigger": {"type": "interval", "period": "1d"},
        "outputSchema": None,
        "metadata": None,
        "webhook": WEBHOOK,
        "nextRunAt": None,
        "createdAt": CREATED,
        "updatedAt": CREATED,
    }
    monitor.update(overrides)
    return monitor


def _url_monitor(**overrides: Any) -> Dict[str, Any]:
    monitor = {
        "id": "mon_url",
        "type": "url",
        "name": "Pricing page",
        "status": "active",
        "url": "https://example.com/pricing",
        "trigger": {"type": "interval", "period": "1h"},
        "metadata": None,
        "webhook": WEBHOOK,
        "nextRunAt": "2026-01-01T01:00:00Z",
        "createdAt": CREATED,
        "updatedAt": CREATED,
    }
    monitor.update(overrides)
    return monitor


def _run(**overrides: Any) -> Dict[str, Any]:
    run = {
        "id": "run_1",
        "monitorId": "mon_url",
        "status": "completed",
        "output": None,
        "failReason": None,
        "startedAt": CREATED,
        "completedAt": CREATED,
        "failedAt": None,
        "cancelledAt": None,
        "durationMs": 1200,
        "createdAt": CREATED,
        "updatedAt": CREATED,
    }
    run.update(overrides)
    return run


def _page(**overrides: Any) -> Dict[str, Any]:
    page = {
        "url": "https://example.com/pricing",
        "statusCode": 200,
        "fetchedAt": "2026-01-02T00:00:00Z",
        "previousFetchedAt": "2026-01-01T00:00:00Z",
    }
    page.update(overrides)
    return page


@pytest.fixture(params=["sync", "async"])
def monitors(request: pytest.FixtureRequest) -> SimpleNamespace:
    """The sync or async monitors client over a stub transport, with ``call`` awaiting either."""
    transport = MagicMock()
    if request.param == "sync":
        client: Any = SearchMonitorsClient(transport)
        reply = transport.request

        async def call(method: Any, *args: Any, **kwargs: Any) -> Any:
            return method(*args, **kwargs)

    else:
        transport.async_request = AsyncMock()
        client = AsyncSearchMonitorsClient(transport)
        reply = transport.async_request

        async def call(method: Any, *args: Any, **kwargs: Any) -> Any:
            return await method(*args, **kwargs)

    return SimpleNamespace(client=client, reply=reply, call=call)


async def _collect(iterator: Any) -> list:
    if hasattr(iterator, "__aiter__"):
        return [item async for item in iterator]
    return list(iterator)


class TestCreate:
    @pytest.mark.parametrize(
        ("params", "body"),
        [
            (
                CreateUrlMonitorParams(url="https://example.com/pricing", webhook=WEBHOOK),
                {"type": "url", "url": "https://example.com/pricing", "webhook": WEBHOOK},
            ),
            (
                CreateUrlMonitorParams(
                    urls=["https://example.com/a", "https://example.com/b"],
                    instructions="Only report price changes",
                    output_schema={"type": "text"},
                    trigger={"type": "interval", "period": "1d"},
                    name="Pricing",
                    metadata={"team": "growth"},
                    webhook=WEBHOOK,
                ),
                {
                    "type": "url",
                    "name": "Pricing",
                    "urls": ["https://example.com/a", "https://example.com/b"],
                    "instructions": "Only report price changes",
                    "trigger": {"type": "interval", "period": "1d"},
                    "outputSchema": {"type": "text"},
                    "metadata": {"team": "growth"},
                    "webhook": WEBHOOK,
                },
            ),
            (
                {"type": "url", "url": "https://example.com/pricing", "webhook": WEBHOOK},
                {"type": "url", "url": "https://example.com/pricing", "webhook": WEBHOOK},
            ),
        ],
        ids=["model-url", "model-urls", "dict"],
    )
    async def test_url_monitor_body_is_sent_and_the_response_is_a_url_monitor(self, monitors, params, body):
        monitors.reply.return_value = _url_monitor(webhookSecret="whsec_1")

        created = await monitors.call(monitors.client.create, params)

        assert monitors.reply.call_args.args == ("/monitors",)
        assert monitors.reply.call_args.kwargs["method"] == "POST"
        assert monitors.reply.call_args.kwargs["data"] == body
        assert isinstance(created, CreateUrlMonitorResponse)
        assert (created.type, created.url, created.webhook_secret) == ("url", "https://example.com/pricing", "whsec_1")

    @pytest.mark.parametrize("response_type", [{"type": "search"}, {}], ids=["typed", "untyped"])
    async def test_search_monitor_response_stays_a_search_monitor(self, monitors, response_type):
        response = _search_monitor(webhookSecret="whsec_2")
        response.pop("type")
        monitors.reply.return_value = {**response, **response_type}

        created = await monitors.call(
            monitors.client.create,
            CreateSearchMonitorParams(search={"query": "AI funding rounds"}, webhook=WEBHOOK),
        )

        assert "type" not in monitors.reply.call_args.kwargs["data"]
        assert isinstance(created, CreateSearchMonitorResponse)
        assert (created.type, created.search.query, created.webhook_secret) == (
            "search",
            "AI funding rounds",
            "whsec_2",
        )

    async def test_unknown_monitor_type_is_kept_with_its_fields(self, monitors):
        monitors.reply.return_value = {
            **_url_monitor(type="agent", webhookSecret="whsec_3"),
            "agent": {"goal": "watch"},
        }

        created = await monitors.call(monitors.client.create, {"type": "agent"})

        assert isinstance(created, UnknownCreateMonitorResponse)
        assert (created.type, created.webhook_secret) == ("agent", "whsec_3")
        assert created.model_extra is not None
        assert created.model_extra["agent"] == {"goal": "watch"}


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({}, "exactly one of url or urls"),
        ({"url": "https://example.com/a", "urls": ["https://example.com/b"]}, "exactly one of url or urls"),
    ],
    ids=["neither", "both"],
)
def test_create_url_monitor_params_need_exactly_one_target(kwargs, message):
    with pytest.raises(ValidationError, match=message):
        CreateUrlMonitorParams(webhook=WEBHOOK, **kwargs)


def test_update_url_monitor_params_refuse_both_targets():
    with pytest.raises(ValidationError, match="url or urls, not both"):
        UpdateUrlMonitorParams(url="https://example.com/a", urls=["https://example.com/b"])


@pytest.mark.parametrize(
    ("payload", "model", "type_"),
    [
        (_url_monitor(), UrlMonitor, "url"),
        (_url_monitor(url=None, urls=["https://example.com/a", "https://example.com/b"]), UrlMonitor, "url"),
        (_search_monitor(), SearchMonitor, "search"),
        ({k: v for k, v in _search_monitor().items() if k != "type"}, SearchMonitor, "search"),
        ({**_url_monitor(type="agent"), "goal": "watch"}, UnknownMonitor, "agent"),
        ({k: v for k, v in _url_monitor().items() if k != "webhook"}, UrlMonitor, "url"),
    ],
    ids=["url", "urls", "search", "untyped-is-search", "unknown-type", "url-missing-webhook"],
)
async def test_get_parses_each_monitor_type(monitors, payload, model, type_):
    monitors.reply.return_value = payload

    monitor = await monitors.call(monitors.client.get, "mon_1")

    assert monitors.reply.call_args.args == ("/monitors/mon_1",)
    assert type(monitor) is model
    assert monitor.type == type_
    assert monitor.id == payload["id"]


async def test_url_monitor_keeps_its_targets_and_instructions(monitors):
    monitors.reply.return_value = _url_monitor(
        url=None, urls=["https://example.com/a", "https://example.com/b"], instructions="Prices only"
    )

    monitor = await monitors.call(monitors.client.get, "mon_url")

    assert (monitor.url, monitor.urls, monitor.instructions) == (
        None,
        ["https://example.com/a", "https://example.com/b"],
        "Prices only",
    )


@pytest.mark.parametrize(
    ("dump_kwargs", "body"),
    [
        ({"exclude": {"trigger"}}, {"name": "Renamed", "metadata": None}),
        ({"exclude": {"trigger": True}}, {"name": "Renamed", "metadata": None}),
        ({"exclude": {"trigger": ...}}, {"name": "Renamed", "metadata": None}),
        ({"include": {"name", "trigger"}}, {"name": "Renamed", "trigger": None}),
    ],
    ids=["exclude-set", "exclude-dict", "exclude-ellipsis", "include"],
)
def test_update_url_monitor_params_clears_honor_include_and_exclude(dump_kwargs, body):
    params = UpdateUrlMonitorParams(name="Renamed", trigger=None, metadata=None)

    assert params.model_dump(by_alias=True, exclude_none=True, **dump_kwargs) == body


class TestUpdateAndDelete:
    @pytest.mark.parametrize(
        ("params", "body"),
        [
            (UpdateUrlMonitorParams(url="https://example.com/new"), {"url": "https://example.com/new"}),
            (
                UpdateUrlMonitorParams(urls=["https://example.com/a"], instructions="Prices only"),
                {"urls": ["https://example.com/a"], "instructions": "Prices only"},
            ),
            (UpdateUrlMonitorParams(instructions=None), {"instructions": None}),
            (
                UpdateUrlMonitorParams(name="Manual checks", trigger=None),
                {"name": "Manual checks", "trigger": None},
            ),
            (
                UpdateUrlMonitorParams(name=None, output_schema=None, metadata=None),
                {"outputSchema": None, "metadata": None},
            ),
            (
                UpdateUrlMonitorParams(webhook={"events": ["monitor.run.completed"]}),
                {"webhook": {"events": ["monitor.run.completed"]}},
            ),
            (UpdateUrlMonitorParams(name="Renamed", status="paused"), {"name": "Renamed", "status": "paused"}),
            ({"instructions": None}, {"instructions": None}),
            (UpdateSearchMonitorParams(name=None, status="paused"), {"status": "paused"}),
        ],
        ids=[
            "url",
            "urls-and-instructions",
            "clear-instructions",
            "clear-trigger",
            "clear-output-schema-metadata-not-name",
            "webhook-events-only",
            "no-instructions",
            "dict",
            "search-params",
        ],
    )
    async def test_update_sends_only_the_fields_set(self, monitors, params, body):
        monitors.reply.return_value = _url_monitor()

        updated = await monitors.call(monitors.client.update, "mon_url", params)

        assert monitors.reply.call_args.args == ("/monitors/mon_url",)
        assert monitors.reply.call_args.kwargs["method"] == "PATCH"
        assert monitors.reply.call_args.kwargs["data"] == body
        assert isinstance(updated, UrlMonitor)

    @pytest.mark.parametrize(
        ("payload", "model"), [(_url_monitor(), UrlMonitor), (_search_monitor(), SearchMonitor)], ids=["url", "search"]
    )
    async def test_delete_returns_the_monitor_of_its_type(self, monitors, payload, model):
        monitors.reply.return_value = payload

        deleted = await monitors.call(monitors.client.delete, "mon_1")

        assert monitors.reply.call_args.kwargs["method"] == "DELETE"
        assert type(deleted) is model


class TestList:
    @pytest.mark.parametrize(
        ("kwargs", "params"),
        [
            ({"type": "url"}, {"type": "url"}),
            ({"type": "all", "status": "active", "limit": 5}, {"type": "all", "status": "active", "limit": "5"}),
            ({}, {}),
        ],
        ids=["url", "all-with-filters", "omitted"],
    )
    async def test_list_sends_the_type_filter(self, monitors, kwargs, params):
        monitors.reply.return_value = {"data": [], "hasMore": False, "nextCursor": None}

        await monitors.call(monitors.client.list, **kwargs)

        assert monitors.reply.call_args.kwargs["params"] == params

    @pytest.mark.parametrize(
        ("kwargs", "response_model", "item_model"),
        [
            ({}, ListSearchMonitorsResponse, SearchMonitor),
            ({"type": "search"}, ListSearchMonitorsResponse, SearchMonitor),
            ({"type": "url"}, ListUrlMonitorsResponse, UrlMonitor),
        ],
        ids=["omitted", "search", "url"],
    )
    async def test_list_of_one_type_parses_that_type(self, monitors, kwargs, response_model, item_model):
        item = _url_monitor() if item_model is UrlMonitor else _search_monitor()
        monitors.reply.return_value = {"data": [item], "hasMore": False, "nextCursor": None}

        listed = await monitors.call(monitors.client.list, **kwargs)

        assert type(listed) is response_model
        assert [type(m) for m in listed.data] == [item_model]

    @pytest.mark.parametrize(
        ("extra_query", "response_model", "item_model"),
        [
            ({"type": "url"}, ListUrlMonitorsResponse, UrlMonitor),
            ({"type": "all"}, ListMonitorsResponse, UrlMonitor),
            ({"limit": "5"}, ListSearchMonitorsResponse, SearchMonitor),
        ],
        ids=["url", "all", "no-type"],
    )
    async def test_list_parses_the_type_extra_query_sends(self, monitors, extra_query, response_model, item_model):
        item = _url_monitor() if item_model is UrlMonitor else _search_monitor()
        monitors.reply.return_value = {"data": [item], "hasMore": False, "nextCursor": None}

        listed = await monitors.call(monitors.client.list, extra_query=extra_query)
        iterated = await _collect(monitors.client.list_all(extra_query=extra_query))

        assert type(listed) is response_model
        assert [type(m) for m in listed.data] == [type(m) for m in iterated] == [item_model]

    async def test_list_parses_each_monitor_by_type(self, monitors):
        untyped = _search_monitor(id="mon_untyped")
        untyped.pop("type")
        monitors.reply.return_value = {
            "data": [_search_monitor(), _url_monitor(), untyped, _url_monitor(id="mon_agent", type="agent")],
            "hasMore": False,
            "nextCursor": None,
        }

        listed = await monitors.call(monitors.client.list, type="all")

        assert type(listed) is ListMonitorsResponse
        assert [type(m) for m in listed.data] == [SearchMonitor, UrlMonitor, SearchMonitor, UnknownMonitor]

    async def test_list_all_sends_the_type_filter_with_every_page(self, monitors):
        monitors.reply.side_effect = [
            {"data": [_url_monitor(id="mon_1")], "hasMore": True, "nextCursor": "cursor_1"},
            {"data": [_url_monitor(id="mon_2")], "hasMore": False, "nextCursor": None},
        ]

        listed = await _collect(monitors.client.list_all(type="url"))

        assert [m.id for m in listed] == ["mon_1", "mon_2"]
        assert [c.kwargs["params"] for c in monitors.reply.call_args_list] == [
            {"type": "url"},
            {"cursor": "cursor_1", "type": "url"},
        ]

    async def test_get_all_sends_the_type_filter(self, monitors):
        monitors.reply.return_value = {"data": [_url_monitor()], "hasMore": False, "nextCursor": None}

        listed = await monitors.call(monitors.client.get_all, type="url")

        assert [type(m) for m in listed] == [UrlMonitor]
        assert monitors.reply.call_args.kwargs["params"] == {"type": "url"}

    @pytest.mark.parametrize(
        ("kwargs", "params"),
        [
            ({"name": "funding"}, {"name": "funding"}),
            ({"metadata": {"team": "growth"}}, {"metadata[team]": "growth"}),
            (
                {"metadata": {"team": "growth", "env": "prod"}},
                {"metadata[team]": "growth", "metadata[env]": "prod"},
            ),
            (
                {
                    "name": "funding",
                    "metadata": {"team": "growth"},
                    "status": "active",
                    "type": "all",
                    "limit": 5,
                    "cursor": "c_1",
                },
                {
                    "name": "funding",
                    "metadata[team]": "growth",
                    "status": "active",
                    "type": "all",
                    "limit": "5",
                    "cursor": "c_1",
                },
            ),
            ({"name": None, "metadata": None}, {}),
            ({"metadata": {}}, {}),
            (
                {"name": "foo & bar", "metadata": {"a b": "c=d&e"}},
                {"name": "foo & bar", "metadata[a b]": "c=d&e"},
            ),
        ],
        ids=[
            "name",
            "metadata-one-key",
            "metadata-multiple-keys",
            "combined-filters",
            "none-filters",
            "empty-metadata",
            "special-characters",
        ],
    )
    async def test_list_sends_name_and_metadata_filters(self, monitors, kwargs, params):
        monitors.reply.return_value = {"data": [], "hasMore": False, "nextCursor": None}

        await monitors.call(monitors.client.list, **kwargs)

        assert monitors.reply.call_args.kwargs["params"] == params

    async def test_list_all_sends_name_and_metadata_with_every_page(self, monitors):
        monitors.reply.side_effect = [
            {"data": [_search_monitor(id="mon_1")], "hasMore": True, "nextCursor": "cursor_1"},
            {"data": [_search_monitor(id="mon_2")], "hasMore": False, "nextCursor": None},
        ]

        listed = await _collect(
            monitors.client.list_all(name="funding", metadata={"team": "growth", "env": "prod"})
        )

        assert [m.id for m in listed] == ["mon_1", "mon_2"]
        assert [c.kwargs["params"] for c in monitors.reply.call_args_list] == [
            {"name": "funding", "metadata[team]": "growth", "metadata[env]": "prod"},
            {
                "cursor": "cursor_1",
                "name": "funding",
                "metadata[team]": "growth",
                "metadata[env]": "prod",
            },
        ]

    async def test_get_all_sends_name_and_metadata_filters(self, monitors):
        monitors.reply.side_effect = [
            {"data": [_search_monitor(id="mon_1")], "hasMore": True, "nextCursor": "cursor_1"},
            {"data": [_search_monitor(id="mon_2")], "hasMore": False, "nextCursor": None},
        ]

        listed = await monitors.call(
            monitors.client.get_all,
            name="funding",
            metadata={"team": "growth"},
            status="active",
            limit=10,
        )

        assert [m.id for m in listed] == ["mon_1", "mon_2"]
        assert [c.kwargs["params"] for c in monitors.reply.call_args_list] == [
            {"name": "funding", "metadata[team]": "growth", "status": "active", "limit": "10"},
            {
                "cursor": "cursor_1",
                "name": "funding",
                "metadata[team]": "growth",
                "status": "active",
                "limit": "10",
            },
        ]

    async def test_list_all_and_get_all_omit_none_and_empty_metadata(self, monitors):
        monitors.reply.return_value = {"data": [], "hasMore": False, "nextCursor": None}

        await _collect(monitors.client.list_all(name=None, metadata=None))
        await monitors.call(monitors.client.get_all, metadata={})

        assert [c.kwargs["params"] for c in monitors.reply.call_args_list] == [{}, {}]


def test_list_return_types_follow_the_type_filter():
    """Checked by the type checker: a search-only listing keeps its search-only types."""
    transport = MagicMock()
    transport.request.return_value = {"data": [], "hasMore": False, "nextCursor": None}
    client = SearchMonitorsClient(transport)

    assert_type(client.list(), ListSearchMonitorsResponse)
    assert_type(client.list(type="search"), ListSearchMonitorsResponse)
    assert_type(client.list(type="url"), ListUrlMonitorsResponse)
    assert_type(client.list(type="all"), ListMonitorsResponse)
    dynamic_type: str = "url"
    assert_type(
        client.list(type=dynamic_type),
        Union[ListSearchMonitorsResponse, ListUrlMonitorsResponse, ListMonitorsResponse],
    )
    assert_type(client.get_all(), List[SearchMonitor])
    assert_type(client.get_all(type="url"), List[UrlMonitor])
    assert_type(client.get_all(type="all"), List[AnyMonitor])
    assert_type(client.list_all(type="url"), Iterator[UrlMonitor])


class TestRuns:
    @pytest.mark.parametrize(
        ("kwargs", "params"),
        [
            ({}, {}),
            ({"limit": 50, "cursor": "c_1", "has_change": True}, {"limit": "50", "cursor": "c_1", "hasChange": "true"}),
            ({"has_change": False}, {"hasChange": "false"}),
        ],
        ids=["omitted", "all", "unchanged-only"],
    )
    async def test_get_sends_result_paging_and_filter(self, monitors, kwargs, params):
        monitors.reply.return_value = _run(type="url")

        await monitors.call(monitors.client.runs.get, "mon_url", "run_1", **kwargs)

        assert monitors.reply.call_args.args == ("/monitors/mon_url/runs/run_1",)
        assert monitors.reply.call_args.kwargs["params"] == params

    async def test_get_parses_each_url_change_page(self, monitors):
        monitors.reply.return_value = _run(
            type="url",
            output={
                "results": [
                    _page(hasChange=True, content="The Pro plan now costs $30.", diff="-$25\n+$30"),
                    _page(hasChange=True, content={"price": 30}, diff="-$25\n+$30"),
                    _page(hasChange=False, previousFetchedAt=None),
                    _page(hasChange=False),
                    _page(hasChange=False, statusCode=None, fetchedAt=None, error={"tag": "FETCH_FAILED"}),
                ],
                "hasMore": True,
                "nextCursor": "c_2",
            },
        )

        run = await monitors.call(monitors.client.runs.get, "mon_url", "run_1")

        assert isinstance(run, UrlMonitorRun)
        assert isinstance(run.output, UrlChangeOutput)
        assert (run.output.has_more, run.output.next_cursor) == (True, "c_2")
        changed_text, changed_json, baseline, unchanged, errored = run.output.results
        assert isinstance(changed_text, UrlChangePageChanged)
        assert (changed_text.content, changed_text.diff) == ("The Pro plan now costs $30.", "-$25\n+$30")
        assert isinstance(changed_json, UrlChangePageChanged)
        assert changed_json.content == {"price": 30}
        assert isinstance(baseline, UrlChangePageUnchanged)
        assert (baseline.previous_fetched_at, baseline.error) == (None, None)
        assert isinstance(unchanged, UrlChangePageUnchanged)
        assert (unchanged.status_code, unchanged.fetched_at) == (200, "2026-01-02T00:00:00Z")
        assert isinstance(errored, UrlChangePageUnchanged)
        assert errored.error == UrlChangePageError(tag="FETCH_FAILED")
        assert (errored.status_code, errored.fetched_at) == (None, None)

    async def test_page_without_has_change_reads_it_as_none(self, monitors):
        monitors.reply.return_value = _run(type="url", output={"results": [{"url": "https://example.com/a"}]})

        run = await monitors.call(monitors.client.runs.get, "mon_url", "run_1")

        (page,) = run.output.results
        assert isinstance(page, UnknownUrlChangePage)
        assert page.has_change is None

    async def test_output_defaults_paging_fields_and_keeps_an_unrecognized_page(self, monitors):
        monitors.reply.return_value = _run(
            type="url", output={"results": [{"url": "https://example.com/a", "snapshot": "x"}]}
        )

        run = await monitors.call(monitors.client.runs.get, "mon_url", "run_1")

        assert (run.output.has_more, run.output.next_cursor) == (False, None)
        (page,) = run.output.results
        assert isinstance(page, UnknownUrlChangePage)
        assert page.url == "https://example.com/a"
        assert page.model_extra == {"snapshot": "x"}

    @pytest.mark.parametrize(
        ("overrides", "model", "type_"),
        [
            ({"type": "url"}, UrlMonitorRun, "url"),
            ({"type": "search"}, SearchMonitorRun, "search"),
            ({}, SearchMonitorRun, "search"),
            ({"type": "agent", "output": {"steps": 3}}, UnknownMonitorRun, "agent"),
        ],
        ids=["url", "search", "untyped-is-search", "unknown-type"],
    )
    async def test_get_parses_each_run_type(self, monitors, overrides, model, type_):
        monitors.reply.return_value = _run(**overrides)

        run = await monitors.call(monitors.client.runs.get, "mon_1", "run_1")

        assert type(run) is model
        assert run.type == type_

    async def test_list_and_list_all_parse_each_run_by_type(self, monitors):
        page = {"data": [_run(type="url"), _run(id="run_2")], "hasMore": False, "nextCursor": None}
        monitors.reply.return_value = page

        listed = await monitors.call(monitors.client.runs.list, "mon_1")
        iterated = await _collect(monitors.client.runs.list_all("mon_1"))
        collected = await monitors.call(monitors.client.runs.get_all, "mon_1")

        for runs in (listed.data, iterated, collected):
            assert [type(r) for r in runs] == [UrlMonitorRun, SearchMonitorRun]
