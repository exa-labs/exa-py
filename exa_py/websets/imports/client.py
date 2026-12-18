from __future__ import annotations

import time
import os
import csv
import io
import asyncio
import requests
import httpx
from typing import Any, AsyncIterator, Dict, Iterator, List, Optional, Union
from typing_extensions import Unpack
from pathlib import Path

from ..._response import parse_response
from ..types import (
    CreateImportParameters,
    CreateImportResponse,
    Import,
    ListImportsResponse,
    UpdateImport,
)
from ...errors import reporting_failover_connect_timeouts, typed_timeouts
from ..core.base import WebsetsBaseClient
from ..core.async_base import WebsetsAsyncBaseClient
from ...request_options import ExtraRequestOptions, apaginate, options_for_next_page, paginate  # options_for_next_page: kept importable from here


@typed_timeouts
def _upload_csv(upload_url: str, csv_content: str, timeout: Optional[float]) -> None:
    """Upload ``csv_content`` to the presigned ``upload_url`` of an import.

    Only the upload is under ``typed_timeouts``. The requests to the Exa API
    around it type their own timeouts after resolving the API key, so an
    exception an ``api_key`` function raises reaches the caller unchanged.
    """
    with reporting_failover_connect_timeouts(timeout):
        upload_response = requests.put(
            upload_url,
            data=csv_content,
            headers={'Content-Type': 'text/csv'},
            timeout=timeout,
        )
    upload_response.raise_for_status()


@typed_timeouts
async def _async_upload_csv(upload_url: str, csv_content: str, timeout: Optional[float]) -> None:
    """Upload ``csv_content`` to the presigned ``upload_url`` of an import.

    Only the upload is under ``typed_timeouts``, as in ``_upload_csv``.
    """
    # Use a separate client so the presigned upload URL does not receive Exa's API key.
    async with httpx.AsyncClient(timeout=timeout) as http_client:
        upload_response = await http_client.put(
            upload_url,
            content=csv_content,
            headers={'Content-Type': 'text/csv'}
        )
        upload_response.raise_for_status()


