"""Base client classes for the Search Monitors API."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, Optional, Union
from typing_extensions import Unpack
from ..request_options import ExtraRequestOptions, given_request_options, _pagination_params

if TYPE_CHECKING:
    from exa_py.api import Exa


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
        return self._client.request(
            full_endpoint, data=data, method=method, params=params,
            **extra,
        )

    def build_pagination_params(
        self,
        cursor: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> Dict[str, str]:
        return _pagination_params(cursor, limit)
