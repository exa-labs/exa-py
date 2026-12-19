"""Async base client classes for the Exa Agent Monitors API."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, Optional, Sequence, Union
from typing_extensions import Unpack

from ..betas import headers_for_betas
from .types import AGENT_MONITORS_BETA_HEADER
from ...request_options import ExtraRequestOptions, given_request_options

if TYPE_CHECKING:
    from exa_py.api import AsyncExa


class AsyncAgentMonitorsBaseClient:
    """Base client for asynchronous Agent Monitors API operations."""

    def __init__(self, client: "AsyncExa"):
        self._client = client
        self.base_path = "/agent/monitors"

    async def request(
        self,
        endpoint: str,
        *,
        betas: Sequence[str],
        method: str = "POST",
        data: Optional[Union[Dict[str, Any], str]] = None,
        params: Optional[Dict[str, str]] = None,
        headers: Optional[Dict[str, str]] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> Dict[str, Any]:
        extra = given_request_options(extra)
        if not betas or AGENT_MONITORS_BETA_HEADER not in betas:
            raise ValueError(
                "betas must include the Agent Monitors beta identifier "
                f'("{AGENT_MONITORS_BETA_HEADER}")'
            )
        full_endpoint = f"{self.base_path}{endpoint}"
        request_headers = dict(headers_for_betas(betas) or {})
        if headers:
            request_headers.update(headers)
        res = await self._client.async_request(
            full_endpoint,
            data=data,
            method=method,
            params=params,
            headers=request_headers,
            **extra,
        )
        assert isinstance(res, dict)
        return res

    def build_pagination_params(
        self,
        cursor: Optional[str] = None,
        limit: Optional[int] = None,
        since: Optional[str] = None,
    ) -> Dict[str, str]:
        params: Dict[str, str] = {}
        if cursor is not None:
            params["cursor"] = cursor
        if limit is not None:
            params["limit"] = str(limit)
        if since is not None:
            params["since"] = since
        return params
