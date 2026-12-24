"""Synchronous Monitors API client."""

from __future__ import annotations

from typing import Any, Dict, Iterator, List, Literal, Optional, Union, overload
from typing_extensions import Unpack

from .._response import parse_response
from .base import (
    AnyListMonitorsResponse,
    SearchMonitorsBaseClient,
    _get_run_params,
    _list_monitors_params,
    _listed_type,
    _parse_create_monitor_response,
    _parse_monitor,
    _parse_monitor_list,
    _parse_monitor_run,
)
from .types import (
    AnyCreateMonitorResponse,
    AnyMonitor,
    AnyMonitorRun,
    CreateSearchMonitorParams,
    CreateSearchMonitorResponse,
    CreateUrlMonitorParams,
    CreateUrlMonitorResponse,
    ListMonitorsResponse,
    ListSearchMonitorRunsResponse,
    ListSearchMonitorsResponse,
    ListUrlMonitorsResponse,
    MonitorTypeFilter,
    SearchMonitorStatus,
    TriggerSearchMonitorResponse,
    UpdateSearchMonitorParams,
    UpdateUrlMonitorParams,
    UrlMonitor,
)

# Re-exported: code written against earlier releases imports these from this module.
from .types import SearchMonitor, SearchMonitorRun  # noqa: F401
from ..request_options import ExtraRequestOptions, options_for_next_page, paginate  # options_for_next_page: kept importable from here


