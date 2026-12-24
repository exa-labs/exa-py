"""Base client classes for the Search Monitors API."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, Optional, Union
from typing_extensions import Unpack

from pydantic import TypeAdapter

from .._response import parse_response, parse_union_response
from ..request_options import ExtraRequestOptions, given_request_options, _pagination_params
from .types import (
    AnyCreateMonitorResponse,
    AnyMonitor,
    AnyMonitorRun,
    ListMonitorsResponse,
    ListSearchMonitorsResponse,
    ListUrlMonitorsResponse,
    MonitorTypeFilter,
)

AnyListMonitorsResponse = Union[
    ListSearchMonitorsResponse, ListUrlMonitorsResponse, ListMonitorsResponse
]

if TYPE_CHECKING:
    from exa_py.api import Exa


_MONITOR_ADAPTER: TypeAdapter[AnyMonitor] = TypeAdapter(AnyMonitor)
_CREATE_MONITOR_RESPONSE_ADAPTER: TypeAdapter[AnyCreateMonitorResponse] = TypeAdapter(
    AnyCreateMonitorResponse
)
_MONITOR_RUN_ADAPTER: TypeAdapter[AnyMonitorRun] = TypeAdapter(AnyMonitorRun)


def _parse_monitor(data: Any) -> AnyMonitor:
    """Parse a monitor response into the model for its ``type``."""
    return parse_union_response(_MONITOR_ADAPTER, AnyMonitor, data)


def _parse_create_monitor_response(data: Any) -> AnyCreateMonitorResponse:
    """Parse a create-monitor response into the model for its ``type``."""
    return parse_union_response(
        _CREATE_MONITOR_RESPONSE_ADAPTER, AnyCreateMonitorResponse, data
    )


def _parse_monitor_run(data: Any) -> AnyMonitorRun:
    """Parse a monitor run response into the model for its monitor's ``type``."""
    return parse_union_response(_MONITOR_RUN_ADAPTER, AnyMonitorRun, data)


def _listed_type(
    type: Optional[MonitorTypeFilter], extra: ExtraRequestOptions
) -> Optional[MonitorTypeFilter]:
    """The type filter a listing sends: a ``type`` in ``extra_query`` replaces the argument."""
    override = (extra.get("extra_query") or {}).get("type")
    if override is None:
        return type
    return override if isinstance(override, str) else "all"


def _parse_monitor_list(
    type: Optional[MonitorTypeFilter], data: Any
) -> AnyListMonitorsResponse:
    """Parse a page of monitors into the response model for the ``type`` filter it was listed with."""
    if type is None or type == "search":
        return parse_response(ListSearchMonitorsResponse, data)
    if type == "url":
        return parse_response(ListUrlMonitorsResponse, data)
    return parse_response(ListMonitorsResponse, data)


def _get_run_params(
    cursor: Optional[str], limit: Optional[int], has_change: Optional[bool]
) -> Dict[str, str]:
    """Return the query parameters that page through and filter a URL monitor run's results."""
    params = _pagination_params(cursor, limit)
    if has_change is not None:
        params["hasChange"] = "true" if has_change else "false"
    return params


def _list_monitors_params(
    cursor: Optional[str] = None,
    limit: Optional[int] = None,
    status: Optional[str] = None,
    type: Optional[str] = None,
    name: Optional[str] = None,
    metadata: Optional[Dict[str, str]] = None,
) -> Dict[str, str]:
    """Return the query parameters that page through and filter a monitor listing.

    ``name`` is sent as ``name=<value>``. Each metadata pair is sent as
    ``metadata[<key>]=<value>``. ``None`` and an empty ``metadata`` mapping add
    no parameters.
    """
    params = _pagination_params(cursor, limit)
    if status is not None:
        params["status"] = status
    if type is not None:
        params["type"] = type
    if name is not None:
        params["name"] = name
    if metadata:
        for key, value in metadata.items():
            params[f"metadata[{key}]"] = value
    return params


class SearchMonitorsBaseClient:
    """Base client for synchronous Search Monitors API operations."""

    def __init__(self, client: "Exa"):
        self._client = client
        self.base_path = "/monitors"

    def request(
        self,
        endpoint: str,
        method: str = "POST",
        data: Optional[Union[Dict[str, Any], str]] = None,
        params: Optional[Dict[str, str]] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> Dict[str, Any]:
        extra = given_request_options(extra)
        full_endpoint = f"{self.base_path}{endpoint}"
        res = self._client.request(
            full_endpoint, data=data, method=method, params=params,
            **extra,
        )
        assert isinstance(res, dict)
        return res

    def build_pagination_params(
        self,
        cursor: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> Dict[str, str]:
        return _pagination_params(cursor, limit)
