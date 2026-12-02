"""Websets request options reach the API as headers."""

import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from exa_py import AsyncExa, Exa
from exa_py.websets.types import RequestOptions, WebsetSearchBehavior

WEBSET = {
    "id": "test_webset_id",
    "object": "webset",
    "status": "idle",
    "dashboardUrl": "https://websets.exa.ai/websets/test_webset_id",
    "title": "Test Webset",
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z",
    "searches": [],
    "enrichments": [],
    "monitors": [],
}

SEARCH = {
    "id": "test_search_id",
    "object": "webset_search",
    "webset_id": "test_webset_id",
    "status": "running",
    "query": "test search query",
    "criteria": [],
    "count": 5,
    "progress": {"found": 0, "total": 5, "completion": 0.0},
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z",
}

CREATE_WEBSET = {"search": {"query": "test query", "count": 10}}


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ({"priority": "low"}, {"x-exa-websets-priority": "low"}),
        (RequestOptions(priority="high"), {"x-exa-websets-priority": "high"}),
        (
            {"priority": "medium", "headers": {"x-custom-header": "custom-value"}},
            {"x-exa-websets-priority": "medium", "x-custom-header": "custom-value"},
        ),
        (
            {"headers": {"x-exa-websets-priority": "high", "x-custom-header": "custom-value"}},
            {"x-exa-websets-priority": "high", "x-custom-header": "custom-value"},
        ),
    ],
    ids=["priority", "request-options", "priority-and-headers", "headers-only"],
)
def test_webset_create_sends_its_options_as_headers(options, expected):
    exa = Exa(api_key="test_api_key")
    with patch.object(exa, "request", return_value=WEBSET) as request:
        exa.websets.create(CREATE_WEBSET, options=options)

    assert request.call_args.kwargs["headers"] == expected


@pytest.mark.parametrize(
    "options",
    [None, {"priority": "low", "headers": {"x-custom-header": "custom-value"}}],
    ids=["no-options", "priority-and-headers"],
)
def test_async_webset_create_sends_the_request_the_sync_client_sends(options):
    exa = Exa(api_key="test_api_key")
    with patch.object(exa, "request", return_value=WEBSET) as request:
        exa.websets.create(CREATE_WEBSET, options=options)

    async_exa = AsyncExa(api_key="test_api_key")
    with patch.object(async_exa, "async_request", AsyncMock(return_value=WEBSET)) as async_request:
        asyncio.run(async_exa.websets.create(CREATE_WEBSET, options=options))

    assert async_request.call_args == request.call_args


def test_search_create_sends_its_priority_as_a_header():
    exa = Exa(api_key="test_api_key")
    with patch.object(exa, "request", return_value=SEARCH) as request:
        exa.websets.searches.create(
            "test_webset_id",
            {
                "query": "test search query",
                "count": 5,
                "behavior": WebsetSearchBehavior.override.value,
            },
            options={"priority": "medium"},
        )

    assert request.call_args.kwargs["headers"] == {"x-exa-websets-priority": "medium"}


def test_a_request_without_options_sends_no_headers():
    exa = Exa(api_key="test_api_key")
    with patch.object(exa, "request", return_value=WEBSET) as request:
        exa.websets.create(CREATE_WEBSET)

    assert request.call_args.kwargs.get("headers") is None
