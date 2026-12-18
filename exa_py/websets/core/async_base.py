from __future__ import annotations

from typing import Any, Dict, Optional, Union
from typing_extensions import Unpack

from .base import ExaBaseModel, _WebsetsRequestPreparation
from ...request_options import ExtraRequestOptions, given_request_options


class WebsetsAsyncBaseClient(_WebsetsRequestPreparation):
    base_url: str
    """Base async client for Exa API resources."""

    async def request(self, endpoint: str, data: Optional[Union[Dict[str, Any], ExaBaseModel, str]] = None, 
                method: str = "POST", params: Optional[Dict[str, Any]] = None,
                headers: Optional[Dict[str, str]] = None, options: Optional[Union[Dict[str, Any], ExaBaseModel]] = None, **extra: Unpack[ExtraRequestOptions]) -> Dict[str, Any]:
        """Make an async request to the Exa API.
        
        Args:
            endpoint (str): The API endpoint to request.
            data (Union[Dict[str, Any], ExaBaseModel, str], optional): The request data. Can be a dictionary, model instance, or string. Defaults to None.
            method (str, optional): The HTTP method. Defaults to "POST".
            params (Dict[str, Any], optional): The query parameters. Defaults to None.
            headers (Dict[str, str], optional): Custom headers to include in the request. Defaults to None.
            options (Dict[str, Any], optional): Request options that may include 'priority' and/or 'headers'. Defaults to None.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
            
        Returns:
            Dict[str, Any]: The API response.
        """
        extra = given_request_options(extra)
        path, data, header_arguments = self._request_arguments(endpoint, data, headers, options)
        return await self._client.async_request(path, data=data, method=method, params=params, **header_arguments, **extra)