class SearchMonitorRunsClient(SearchMonitorsBaseClient):
    """Synchronous client for reading monitor runs."""

    def list(
        self,
        monitor_id: str,
        *,
        cursor: Optional[str] = None,
        limit: Optional[int] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> ListSearchMonitorRunsResponse:
        """List the runs of a monitor, newest first.

        Args:
            monitor_id: The ID of the monitor.
            cursor: Pagination cursor from a previous response.
            limit: Maximum number of results to return.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            Runs with pagination info. Each run is a ``SearchMonitorRun`` or ``UrlMonitorRun``,
            told apart by ``type``.

        Examples:
            from exa_py import Exa
            import os

            exa = Exa(os.environ["EXA_API_KEY"])

            runs = exa.monitors.runs.list("sm_123", limit=10)
            print(runs.data[0].status if runs.data else "no runs yet")
        """
        params = self.build_pagination_params(cursor, limit)
        response = self.request(
            f"/{monitor_id}/runs", method="GET", params=params,
            **extra,
        )
        return parse_response(ListSearchMonitorRunsResponse, response)

    def get(
        self,
        monitor_id: str,
        run_id: str,
        *,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        has_change: Optional[bool] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> AnyMonitorRun:
        """Get a monitor run.

        A URL monitor run's output lists one result per page. ``limit``, ``cursor`` and
        ``has_change`` page through and filter those results. Search monitor runs ignore them.

        Args:
            monitor_id: The ID of the monitor.
            run_id: The ID of the run.
            limit: Maximum number of URL monitor results to return, 1 to 100. The API default is 25.
            cursor: The ``output.next_cursor`` of the same run, read with the same ``has_change``.
            has_change: True for changed pages only, False for unchanged and errored pages.
                Omit for all pages.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            A ``SearchMonitorRun`` or a ``UrlMonitorRun``, told apart by ``type``.

        Examples:
            from exa_py import Exa
            import os

            exa = Exa(os.environ["EXA_API_KEY"])

            run = exa.monitors.runs.get("sm_123", "run_456")
            print(run.status)

            from exa_py.monitors import UrlChangePageChanged, UrlMonitorRun

            changed = exa.monitors.runs.get("sm_123", "run_456", has_change=True, limit=50)
            if isinstance(changed, UrlMonitorRun) and changed.output is not None:
                for page in changed.output.results:
                    if isinstance(page, UrlChangePageChanged):
                        print(page.url, page.diff)
        """
        response = self.request(
            f"/{monitor_id}/runs/{run_id}", method="GET",
            params=_get_run_params(cursor, limit, has_change),
            **extra,
        )
        return _parse_monitor_run(response)

    def list_all(self, monitor_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None, **extra: Unpack[ExtraRequestOptions]) -> Iterator[AnyMonitorRun]:
        """Iterate through all runs for a monitor, handling pagination automatically.

        Args:
            monitor_id: The ID of the Search Monitor.
            cursor: Cursor of the page to start from.
            limit: Maximum number of results to return per page.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Yields:
            Each run, a ``SearchMonitorRun`` or a ``UrlMonitorRun``.
        """
        yield from paginate(
            lambda cursor, extra: self.list(monitor_id, cursor=cursor, limit=limit, **extra),
            extra,
            cursor,
        )

    def get_all(self, monitor_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None, **extra: Unpack[ExtraRequestOptions]) -> List[AnyMonitorRun]:
        """Collect all runs for a monitor into a list.

        Args:
            monitor_id: The ID of the Search Monitor.
            cursor: Cursor of the page to start from.
            limit: Maximum number of results to return per page.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            All runs of the monitor.
        """
        return list(self.list_all(monitor_id, limit=limit, cursor=cursor, **extra))


class SearchMonitorsClient(SearchMonitorsBaseClient):
    """Synchronous client for managing search monitors and URL monitors."""

    runs: SearchMonitorRunsClient

    def __init__(self, client: Any):
        super().__init__(client)
        self.runs = SearchMonitorRunsClient(client)

    @overload
    def create(
        self, params: CreateUrlMonitorParams,
        **extra: Unpack[ExtraRequestOptions],
    ) -> CreateUrlMonitorResponse: ...

    @overload
    def create(
        self, params: CreateSearchMonitorParams,
        **extra: Unpack[ExtraRequestOptions],
    ) -> CreateSearchMonitorResponse: ...

    @overload
    def create(
        self, params: Dict[str, Any],
        **extra: Unpack[ExtraRequestOptions],
    ) -> AnyCreateMonitorResponse: ...

    def create(
        self, params: Union[Dict[str, Any], CreateSearchMonitorParams, CreateUrlMonitorParams],
        **extra: Unpack[ExtraRequestOptions],
    ) -> AnyCreateMonitorResponse:
        """Create a search monitor or a URL monitor.

        A search monitor runs a search on a schedule and sends new results to the webhook.
        A URL monitor (``"type": "url"``) checks ``url`` or ``urls`` on a schedule and sends
        the pages that changed.

        Args:
            params: The monitor creation parameters. A ``CreateSearchMonitorParams``,
                a ``CreateUrlMonitorParams``, or a dict of API fields.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            A ``CreateSearchMonitorResponse`` or a ``CreateUrlMonitorResponse``. Store its
            ``webhook_secret``, which is returned only once.

        Examples:
            from exa_py import Exa
            import os

            exa = Exa(os.environ["EXA_API_KEY"])

            monitor = exa.monitors.create(
                {
                    "name": "AI startup funding monitor",
                    "search": {
                        "query": "New AI startup funding rounds",
                        "numResults": 5,
                    },
                    "trigger": {
                        "type": "interval",
                        "period": "1h",
                    },
                    "webhook": {
                        "url": "https://example.com/webhooks/search-monitors",
                        "events": ["monitor.run.completed"],
                    },
                }
            )

            print(monitor.id)

            url_monitor = exa.monitors.create(
                {
                    "type": "url",
                    "urls": ["https://example.com/pricing", "https://example.com/changelog"],
                    "instructions": "Only report price changes",
                    "trigger": {"type": "interval", "period": "1d"},
                    "webhook": {"url": "https://example.com/webhooks/url-monitors"},
                }
            )

            print(url_monitor.webhook_secret)
        """
        data = params if isinstance(params, dict) else params.model_dump(by_alias=True, exclude_none=True)
        response = self.request("", method="POST", data=data, **extra)
        return _parse_create_monitor_response(response)

    def get(self, monitor_id: str, **extra: Unpack[ExtraRequestOptions]) -> AnyMonitor:
        """Get a monitor by ID.

        Args:
            monitor_id: The ID of the monitor.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            A ``SearchMonitor`` or a ``UrlMonitor``, told apart by ``type``.

        Examples:
            from exa_py import Exa
            import os

            exa = Exa(os.environ["EXA_API_KEY"])

            monitor = exa.monitors.get("sm_123")
            print(monitor.status)
        """
        response = self.request(f"/{monitor_id}", method="GET", **extra)
        return _parse_monitor(response)

    @overload
    def list(self, *, status: Optional[SearchMonitorStatus] = None, cursor: Optional[str] = None, limit: Optional[int] = None, type: Optional[Literal["search"]] = None, name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> ListSearchMonitorsResponse: ...

    @overload
    def list(self, *, status: Optional[SearchMonitorStatus] = None, cursor: Optional[str] = None, limit: Optional[int] = None, type: Literal["url"], name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> ListUrlMonitorsResponse: ...

    @overload
    def list(self, *, status: Optional[SearchMonitorStatus] = None, cursor: Optional[str] = None, limit: Optional[int] = None, type: Literal["all"], name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> ListMonitorsResponse: ...

    @overload
    def list(self, *, status: Optional[SearchMonitorStatus] = None, cursor: Optional[str] = None, limit: Optional[int] = None, type: MonitorTypeFilter, name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> AnyListMonitorsResponse: ...

    def list(
        self,
        *,
        status: Optional[SearchMonitorStatus] = None,
        cursor: Optional[str] = None,
        limit: Optional[int] = None,
        type: Optional[MonitorTypeFilter] = None,
        name: Optional[str] = None,
        metadata: Optional[Dict[str, str]] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> AnyListMonitorsResponse:
        """List monitors.

        Args:
            status: Filter by monitor status.
            cursor: Pagination cursor from a previous response.
            limit: Maximum number of results to return.
            type: Which monitors to list. ``"search"``, ``"url"``, or ``"all"`` for both.
                Defaults to search monitors.
            name: Filter by monitor name (case-insensitive substring match).
            metadata: Filter by metadata key-value pairs (exact match, AND semantics).
                Each pair is sent as ``metadata[key]=value``.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            Monitors with pagination info. A ``ListSearchMonitorsResponse`` by default or for
            ``"search"``, a ``ListUrlMonitorsResponse`` for ``"url"``, and a ``ListMonitorsResponse``
            whose items are told apart by ``type`` otherwise.

        Examples:
            from exa_py import Exa
            import os

            exa = Exa(os.environ["EXA_API_KEY"])

            monitors = exa.monitors.list(status="active", limit=20)
            print([monitor.name for monitor in monitors.data])

            url_monitors = exa.monitors.list(type="url")
            print([monitor.url or monitor.urls for monitor in url_monitors.data])

            named = exa.monitors.list(name="funding", metadata={"team": "growth"})
            print([monitor.id for monitor in named.data])
        """
        params = _list_monitors_params(cursor, limit, status, type, name, metadata)
        listed_type = _listed_type(type, extra)
        response = self.request("", method="GET", params=params, **extra)
        return _parse_monitor_list(listed_type, response)

    def update(
        self, monitor_id: str, params: Union[Dict[str, Any], UpdateSearchMonitorParams, UpdateUrlMonitorParams],
        **extra: Unpack[ExtraRequestOptions],
    ) -> AnyMonitor:
        """Update a monitor. A monitor's type cannot be changed.

        Args:
            monitor_id: The ID of the monitor.
            params: The fields to change. An ``UpdateSearchMonitorParams``, an ``UpdateUrlMonitorParams``,
                or a dict of API fields. For a URL monitor, ``url`` or ``urls`` replaces the
                checked pages, and ``instructions`` set to None clears the instructions.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            The updated monitor, a ``SearchMonitor`` or a ``UrlMonitor``.

        Examples:
            from exa_py import Exa
            import os

            exa = Exa(os.environ["EXA_API_KEY"])

            monitor = exa.monitors.update(
                "sm_123",
                {
                    "status": "paused",
                    "name": "Paused funding monitor",
                },
            )

            print(monitor.updated_at)

            exa.monitors.update("sm_456", {"instructions": None})
        """
        data = params if isinstance(params, dict) else params.model_dump(by_alias=True, exclude_none=True)
        response = self.request(f"/{monitor_id}", method="PATCH", data=data, **extra)
        return _parse_monitor(response)

    def delete(self, monitor_id: str, **extra: Unpack[ExtraRequestOptions]) -> AnyMonitor:
        """Delete a monitor. This cannot be undone.

        Args:
            monitor_id: The ID of the monitor.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            The deleted monitor, a ``SearchMonitor`` or a ``UrlMonitor``.

        Examples:
            from exa_py import Exa
            import os

            exa = Exa(os.environ["EXA_API_KEY"])

            deleted_monitor = exa.monitors.delete("sm_123")
            print(deleted_monitor.status)
        """
        response = self.request(f"/{monitor_id}", method="DELETE", **extra)
        return _parse_monitor(response)

    @overload
    def list_all(self, *, cursor: Optional[str] = None, status: Optional[SearchMonitorStatus] = None, limit: Optional[int] = None, type: Optional[Literal["search"]] = None, name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> Iterator[SearchMonitor]: ...

    @overload
    def list_all(self, *, cursor: Optional[str] = None, status: Optional[SearchMonitorStatus] = None, limit: Optional[int] = None, type: Literal["url"], name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> Iterator[UrlMonitor]: ...

    @overload
    def list_all(self, *, cursor: Optional[str] = None, status: Optional[SearchMonitorStatus] = None, limit: Optional[int] = None, type: MonitorTypeFilter, name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> Iterator[AnyMonitor]: ...

    def list_all(self, *, cursor: Optional[str] = None, status: Optional[SearchMonitorStatus] = None, limit: Optional[int] = None, type: Optional[MonitorTypeFilter] = None, name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> Iterator[AnyMonitor]:
        """Iterate through all monitors, handling pagination automatically.

        Args:
            status: Filter by monitor status.
            cursor: Cursor of the page to start from.
            limit: Maximum number of results to return per page.
            type: Which monitors to list. ``"search"``, ``"url"``, or ``"all"`` for both.
                Defaults to search monitors.
            name: Filter by monitor name (case-insensitive substring match).
            metadata: Filter by metadata key-value pairs (exact match, AND semantics).
                Each pair is sent as ``metadata[key]=value``.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Yields:
            Each monitor. A ``SearchMonitor`` by default or for ``"search"``, a ``UrlMonitor`` for
            ``"url"``, and either, told apart by ``type``, otherwise.
        """
        yield from paginate(
            lambda cursor, extra: self.list(
                status=status, cursor=cursor, limit=limit, type=type, name=name, metadata=metadata, **extra
            ),
            extra,
            cursor,
        )

    @overload
    def get_all(self, *, cursor: Optional[str] = None, status: Optional[SearchMonitorStatus] = None, limit: Optional[int] = None, type: Optional[Literal["search"]] = None, name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> List[SearchMonitor]: ...

    @overload
    def get_all(self, *, cursor: Optional[str] = None, status: Optional[SearchMonitorStatus] = None, limit: Optional[int] = None, type: Literal["url"], name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> List[UrlMonitor]: ...

    @overload
    def get_all(self, *, cursor: Optional[str] = None, status: Optional[SearchMonitorStatus] = None, limit: Optional[int] = None, type: MonitorTypeFilter, name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> List[AnyMonitor]: ...

    def get_all(self, *, cursor: Optional[str] = None, status: Optional[SearchMonitorStatus] = None, limit: Optional[int] = None, type: Optional[MonitorTypeFilter] = None, name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> Union[List[SearchMonitor], List[UrlMonitor], List[AnyMonitor]]:
        """Collect all monitors into a list.

        Args:
            status: Filter by monitor status.
            cursor: Cursor of the page to start from.
            limit: Maximum number of results to return per page.
            type: Which monitors to list. ``"search"``, ``"url"``, or ``"all"`` for both.
                Defaults to search monitors.
            name: Filter by monitor name (case-insensitive substring match).
            metadata: Filter by metadata key-value pairs (exact match, AND semantics).
                Each pair is sent as ``metadata[key]=value``.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            All monitors. ``SearchMonitor`` items by default or for ``"search"``, ``UrlMonitor`` items
            for ``"url"``, and either, told apart by ``type``, otherwise.
        """
        return list(
            paginate(
                lambda cursor, extra: self.list(
                    status=status, cursor=cursor, limit=limit, type=type, name=name, metadata=metadata, **extra
                ),
                extra,
                cursor,
            )
        )

    def trigger(self, monitor_id: str, **extra: Unpack[ExtraRequestOptions]) -> TriggerSearchMonitorResponse:
        """Trigger a monitor run immediately.

        Args:
            monitor_id: The ID of the monitor.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            TriggerSearchMonitorResponse with 'triggered' boolean.

        Examples:
            from exa_py import Exa
            import os

            exa = Exa(os.environ["EXA_API_KEY"])

            response = exa.monitors.trigger("sm_123")
            print(response.triggered)
        """
        response = self.request(f"/{monitor_id}/trigger", method="POST", **extra)
        return parse_response(TriggerSearchMonitorResponse, response)
