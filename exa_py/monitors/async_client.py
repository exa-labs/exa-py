"""Asynchronous Monitors API client."""

from __future__ import annotations

from typing import Any, AsyncIterator, Dict, List, Literal, Optional, Union, overload
from typing_extensions import Unpack

from .._response import parse_response
from .async_base import SearchMonitorsAsyncBaseClient
from .base import (
    AnyListMonitorsResponse,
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
from ..request_options import ExtraRequestOptions, apaginate, options_for_next_page  # options_for_next_page: kept importable from here


class AsyncSearchMonitorRunsClient(SearchMonitorsAsyncBaseClient):
    """Asynchronous client for reading monitor runs."""

    async def list(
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
        """
        params = self.build_pagination_params(cursor, limit)
        response = await self.request(
            f"/{monitor_id}/runs", method="GET", params=params,
            **extra,
        )
        return parse_response(ListSearchMonitorRunsResponse, response)

    async def get(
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
        """
        response = await self.request(
            f"/{monitor_id}/runs/{run_id}", method="GET",
            params=_get_run_params(cursor, limit, has_change),
            **extra,
        )
        return _parse_monitor_run(response)

    async def list_all(self, monitor_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None, **extra: Unpack[ExtraRequestOptions]) -> AsyncIterator[AnyMonitorRun]:
        """Iterate through all runs for a monitor, handling pagination automatically.

        Args:
            monitor_id: The ID of the Search Monitor.
            cursor: Cursor of the page to start from.
            limit: Maximum number of results to return per page.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Yields:
            Each run, a ``SearchMonitorRun`` or a ``UrlMonitorRun``.
        """
        async for run in apaginate(
            lambda cursor, extra: self.list(monitor_id, cursor=cursor, limit=limit, **extra),
            extra,
            cursor,
        ):
            yield run

    async def get_all(self, monitor_id: str, *, cursor: Optional[str] = None, limit: Optional[int] = None, **extra: Unpack[ExtraRequestOptions]) -> List[AnyMonitorRun]:
        """Collect all runs for a monitor into a list.

        Args:
            monitor_id: The ID of the Search Monitor.
            cursor: Cursor of the page to start from.
            limit: Maximum number of results to return per page.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            All runs of the monitor.
        """
        return [run async for run in self.list_all(monitor_id, limit=limit, cursor=cursor, **extra)]


class AsyncSearchMonitorsClient(SearchMonitorsAsyncBaseClient):
    """Asynchronous client for managing search monitors and URL monitors."""

    runs: AsyncSearchMonitorRunsClient

    def __init__(self, client: Any):
        super().__init__(client)
        self.runs = AsyncSearchMonitorRunsClient(client)

    @overload
    async def create(
        self, params: CreateUrlMonitorParams,
        **extra: Unpack[ExtraRequestOptions],
    ) -> CreateUrlMonitorResponse: ...

    @overload
    async def create(
        self, params: CreateSearchMonitorParams,
        **extra: Unpack[ExtraRequestOptions],
    ) -> CreateSearchMonitorResponse: ...

    @overload
    async def create(
        self, params: Dict[str, Any],
        **extra: Unpack[ExtraRequestOptions],
    ) -> AnyCreateMonitorResponse: ...

    async def create(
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
        """
        data = params if isinstance(params, dict) else params.model_dump(by_alias=True, exclude_none=True)
        response = await self.request("", method="POST", data=data, **extra)
        return _parse_create_monitor_response(response)

    async def get(self, monitor_id: str, **extra: Unpack[ExtraRequestOptions]) -> AnyMonitor:
        """Get a monitor by ID.

        Args:
            monitor_id: The ID of the monitor.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            A ``SearchMonitor`` or a ``UrlMonitor``, told apart by ``type``.
        """
        response = await self.request(f"/{monitor_id}", method="GET", **extra)
        return _parse_monitor(response)

    @overload
    async def list(self, *, status: Optional[SearchMonitorStatus] = None, cursor: Optional[str] = None, limit: Optional[int] = None, type: Optional[Literal["search"]] = None, name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> ListSearchMonitorsResponse: ...

    @overload
    async def list(self, *, status: Optional[SearchMonitorStatus] = None, cursor: Optional[str] = None, limit: Optional[int] = None, type: Literal["url"], name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> ListUrlMonitorsResponse: ...

    @overload
    async def list(self, *, status: Optional[SearchMonitorStatus] = None, cursor: Optional[str] = None, limit: Optional[int] = None, type: Literal["all"], name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> ListMonitorsResponse: ...

    @overload
    async def list(self, *, status: Optional[SearchMonitorStatus] = None, cursor: Optional[str] = None, limit: Optional[int] = None, type: MonitorTypeFilter, name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> AnyListMonitorsResponse: ...

    async def list(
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
        """
        params = _list_monitors_params(cursor, limit, status, type, name, metadata)
        listed_type = _listed_type(type, extra)
        response = await self.request("", method="GET", params=params, **extra)
        return _parse_monitor_list(listed_type, response)

    async def update(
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
        """
        data = params if isinstance(params, dict) else params.model_dump(by_alias=True, exclude_none=True)
        response = await self.request(
            f"/{monitor_id}", method="PATCH", data=data,
            **extra,
        )
        return _parse_monitor(response)

    async def delete(self, monitor_id: str, **extra: Unpack[ExtraRequestOptions]) -> AnyMonitor:
        """Delete a monitor. This cannot be undone.

        Args:
            monitor_id: The ID of the monitor.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            The deleted monitor, a ``SearchMonitor`` or a ``UrlMonitor``.
        """
        response = await self.request(f"/{monitor_id}", method="DELETE", **extra)
        return _parse_monitor(response)

    @overload
    def list_all(self, *, cursor: Optional[str] = None, status: Optional[SearchMonitorStatus] = None, limit: Optional[int] = None, type: Optional[Literal["search"]] = None, name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> AsyncIterator[SearchMonitor]: ...

    @overload
    def list_all(self, *, cursor: Optional[str] = None, status: Optional[SearchMonitorStatus] = None, limit: Optional[int] = None, type: Literal["url"], name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> AsyncIterator[UrlMonitor]: ...

    @overload
    def list_all(self, *, cursor: Optional[str] = None, status: Optional[SearchMonitorStatus] = None, limit: Optional[int] = None, type: MonitorTypeFilter, name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> AsyncIterator[AnyMonitor]: ...

    async def list_all(self, *, cursor: Optional[str] = None, status: Optional[SearchMonitorStatus] = None, limit: Optional[int] = None, type: Optional[MonitorTypeFilter] = None, name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> AsyncIterator[AnyMonitor]:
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
        async for monitor in apaginate(
            lambda cursor, extra: self.list(
                status=status, cursor=cursor, limit=limit, type=type, name=name, metadata=metadata, **extra
            ),
            extra,
            cursor,
        ):
            yield monitor

    @overload
    async def get_all(self, *, cursor: Optional[str] = None, status: Optional[SearchMonitorStatus] = None, limit: Optional[int] = None, type: Optional[Literal["search"]] = None, name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> List[SearchMonitor]: ...

    @overload
    async def get_all(self, *, cursor: Optional[str] = None, status: Optional[SearchMonitorStatus] = None, limit: Optional[int] = None, type: Literal["url"], name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> List[UrlMonitor]: ...

    @overload
    async def get_all(self, *, cursor: Optional[str] = None, status: Optional[SearchMonitorStatus] = None, limit: Optional[int] = None, type: MonitorTypeFilter, name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> List[AnyMonitor]: ...

    async def get_all(self, *, cursor: Optional[str] = None, status: Optional[SearchMonitorStatus] = None, limit: Optional[int] = None, type: Optional[MonitorTypeFilter] = None, name: Optional[str] = None, metadata: Optional[Dict[str, str]] = None, **extra: Unpack[ExtraRequestOptions]) -> Union[List[SearchMonitor], List[UrlMonitor], List[AnyMonitor]]:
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
        return [
            monitor
            async for monitor in apaginate(
                lambda cursor, extra: self.list(
                    status=status, cursor=cursor, limit=limit, type=type, name=name, metadata=metadata, **extra
                ),
                extra,
                cursor,
            )
        ]

    async def trigger(self, monitor_id: str, **extra: Unpack[ExtraRequestOptions]) -> TriggerSearchMonitorResponse:
        """Trigger a monitor run immediately.

        Args:
            monitor_id: The ID of the monitor.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            TriggerSearchMonitorResponse with 'triggered' boolean.
        """
        response = await self.request(
            f"/{monitor_id}/trigger", method="POST",
            **extra,
        )
        return parse_response(TriggerSearchMonitorResponse, response)
