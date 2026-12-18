from __future__ import annotations

import json
from pydantic import ConfigDict, BaseModel, AnyUrl
from enum import Enum
from typing import Any, Dict, Optional, Tuple, TypeVar, Generic, Type, get_origin, get_args, Union
from typing_extensions import Unpack
from ...request_options import ExtraRequestOptions, given_request_options

# Generic type var for any Enum
EnumT = TypeVar('EnumT', bound=Enum)

# Generic type for any ExaBaseModel
ModelT = TypeVar('ModelT', bound='ExaBaseModel')

# Custom JSON encoder for handling AnyUrl
class ExaJSONEncoder(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, AnyUrl):
            return str(o)
        return super().default(o)

class ExaBaseModel(BaseModel):
    """Base model for all Exa models with common configuration."""
    model_config = ConfigDict(
        populate_by_name=True,
        use_enum_values=True,
        coerce_numbers_to_str=False,  # Don't convert numbers to strings
        str_strip_whitespace=True,  # Strip whitespace from strings
        str_to_lower=False,  # Don't convert strings to lowercase
        str_to_upper=False,  # Don't convert strings to uppercase
        from_attributes=True,  # Allow initialization from attributes
        validate_assignment=True,  # Validate on assignment
        extra='allow',
        json_encoders={AnyUrl: str}  # Convert AnyUrl to string when serializing to JSON
    )

class _WebsetsRequestPreparation:
    """What the sync and async Websets base clients do before sending a request."""

    def __init__(self, client):
        """Initialize the client.
        
        Args:
            client: The parent Exa or AsyncExa client.
        """
        self._client = client

    def _prepare_data(self, data: Union[Dict[str, Any], ExaBaseModel, str], model_class: Optional[Type[ModelT]] = None) -> Union[Dict[str, Any], str]:
        """Prepare data for API request, converting dict to model if needed.
        
        Args:
            data: Either a dictionary, model instance, or string
            model_class: The model class to use if data is a dictionary
            
        Returns:
            Dictionary prepared for API request or string if string data was provided
        """
        if isinstance(data, str):
            # Return string as is
            return data
        elif isinstance(data, dict) and model_class:
            # Convert dict to model instance
            model_instance = model_class.model_validate(data)
            return model_instance.model_dump(mode='json', by_alias=True, exclude_none=True)
        elif isinstance(data, ExaBaseModel):
            # Use model's dump method
            return data.model_dump(mode='json', by_alias=True, exclude_none=True)
        elif isinstance(data, dict):
            # Use dict directly
            return data
        else:
            raise TypeError(f"Expected dict, ExaBaseModel, or str, got {type(data)}")
        
    def _request_arguments(
        self,
        endpoint: str,
        data: Optional[Union[Dict[str, Any], ExaBaseModel, str]],
        headers: Optional[Dict[str, str]],
        options: Optional[Union[Dict[str, Any], ExaBaseModel]],
    ) -> Tuple[str, Optional[Union[Dict[str, Any], str]], Dict[str, Any]]:
        """Return the path, the payload and the header arguments of a request.

        The header arguments are empty when neither ``headers`` nor ``options``
        sets a header, so the parent client is called without ``headers``.
        """
        if isinstance(data, ExaBaseModel):
            data = data.model_dump(mode='json', by_alias=True, exclude_none=True)

        final_headers: Dict[str, str] = {}
        if options:
            # A RequestOptions model
            if hasattr(options, 'priority') or hasattr(options, 'headers'):
                if hasattr(options, 'priority') and options.priority:
                    final_headers['x-exa-websets-priority'] = options.priority
                if hasattr(options, 'headers') and options.headers:
                    final_headers.update(options.headers)
            elif isinstance(options, dict):
                if 'priority' in options:
                    final_headers['x-exa-websets-priority'] = options['priority']
                if 'headers' in options:
                    final_headers.update(options.get('headers', {}))
        if headers:
            final_headers.update(headers)

        path = "/websets/" + endpoint.removeprefix("/")
        return path, data, ({"headers": final_headers} if final_headers else {})


class WebsetsBaseClient(_WebsetsRequestPreparation):
    base_url: str
    """Base client for Exa API resources."""

    def request(self, endpoint: str, data: Optional[Union[Dict[str, Any], ExaBaseModel, str]] = None, 
                method: str = "POST", params: Optional[Dict[str, Any]] = None, 
                headers: Optional[Dict[str, str]] = None, options: Optional[Union[Dict[str, Any], ExaBaseModel]] = None, **extra: Unpack[ExtraRequestOptions]) -> Dict[str, Any]:
        """Make a request to the Exa API.
        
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
        return self._client.request(path, data=data, method=method, params=params, **header_arguments, **extra)