class ImportsClient(WebsetsBaseClient):
    """Client for managing Imports."""
    
    def __init__(self, client):
        super().__init__(client)

    def create(
        self, 
        params: Union[Dict[str, Any], CreateImportParameters], 
        *,
        csv_data: Optional[Union[str, Path]] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> Union[CreateImportResponse, Import]:
        """Create an Import to bring your own data into Websets.

        Use it to enrich your records, search within them, or exclude them from
        other searches.

        Args:
            params (CreateImportParameters): The parameters for creating an import.
            csv_data (Union[str, Path], optional): CSV data to upload. Can be raw CSV string or file path.
                                                   When provided, size and count will be automatically calculated 
                                                   if not specified in params.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            CreateImportResponse: If csv_data is None (traditional usage with upload URL).
            Import: If csv_data is provided (uploaded and processing).
        """
        csv_content: Optional[str] = None
        if csv_data is not None:
            if isinstance(csv_data, (str, Path)) and os.path.isfile(csv_data):
                with open(csv_data, 'r', encoding='utf-8') as f:
                    csv_content = f.read()
            else:
                csv_content = str(csv_data)
            
            if isinstance(params, dict):
                current_size = params.get('size')
                current_count = params.get('count')
            else:
                current_size = getattr(params, 'size', None)
                current_count = getattr(params, 'count', None)
            
            if current_size is None or current_count is None:
                calculated_size = len(csv_content.encode('utf-8'))
                csv_reader = csv.reader(io.StringIO(csv_content))
                rows = list(csv_reader)
                calculated_count = max(0, len(rows) - 1)
                
                if isinstance(params, dict):
                    params = params.copy()
                    if current_size is None:
                        params['size'] = calculated_size
                    if current_count is None:
                        params['count'] = calculated_count
                else:
                    params_dict = params.model_dump()
                    if current_size is None:
                        params_dict['size'] = calculated_size
                    if current_count is None:
                        params_dict['count'] = calculated_count
                    params = CreateImportParameters.model_validate(params_dict)
        
        response = self.request("/v0/imports", data=params, **extra)
        import_response = parse_response(CreateImportResponse, response)
        
        if csv_content is None:
            return import_response
        
        upload_url = getattr(import_response, "upload_url", None)
        import_id = getattr(import_response, "id", None)
        if not upload_url or not isinstance(import_id, str) or not import_id:
            raise ValueError("Import creation response is missing upload_url or id")
        
        _upload_csv(upload_url, csv_content, self._client.timeout)
        
        return self.get(import_id, **extra)

    def get(self, import_id: str, **extra: Unpack[ExtraRequestOptions]) -> Import:
        """Get a specific import.
        
        Args:
            import_id (str): The id of the Import.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            Import: The retrieved import.
        """
        response = self.request(f"/v0/imports/{import_id}", method="GET", **extra)
        return parse_response(Import, response)

    def list(self, *, cursor: Optional[str] = None, limit: Optional[int] = None, **extra: Unpack[ExtraRequestOptions]) -> ListImportsResponse:
        """List all imports.
        
        Args:
            cursor (str, optional): The cursor to paginate through the results.
            limit (int, optional): The number of results to return (1-200, default 25).
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            ListImportsResponse: List of imports with pagination info.
        """
        params = {
            k: v 
            for k, v in {
                "cursor": cursor, 
                "limit": limit
            }.items() 
            if v is not None
        }
        response = self.request("/v0/imports", params=params, method="GET", **extra)
        return parse_response(ListImportsResponse, response)

    def update(self, import_id: str, params: Union[Dict[str, Any], UpdateImport], **extra: Unpack[ExtraRequestOptions]) -> Import:
        """Update an import configuration.
        
        Args:
            import_id (str): The id of the Import.
            params (UpdateImport): The parameters for updating an import.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            Import: The updated import.
        """
        response = self.request(f"/v0/imports/{import_id}", data=params, method="PATCH", **extra)
        return parse_response(Import, response)

    def delete(self, import_id: str, **extra: Unpack[ExtraRequestOptions]) -> Import:
        """Delete an import.
        
        Args:
            import_id (str): The id of the Import.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            Import: The deleted import.
        """
        response = self.request(f"/v0/imports/{import_id}", method="DELETE", **extra)
        return parse_response(Import, response)

    def wait_until_completed(self, import_id: str, *, timeout: int = 1800, poll_interval: int = 5, **extra: Unpack[ExtraRequestOptions]) -> Import:
        """Wait until an import is completed or failed.
        
        Args:
            import_id (str): The id of the Import.
            timeout (int, optional): Maximum time to wait in seconds. Defaults to 1800 (30 minutes).
            poll_interval (int, optional): Time to wait between polls in seconds. Defaults to 5.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
            
        Returns:
            Import: The import once it's completed or failed.
            
        Raises:
            TimeoutError: If the import does not complete within the timeout period.
        """
        start_time = time.time()
        while True:
            import_obj = self.get(import_id, **extra)
            if import_obj.status in ['completed', 'failed']:
                return import_obj
                
            if time.time() - start_time > timeout:
                raise TimeoutError(f"Import {import_id} did not complete within {timeout} seconds")
                
            time.sleep(poll_interval)

    def list_all(self, *, cursor: Optional[str] = None, limit: Optional[int] = None, **extra: Unpack[ExtraRequestOptions]) -> Iterator[Import]:
        """Iterate through all Imports, handling pagination automatically.

        Args:
            cursor (str, optional): Cursor of the page to start from.
            limit (int, optional): The number of results to return per page (1-200, default 25).
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Yields:
            Import: Each import.

        Examples:
            from exa_py import Exa
            import os

            exa = Exa(os.environ["EXA_API_KEY"])
            for import_obj in exa.websets.imports.list_all():
                print(import_obj.id)
        """
        yield from paginate(
            lambda cursor, extra: self.list(cursor=cursor, limit=limit, **extra),
            extra,
            cursor,
        )

    def get_all(self, *, cursor: Optional[str] = None, limit: Optional[int] = None, **extra: Unpack[ExtraRequestOptions]) -> List[Import]:
        """Collect all Imports into a list.

        Args:
            cursor (str, optional): Cursor of the page to start from.
            limit (int, optional): The number of results to return per page (1-200, default 25).
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            List[Import]: All imports.

        Examples:
            from exa_py import Exa
            import os

            exa = Exa(os.environ["EXA_API_KEY"])
            imports = exa.websets.imports.get_all()
        """
        return list(self.list_all(limit=limit, cursor=cursor, **extra))


class AsyncImportsClient(WebsetsAsyncBaseClient):
    """Async client for managing Imports."""
    
    def __init__(self, client):
        super().__init__(client)

    async def create(
        self, 
        params: Union[Dict[str, Any], CreateImportParameters], 
        *,
        csv_data: Optional[Union[str, Path]] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> Union[CreateImportResponse, Import]:
        """Create an Import to bring your own data into Websets.

        Use it to enrich your records, search within them, or exclude them from
        other searches.

        Args:
            params (CreateImportParameters): The parameters for creating an import.
            csv_data (Union[str, Path], optional): CSV data to upload. Can be raw CSV string or file path.
                                                   When provided, size and count will be automatically calculated 
                                                   if not specified in params.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            CreateImportResponse: If csv_data is None (traditional usage with upload URL).
            Import: If csv_data is provided (uploaded and processing).
        """
        csv_content: Optional[str] = None
        if csv_data is not None:
            if isinstance(csv_data, (str, Path)) and os.path.isfile(csv_data):
                # Use synchronous file reading for simplicity (file reading is typically fast)
                with open(csv_data, 'r', encoding='utf-8') as f:
                    csv_content = f.read()
            else:
                csv_content = str(csv_data)
            
            if isinstance(params, dict):
                current_size = params.get('size')
                current_count = params.get('count')
            else:
                current_size = getattr(params, 'size', None)
                current_count = getattr(params, 'count', None)
            
            if current_size is None or current_count is None:
                calculated_size = len(csv_content.encode('utf-8'))
                csv_reader = csv.reader(io.StringIO(csv_content))
                rows = list(csv_reader)
                calculated_count = max(0, len(rows) - 1)
                
                if isinstance(params, dict):
                    params = params.copy()
                    if current_size is None:
                        params['size'] = calculated_size
                    if current_count is None:
                        params['count'] = calculated_count
                else:
                    params_dict = params.model_dump()
                    if current_size is None:
                        params_dict['size'] = calculated_size
                    if current_count is None:
                        params_dict['count'] = calculated_count
                    params = CreateImportParameters.model_validate(params_dict)
        
        response = await self.request("/v0/imports", data=params, **extra)
        import_response = parse_response(CreateImportResponse, response)
        
        if csv_content is None:
            return import_response
        
        upload_url = getattr(import_response, "upload_url", None)
        import_id = getattr(import_response, "id", None)
        if not upload_url or not isinstance(import_id, str) or not import_id:
            raise ValueError("Import creation response is missing upload_url or id")
        
        await _async_upload_csv(upload_url, csv_content, self._client.timeout)
        
        return await self.get(import_id, **extra)

    async def get(self, import_id: str, **extra: Unpack[ExtraRequestOptions]) -> Import:
        """Get a specific import.
        
        Args:
            import_id (str): The id of the Import.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            Import: The retrieved import.
        """
        response = await self.request(f"/v0/imports/{import_id}", method="GET", **extra)
        return parse_response(Import, response)

    async def list(self, *, cursor: Optional[str] = None, limit: Optional[int] = None, **extra: Unpack[ExtraRequestOptions]) -> ListImportsResponse:
        """List all imports.
        
        Args:
            cursor (str, optional): The cursor to paginate through the results.
            limit (int, optional): The number of results to return (1-200, default 25).
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            ListImportsResponse: List of imports with pagination info.
        """
        params = {
            k: v 
            for k, v in {
                "cursor": cursor, 
                "limit": limit
            }.items() 
            if v is not None
        }
        response = await self.request("/v0/imports", params=params, method="GET", **extra)
        return parse_response(ListImportsResponse, response)

    async def update(self, import_id: str, params: Union[Dict[str, Any], UpdateImport], **extra: Unpack[ExtraRequestOptions]) -> Import:
        """Update an import configuration.
        
        Args:
            import_id (str): The id of the Import.
            params (UpdateImport): The parameters for updating an import.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            Import: The updated import.
        """
        response = await self.request(f"/v0/imports/{import_id}", data=params, method="PATCH", **extra)
        return parse_response(Import, response)

    async def delete(self, import_id: str, **extra: Unpack[ExtraRequestOptions]) -> Import:
        """Delete an import.
        
        Args:
            import_id (str): The id of the Import.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
        
        Returns:
            Import: The deleted import.
        """
        response = await self.request(f"/v0/imports/{import_id}", method="DELETE", **extra)
        return parse_response(Import, response)

    async def wait_until_completed(self, import_id: str, *, timeout: int = 1800, poll_interval: int = 5, **extra: Unpack[ExtraRequestOptions]) -> Import:
        """Wait until an import is completed or failed.
        
        Args:
            import_id (str): The id of the Import.
            timeout (int, optional): Maximum time to wait in seconds. Defaults to 1800 (30 minutes).
            poll_interval (int, optional): Time to wait between polls in seconds. Defaults to 5.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).
            
        Returns:
            Import: The import once it's completed or failed.
            
        Raises:
            TimeoutError: If the import does not complete within the timeout period.
        """
        start_time = asyncio.get_event_loop().time()
        while True:
            import_obj = await self.get(import_id, **extra)
            if import_obj.status in ['completed', 'failed']:
                return import_obj
                
            if asyncio.get_event_loop().time() - start_time > timeout:
                raise TimeoutError(f"Import {import_id} did not complete within {timeout} seconds")
                
            await asyncio.sleep(poll_interval)

    async def list_all(self, *, cursor: Optional[str] = None, limit: Optional[int] = None, **extra: Unpack[ExtraRequestOptions]) -> AsyncIterator[Import]:
        """Iterate through all Imports, handling pagination automatically.

        Args:
            cursor (str, optional): Cursor of the page to start from.
            limit (int, optional): The number of results to return per page (1-200, default 25).
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Yields:
            Import: Each import.

        Examples:
            from exa_py import AsyncExa
            import os

            exa = AsyncExa(os.environ["EXA_API_KEY"])
            async for import_obj in exa.websets.imports.list_all():
                print(import_obj.id)
        """
        async for import_obj in apaginate(
            lambda cursor, extra: self.list(cursor=cursor, limit=limit, **extra),
            extra,
            cursor,
        ):
            yield import_obj

    async def get_all(self, *, cursor: Optional[str] = None, limit: Optional[int] = None, **extra: Unpack[ExtraRequestOptions]) -> List[Import]:
        """Collect all Imports into a list.

        Args:
            cursor (str, optional): Cursor of the page to start from.
            limit (int, optional): The number of results to return per page (1-200, default 25).
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            List[Import]: All imports.

        Examples:
            from exa_py import AsyncExa
            import os

            exa = AsyncExa(os.environ["EXA_API_KEY"])
            imports = await exa.websets.imports.get_all()
        """
        return [import_obj async for import_obj in self.list_all(limit=limit, cursor=cursor, **extra)]
