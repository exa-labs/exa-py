from __future__ import annotations

import time
import asyncio
from typing import List, Optional, Literal, Dict, Any, Union, Iterator, AsyncIterator, Callable
from typing_extensions import Unpack

from .._response import parse_response
from .types import (
    Webset,
    ListWebsetsResponse,
    GetWebsetResponse,
    UpdateWebsetRequest,
    WebsetStatus,
    CreateWebsetParameters,
    PreviewWebsetParameters,
    PreviewWebsetResponse,
    RequestOptions,
)
from .core.base import WebsetsBaseClient
from .core.async_base import WebsetsAsyncBaseClient
from .items import WebsetItemsClient, AsyncWebsetItemsClient
from .searches import WebsetSearchesClient, AsyncWebsetSearchesClient
from .enrichments import WebsetEnrichmentsClient, AsyncWebsetEnrichmentsClient
from .webhooks import WebsetWebhooksClient, AsyncWebsetWebhooksClient
from .monitors import MonitorsClient, AsyncMonitorsClient
from .imports import ImportsClient, AsyncImportsClient
from .events import EventsClient, AsyncEventsClient
from ..request_options import ExtraRequestOptions, apaginate, merge_query, options_for_next_page, paginate  # options_for_next_page: kept importable from here

class WebsetsClient(WebsetsBaseClient):
    """Client for managing Websets."""
    
    def __init__(self, client):
        super().__init__(client)
        self.items = WebsetItemsClient(client)
        self.searches = WebsetSearchesClient(client)
        self.enrichments = WebsetEnrichmentsClient(client)
        self.webhooks = WebsetWebhooksClient(client)
        self.monitors = MonitorsClient(client)
        self.imports = ImportsClient(client)
        self.events = EventsClient(client)

    def create(self, params: Union[Dict[str, Any], CreateWebsetParameters], 
               options: Optional[Union[Dict[str, Any], RequestOptions]] = None, **extra: Unpack[ExtraRequestOptions]) -> Webset:
        """Create a new Webset.
        
        Args:
            params (CreateWebsetParameters): The parameters for creating a webset.
            options (RequestOptions, optional): Request options including priority and/or custom headers.
                Can specify priority as 'low', 'medium', or 'high'.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            Webset: The created webset.
        """
        response = self.request("/v0/websets", data=params, options=options, **extra)
        return parse_response(Webset, response)

    def preview(self, params: Union[Dict[str, Any], PreviewWebsetParameters], *, search: Optional[bool] = None, **extra: Unpack[ExtraRequestOptions]) -> PreviewWebsetResponse:
        """Preview a webset query.
        
        Returns how a search query will be interpreted before you create a Webset,
        including the detected entity, generated criteria, and suggested enrichments.
        
        Args:
            params (PreviewWebsetParameters): The parameters for previewing a webset.
            search (bool, optional): Whether to search for preview items.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            PreviewWebsetResponse: How the query will be interpreted.

        Examples:
            preview = exa.websets.preview(
                {"search": {"query": "Climate tech companies", "count": 3}},
                search=True,
            )
            print(preview.items)
        """
        if search is not None:
            extra = {**extra, "extra_query": merge_query({"search": search}, extra.get("extra_query"))}
        response = self.request("/v0/websets/preview", data=params, **extra)
        return parse_response(PreviewWebsetResponse, response)

    def get(self, id: str, *, expand: Optional[List[Literal["items"]]] = None, **extra: Unpack[ExtraRequestOptions]) -> GetWebsetResponse:
        """Get a Webset by ID.
        
        Args:
            id (str): The id or externalId of the Webset.
            expand (List[Literal["items"]], optional): Expand the response with specified resources.
                Allowed values: ["items"]
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            GetWebsetResponse: The retrieved webset.
        """
        params = {"expand": expand} if expand else {}
        response = self.request(f"/v0/websets/{id}", params=params, method="GET", **extra)
        return parse_response(GetWebsetResponse, response)

    def list(self, *, cursor: Optional[str] = None, limit: Optional[int] = None, **extra: Unpack[ExtraRequestOptions]) -> ListWebsetsResponse:
        """List all Websets.
        
        Args:
            cursor (str, optional): The cursor to paginate through the results.
            limit (int, optional): The number of results to return (1-100, default 25).
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            ListWebsetsResponse: List of websets.
        """
        params = {k: v for k, v in {"cursor": cursor, "limit": limit}.items() if v is not None}
        response = self.request("/v0/websets", params=params, method="GET", **extra)
        return parse_response(ListWebsetsResponse, response)

    def update(self, id: str, params: Union[Dict[str, Any], UpdateWebsetRequest], **extra: Unpack[ExtraRequestOptions]) -> Webset:
        """Update a Webset.
        
        Args:
            id (str): The id or externalId of the Webset.
            params (UpdateWebsetRequest): The parameters for updating a webset.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            Webset: The updated webset.
        """
        response = self.request(f"/v0/websets/{id}", data=params, method="POST", **extra)
        return parse_response(Webset, response)

    def delete(self, id: str, **extra: Unpack[ExtraRequestOptions]) -> Webset:
        """Delete a Webset.
        
        Args:
            id (str): The id or externalId of the Webset.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            Webset: The deleted webset.
        """
        response = self.request(f"/v0/websets/{id}", method="DELETE", **extra)
        return parse_response(Webset, response)

    def cancel(self, id: str, **extra: Unpack[ExtraRequestOptions]) -> Webset:
        """Cancel a running Webset.
        
        Args:
            id (str): The id or externalId of the Webset.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            Webset: The canceled webset.
        """
        response = self.request(f"/v0/websets/{id}/cancel", method="POST", **extra)
        return parse_response(Webset, response)

    def list_all(self, *, cursor: Optional[str] = None, limit: Optional[int] = None, **extra: Unpack[ExtraRequestOptions]) -> Iterator[Webset]:
        """Iterate through all Websets, handling pagination automatically.
        
        Args:
            cursor (str, optional): Cursor of the page to start from.
            limit (int, optional): The number of results to return per page (1-100, default 25).
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
            
        Yields:
            Webset: Each webset.
        """
        yield from paginate(
            lambda cursor, extra: self.list(cursor=cursor, limit=limit, **extra),
            extra,
            cursor,
        )

    def get_all(self, *, cursor: Optional[str] = None, limit: Optional[int] = None, **extra: Unpack[ExtraRequestOptions]) -> List[Webset]:
        """Collect all Websets into a list.
        
        Args:
            cursor (str, optional): Cursor of the page to start from.
            limit (int, optional): The number of results to return per page (1-100, default 25).
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
            
        Returns:
            List[Webset]: All websets.
        """
        return list(self.list_all(limit=limit, cursor=cursor, **extra))

    def wait_until_idle(
        self, 
        id: str, 
        *, 
        timeout: int = 3600, 
        poll_interval: int = 5,
        on_poll: Optional[Callable[[Webset], None]] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> Webset:
        """Wait until a Webset is idle.
        
        Args:
            id (str): The id or externalId of the Webset.
            timeout (int, optional): Maximum time to wait in seconds. Defaults to 3600.
            poll_interval (int, optional): Time to wait between polls in seconds. Defaults to 5.
            on_poll (Callable[[Webset], None], optional): Callback function called on each poll with the current webset.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
            
        Returns:
            Webset: The webset once it's idle.
            
        Raises:
            TimeoutError: If the webset does not become idle within the timeout period.
        """
        deadline = time.monotonic() + timeout
        while True:
            webset = self.get(id, **extra)
            
            if on_poll:
                on_poll(webset)
            
            if webset.status == WebsetStatus.idle.value:
                return webset
                
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break

            time.sleep(min(poll_interval, remaining))
            if time.monotonic() >= deadline:
                break

        raise TimeoutError(f"Webset {id} did not become idle within {timeout} seconds")


class AsyncWebsetsClient(WebsetsAsyncBaseClient):
    """Async client for managing Websets."""
    
    def __init__(self, client):
        super().__init__(client)
        self.items = AsyncWebsetItemsClient(client)
        self.searches = AsyncWebsetSearchesClient(client)
        self.enrichments = AsyncWebsetEnrichmentsClient(client)
        self.webhooks = AsyncWebsetWebhooksClient(client)
        self.monitors = AsyncMonitorsClient(client)
        self.imports = AsyncImportsClient(client)
        self.events = AsyncEventsClient(client)

    async def create(self, params: Union[Dict[str, Any], CreateWebsetParameters],
                     options: Optional[Union[Dict[str, Any], RequestOptions]] = None, **extra: Unpack[ExtraRequestOptions]) -> Webset:
        """Create a new Webset.
        
        Args:
            params (CreateWebsetParameters): The parameters for creating a webset.
            options (RequestOptions, optional): Request options including priority and/or custom headers.
                Can specify priority as 'low', 'medium', or 'high'.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            Webset: The created webset.
        """
        response = await self.request("/v0/websets", data=params, options=options, **extra)
        return parse_response(Webset, response)

    async def preview(self, params: Union[Dict[str, Any], PreviewWebsetParameters], *, search: Optional[bool] = None, **extra: Unpack[ExtraRequestOptions]) -> PreviewWebsetResponse:
        """Preview a Webset before creating it.
        
        Args:
            params (PreviewWebsetParameters): The parameters for previewing a webset.
            search (bool, optional): Whether to search for preview items.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            PreviewWebsetResponse: The preview results.

        Examples:
            preview = await exa.websets.preview(
                {"search": {"query": "Climate tech companies", "count": 3}},
                search=True,
            )
            print(preview.items)
        """
        if search is not None:
            extra = {**extra, "extra_query": merge_query({"search": search}, extra.get("extra_query"))}
        response = await self.request("/v0/websets/preview", data=params, **extra)
        return parse_response(PreviewWebsetResponse, response)

    async def get(self, id: str, *, expand: Optional[List[Literal["items"]]] = None, **extra: Unpack[ExtraRequestOptions]) -> GetWebsetResponse:
        """Get a Webset by ID.
        
        Args:
            id (str): The id or externalId of the Webset.
            expand (List[Literal["items"]], optional): Expand items in the response.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            GetWebsetResponse: The retrieved webset.
        """
        params = {}
        if expand is not None:
            params["expand"] = expand

        response = await self.request(f"/v0/websets/{id}", params=params, method="GET", **extra)
        return parse_response(GetWebsetResponse, response)

    async def list(self, *, cursor: Optional[str] = None, limit: Optional[int] = None, **extra: Unpack[ExtraRequestOptions]) -> ListWebsetsResponse:
        """List all Websets.
        
        Args:
            cursor (str, optional): The cursor to paginate through the results.
            limit (int, optional): The number of results to return (1-100, default 25).
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            ListWebsetsResponse: List of websets.
        """
        params = {k: v for k, v in {"cursor": cursor, "limit": limit}.items() if v is not None}
        response = await self.request("/v0/websets", params=params, method="GET", **extra)
        return parse_response(ListWebsetsResponse, response)

    async def update(self, id: str, params: Union[Dict[str, Any], UpdateWebsetRequest], **extra: Unpack[ExtraRequestOptions]) -> Webset:
        """Update a Webset.
        
        Args:
            id (str): The id or externalId of the Webset.
            params (UpdateWebsetRequest): The parameters for updating a webset.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            Webset: The updated webset.
        """
        response = await self.request(f"/v0/websets/{id}", data=params, method="POST", **extra)
        return parse_response(Webset, response)

    async def delete(self, id: str, **extra: Unpack[ExtraRequestOptions]) -> Webset:
        """Delete a Webset.
        
        Args:
            id (str): The id or externalId of the Webset.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            Webset: The deleted webset.
        """
        response = await self.request(f"/v0/websets/{id}", method="DELETE", **extra)
        return parse_response(Webset, response)

    async def cancel(self, id: str, **extra: Unpack[ExtraRequestOptions]) -> Webset:
        """Cancel a running Webset.
        
        Args:
            id (str): The id or externalId of the Webset.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            Webset: The canceled webset.
        """
        response = await self.request(f"/v0/websets/{id}/cancel", method="POST", **extra)
        return parse_response(Webset, response)

    async def list_all(self, *, cursor: Optional[str] = None, limit: Optional[int] = None, **extra: Unpack[ExtraRequestOptions]) -> AsyncIterator[Webset]:
        """Iterate through all Websets, handling pagination automatically.
        
        Args:
            cursor (str, optional): Cursor of the page to start from.
            limit (int, optional): The number of results to return per page (1-100, default 25).
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
            
        Yields:
            Webset: Each webset.
        """
        async for webset in apaginate(
            lambda cursor, extra: self.list(cursor=cursor, limit=limit, **extra),
            extra,
            cursor,
        ):
            yield webset

    async def get_all(self, *, cursor: Optional[str] = None, limit: Optional[int] = None, **extra: Unpack[ExtraRequestOptions]) -> List[Webset]:
        """Collect all Websets into a list.
        
        Args:
            cursor (str, optional): Cursor of the page to start from.
            limit (int, optional): The number of results to return per page (1-100, default 25).
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
            
        Returns:
            List[Webset]: All websets.
        """
        return [webset async for webset in self.list_all(limit=limit, cursor=cursor, **extra)]

    async def wait_until_idle(
        self, 
        id: str, 
        *, 
        timeout: int = 3600, 
        poll_interval: int = 5,
        on_poll: Optional[Callable[[Webset], None]] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> Webset:
        """Wait until a Webset is idle.
        
        Args:
            id (str): The id or externalId of the Webset.
            timeout (int, optional): Maximum time to wait in seconds. Defaults to 3600.
            poll_interval (int, optional): Time to wait between polls in seconds. Defaults to 5.
            on_poll (Callable[[Webset], None], optional): Callback function called on each poll with the current webset.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
            
        Returns:
            Webset: The webset once it's idle.
            
        Raises:
            TimeoutError: If the webset does not become idle within the timeout period.
        """
        loop = asyncio.get_event_loop()
        deadline = loop.time() + timeout
        while True:
            webset = await self.get(id, **extra)
            
            if on_poll:
                on_poll(webset)
            
            if webset.status == WebsetStatus.idle.value:
                return webset
                
            remaining = deadline - loop.time()
            if remaining <= 0:
                break

            await asyncio.sleep(min(poll_interval, remaining))
            if loop.time() >= deadline:
                break

        raise TimeoutError(f"Webset {id} did not become idle within {timeout} seconds")
