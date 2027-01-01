from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, AsyncMock

from pydantic import AnyUrl
import pytest

from exa_py.websets import client as websets_client_module
from exa_py.websets.client import WebsetsClient, AsyncWebsetsClient
from exa_py.api import snake_to_camel, camel_to_snake, to_camel_case, to_snake_case
from exa_py.websets.types import (
    UpdateWebsetRequest,
    CreateWebsetParameters,
    CreateWebsetParametersSearch,
    CreateWebsetSearchParameters,
    CreateEnrichmentParameters,
    Format,
)

# ============================================================================
# Fixtures
# ============================================================================


@pytest.fixture
def parent_mock():
    """Create a mock parent client."""
    return MagicMock()


@pytest.fixture
def websets_client(parent_mock):
    """Create a WebsetsClient instance with mock parent."""
    return WebsetsClient(parent_mock)

@pytest.fixture
def items_client(websets_client):
    """Create an items client instance."""
    return websets_client.items

# ============================================================================
# Async Fixtures
# ============================================================================

@pytest.fixture
def async_parent_mock():
    """Create a mock async parent client."""
    mock = MagicMock()
    mock.async_request = AsyncMock()
    return mock


@pytest.fixture
def async_websets_client(async_parent_mock):
    """Create an AsyncWebsetsClient instance with mock parent."""
    return AsyncWebsetsClient(async_parent_mock)

@pytest.fixture
def async_items_client(async_websets_client):
    """Create an async items client instance."""
    return async_websets_client.items

@pytest.fixture
def sample_webset_data():
    """Sample webset data for testing."""
    return {
        "id": "ws_123",
        "object": "webset",
        "status": "idle",
        "dashboardUrl": "https://websets.exa.ai/websets/ws_123",
        "title": "Test Webset",
        "externalId": "test-id",
        "createdAt": "2023-01-01T00:00:00Z",
        "updatedAt": "2023-01-01T00:00:00Z",
        "searches": [],
        "enrichments": [],
        "monitors": []
    }

@pytest.fixture
def sample_webset_items_data():
    """Sample webset items data for testing."""
    return {
        "data": [
            {
                "id": "item_123",
                "object": "webset_item",
                "source": "search",
                "sourceId": "search_123",
                "websetId": "ws_123",
                "properties": {
                    "type": "company",
                    "url": "https://example.com",
                    "description": "This is a test description",
                    "company": {
                        "name": "Example Company",
                        "logoUrl": "https://example.com/logo.png",
                    }
                },
                "evaluations": [],
                "enrichments": [],
                "createdAt": "2023-01-01T00:00:00Z",
                "updatedAt": "2023-01-01T00:00:00Z"
            }
        ],
        "hasMore": False,
        "nextCursor": None
    }

# ============================================================================
# Case Conversion Tests
# ============================================================================

@pytest.mark.parametrize("input,expected", [
    ("test_case", "testCase"),
    ("single", "single"),
    ("schema_", "$schema"),
    ("not_", "not"),
])
def test_snake_to_camel(input, expected):
    """Test snake_case to camelCase conversion."""
    assert snake_to_camel(input) == expected

@pytest.mark.parametrize("input,expected", [
    ("testCase", "test_case"),
    ("single", "single"),
])
def test_camel_to_snake(input, expected):
    """Test camelCase to snake_case conversion."""
    assert camel_to_snake(input) == expected

def test_dict_to_camel_case():
    """Test converting dictionary keys from snake_case to camelCase."""
    snake_dict = {
        "test_key": "value",
        "nested_dict": {
            "inner_key": 123,
            "another_key": True
        },
        "normal_key": None
    }
    
    expected = {
        "testKey": "value",
        "nestedDict": {
            "innerKey": 123,
            "anotherKey": True
        }
    }
    
    assert to_camel_case(snake_dict) == expected

def test_dict_to_snake_case():
    """Test converting dictionary keys from camelCase to snake_case."""
    camel_dict = {
        "testKey": "value",
        "nestedDict": {
            "innerKey": 123,
            "anotherKey": True
        }
    }
    
    expected = {
        "test_key": "value",
        "nested_dict": {
            "inner_key": 123,
            "another_key": True
        }
    }
    
    assert to_snake_case(camel_dict) == expected

def test_request_body_case_conversion(websets_client, parent_mock):
    """Test that request body fields are converted from snake_case to camelCase."""
    mock_response = {
        "id": "ws_123",
        "object": "webset",
        "status": "idle",
        "dashboardUrl": "https://websets.exa.ai/websets/ws_123",
        "title": "Test Webset",
        "externalId": "test-id",
        "createdAt": "2023-01-01T00:00:00Z",
        "updatedAt": "2023-01-01T00:00:00Z",
        "searches": [],
        "enrichments": [],
        "monitors": []
    }
    
    parent_mock.request.return_value = mock_response
    
    request = CreateWebsetParameters(
        external_id="test-id",
        search=CreateWebsetParametersSearch(
            query="test query",
            count=10,
            max_people_per_company=2
        ),
        metadata={"snake_case_key": "value"}
    )
    
    websets_client.create(params=request)
    
    actual_data = parent_mock.request.call_args[1]['data']
    assert actual_data == {
        "search": {
            "query": "test query",
            "count": 10,
            "maxPeoplePerCompany": 2
        },
        "externalId": "test-id",  # This should be camelCase in the request
        "metadata": {"snake_case_key": "value"}  # metadata preserved original case
    }

def test_response_case_conversion(websets_client, parent_mock):
    """Test that API response fields are converted from camelCase to snake_case."""
    mock_response = {
        "id": "ws_123",
        "object": "webset",
        "status": "idle",
        "dashboardUrl": "https://websets.exa.ai/websets/ws_123",
        "title": "Test Webset",
        "externalId": "test-id",
        "createdAt": "2023-01-01T00:00:00Z",
        "updatedAt": "2023-01-01T00:00:00Z",
        "searches": [],
        "enrichments": [],
        "monitors": []
    }
    
    parent_mock.request.return_value = mock_response
    result = websets_client.get(id="ws_123")
    
    assert result.external_id == "test-id"
    assert result.created_at == datetime(2023, 1, 1, tzinfo=timezone.utc)


def test_metadata_case_preservation(websets_client, parent_mock):
    """Metadata keys keep their case in the request and the response."""
    metadata = {
        "snake_case_key": "value",
        "camelCaseKey": "value",
        "UPPER_CASE": "value",
        "mixed_Case_Key": "value",
    }
    parent_mock.request.return_value = {
        "id": "ws_123",
        "object": "webset",
        "status": "idle",
        "dashboardUrl": "https://websets.exa.ai/websets/ws_123",
        "title": "Test Webset",
        "metadata": metadata,
        "externalId": "test-id",
        "searches": [],
        "enrichments": [],
        "monitors": [],
        "createdAt": "2023-01-01T00:00:00Z",
        "updatedAt": "2023-01-01T00:00:00Z"
    }

    result = websets_client.update(id="ws_123", params=UpdateWebsetRequest(metadata=metadata))

    assert result.metadata == metadata
    assert parent_mock.request.call_args[1]['data']["metadata"] == metadata

def test_nested_property_case_conversion(items_client, parent_mock):
    """Test that nested property fields follow proper case conversion rules."""
    mock_response = {
        "data": [{
            "id": "item_123",
            "object": "webset_item",
            "source": "search",
            "sourceId": "search_123",
            "websetId": "ws_123",
            "properties": {
                "type": "company",
                "url": "https://example.com",
                "description": "This is a test description",
                "company": {
                    "name": "Example Company",
                    "logoUrl": "https://example.com/logo.png",
                }
            },
            "evaluations": [],
            "enrichments": [],
            "createdAt": "2023-01-01T00:00:00Z",
            "updatedAt": "2023-01-01T00:00:00Z"
        }],
        "hasMore": False,
        "nextCursor": None
    }
    
    parent_mock.request.return_value = mock_response
    result = items_client.list(webset_id="ws_123", limit=10)
    
    assert result.data[0].properties.company.logo_url == AnyUrl("https://example.com/logo.png")


def test_dict_and_model_parameter_support(websets_client, parent_mock):
    """Test that client methods accept both dictionaries and model instances."""
    from exa_py.websets.types import CreateWebsetParameters, Format
    
    # Set up mock response
    mock_response = {
        "id": "ws_123",
        "object": "webset",
        "status": "idle",
        "dashboardUrl": "https://websets.exa.ai/websets/ws_123",
        "title": "Test Webset",
        "externalId": None,
        "createdAt": "2023-01-01T00:00:00Z",
        "updatedAt": "2023-01-01T00:00:00Z",
        "searches": [],
        "enrichments": [],
        "monitors": []
    }
    parent_mock.request.return_value = mock_response
    
    # Test with a model instance
    model_params = CreateWebsetParameters(
        search={
            "query": "Test query",
            "count": 10
        },
        enrichments=[{
            "description": "Test enrichment",
            "format": Format.text
        }]
    )
    websets_client.create(params=model_params)

    # An equivalent dictionary
    dict_params = {
        "search": {
            "query": "Test query",
            "count": 10
        },
        "enrichments": [{
            "description": "Test enrichment",
            "format": "text"
        }]
    }
    websets_client.create(params=dict_params)

    expected = {
        "search": {"query": "Test query", "count": 10},
        "enrichments": [{"description": "Test enrichment", "format": "text"}],
    }
    assert [call[1]["data"] for call in parent_mock.request.call_args_list] == [expected, expected]

def test_webhook_attempts_list(websets_client, parent_mock):
    """Test that the WebhookAttemptsClient.list method works correctly."""
    # Mock response for webhook attempts
    mock_response = {
        "data": [{
            "id": "attempt_123",
            "object": "webhook_attempt",
            "eventId": "event_123",
            "eventType": "webset.created",
            "webhookId": "webhook_123",
            "url": "https://example.com/webhook",
            "successful": True,
            "responseHeaders": {"content-type": "application/json"},
            "responseBody": '{"status": "ok"}',
            "responseStatusCode": 200,
            "attempt": 1,
            "attemptedAt": "2023-01-01T00:00:00Z"
        }],
        "hasMore": False,
        "nextCursor": None
    }
    
    parent_mock.request.return_value = mock_response
    
    # Test without optional parameters
    result = websets_client.webhooks.attempts.list(webhook_id="webhook_123")
    
    parent_mock.request.assert_called_with(
        "/websets/v0/webhooks/webhook_123/attempts",
        params={},
        method="GET",
        data=None
    )
    
    assert len(result.data) == 1
    assert result.data[0].id == "attempt_123"
    assert result.data[0].event_type == "webset.created"
    assert result.data[0].successful is True
    
    # Reset mock and test with all optional parameters
    parent_mock.request.reset_mock()
    parent_mock.request.return_value = mock_response
    
    result = websets_client.webhooks.attempts.list(
        webhook_id="webhook_123",
        cursor="cursor_value",
        limit=10,
        event_type="webset.created"
    )
    
    parent_mock.request.assert_called_with(
        "/websets/v0/webhooks/webhook_123/attempts",
        params={"cursor": "cursor_value", "limit": 10, "eventType": "webset.created"},
        method="GET",
        data=None
    )


# ============================================================================
# Async Tests - Comprehensive Coverage
# ============================================================================


@pytest.mark.asyncio
async def test_async_websets_client_create(async_websets_client, async_parent_mock, sample_webset_data):
    """Test async webset creation."""
    async_parent_mock.async_request.return_value = sample_webset_data
    
    params = CreateWebsetParameters(
        external_id="test-id",
        search=CreateWebsetParametersSearch(query="test query", count=10)
    )
    
    result = await async_websets_client.create(params=params)
    
    # Verify the call was made with correct endpoint and method
    call_args = async_parent_mock.async_request.call_args
    assert call_args[0][0] == "/websets/v0/websets"
    assert call_args[1]["method"] == "POST"
    assert call_args[1]["params"] is None
    # Data should be converted to dict
    assert isinstance(call_args[1]["data"], dict)
    assert call_args[1]["data"]["externalId"] == "test-id"
    assert result.id == "ws_123"
    assert result.external_id == "test-id"

@pytest.mark.asyncio
async def test_async_websets_client_get_with_expand(async_websets_client, async_parent_mock, sample_webset_data):
    """Test async webset retrieval with expand parameter."""
    async_parent_mock.async_request.return_value = sample_webset_data
    
    result = await async_websets_client.get(id="ws_123", expand=["items"])
    
    async_parent_mock.async_request.assert_called_once_with(
        "/websets/v0/websets/ws_123",
        params={"expand": ["items"]},
        method="GET",
        data=None
    )
    assert result.id == "ws_123"

@pytest.mark.asyncio
async def test_async_websets_client_update(async_websets_client, async_parent_mock, sample_webset_data):
    """Test async webset update."""
    updated_data = {**sample_webset_data, "status": "running"}
    async_parent_mock.async_request.return_value = updated_data
    
    params = UpdateWebsetRequest(metadata={"updated": "true"})
    result = await async_websets_client.update(id="ws_123", params=params)
    
    # Verify the call was made with correct endpoint and method  
    call_args = async_parent_mock.async_request.call_args
    assert call_args[0][0] == "/websets/v0/websets/ws_123"
    assert call_args[1]["method"] == "POST"
    assert call_args[1]["params"] is None
    # Data should be converted to dict
    assert isinstance(call_args[1]["data"], dict)
    assert call_args[1]["data"]["metadata"]["updated"] == "true"
    assert result.id == "ws_123"

@pytest.mark.asyncio
async def test_async_websets_client_delete(async_websets_client, async_parent_mock, sample_webset_data):
    """Test async webset deletion."""
    async_parent_mock.async_request.return_value = sample_webset_data
    
    result = await async_websets_client.delete(id="ws_123")
    
    async_parent_mock.async_request.assert_called_once_with(
        "/websets/v0/websets/ws_123",
        method="DELETE",
        data=None,
        params=None
    )
    assert result.id == "ws_123"

@pytest.mark.asyncio
async def test_async_websets_client_cancel(async_websets_client, async_parent_mock, sample_webset_data):
    """Test async webset cancellation."""
    async_parent_mock.async_request.return_value = sample_webset_data
    
    result = await async_websets_client.cancel(id="ws_123")
    
    async_parent_mock.async_request.assert_called_once_with(
        "/websets/v0/websets/ws_123/cancel",
        method="POST",
        data=None,
        params=None
    )
    assert result.id == "ws_123"


@pytest.mark.asyncio
async def test_async_items_client_list(async_items_client, async_parent_mock, sample_webset_items_data):
    """Test async items listing."""
    async_parent_mock.async_request.return_value = sample_webset_items_data
    
    result = await async_items_client.list(
        webset_id="ws_123", 
        cursor="test_cursor", 
        limit=10, 
        source_id="search_123"
    )
    
    async_parent_mock.async_request.assert_called_once_with(
        "/websets/v0/websets/ws_123/items",
        params={"cursor": "test_cursor", "limit": 10, "sourceId": "search_123"},
        method="GET",
        data=None
    )
    assert len(result.data) == 1
    assert result.data[0].id == "item_123"
    assert result.data[0].properties.company.logo_url == AnyUrl("https://example.com/logo.png")


@pytest.mark.asyncio
async def test_async_items_client_get(async_items_client, async_parent_mock, sample_webset_items_data):
    """Test async item retrieval."""
    item_data = sample_webset_items_data["data"][0]
    async_parent_mock.async_request.return_value = item_data
    
    result = await async_items_client.get(webset_id="ws_123", id="item_123")
    
    async_parent_mock.async_request.assert_called_once_with(
        "/websets/v0/websets/ws_123/items/item_123",
        method="GET",
        data=None,
        params=None
    )
    assert result.id == "item_123"

@pytest.mark.asyncio
async def test_async_items_client_delete(async_items_client, async_parent_mock, sample_webset_items_data):
    """Test async item deletion."""
    item_data = sample_webset_items_data["data"][0]
    async_parent_mock.async_request.return_value = item_data
    
    result = await async_items_client.delete(webset_id="ws_123", id="item_123")
    
    async_parent_mock.async_request.assert_called_once_with(
        "/websets/v0/websets/ws_123/items/item_123",
        method="DELETE",
        data=None,
        params=None
    )
    assert result.id == "item_123"

class _FakeClock:
    """Event-loop time that moves only when the code under test sleeps."""

    def __init__(self):
        self.now = 0.0
        self.sleeps = []

    def time(self):
        return self.now

    async def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


@pytest.fixture
def fake_clock(monkeypatch):
    """Run AsyncWebsetsClient.wait_until_idle on a fake clock instead of real sleeps."""
    clock = _FakeClock()
    monkeypatch.setattr(
        websets_client_module,
        "asyncio",
        SimpleNamespace(get_event_loop=lambda: clock, sleep=clock.sleep),
    )
    return clock


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("statuses", "sleeps"),
    [(["idle"], []), (["running", "idle"], [2])],
    ids=["already-idle", "idle-after-one-poll"],
)
async def test_async_wait_until_idle_polls_until_idle(
    async_websets_client, async_parent_mock, sample_webset_data, fake_clock, statuses, sleeps
):
    async_parent_mock.async_request.side_effect = [
        {**sample_webset_data, "status": status} for status in statuses
    ]

    result = await async_websets_client.wait_until_idle("ws_123", timeout=10, poll_interval=2)

    assert result.status == "idle"
    assert fake_clock.sleeps == sleeps


@pytest.mark.parametrize(("timeout", "poll_interval", "sleeps"), [
    (1, 5, [1]), (3, 1, [1, 1, 1]), (0, 5, []),
])
def test_wait_until_idle_stops_polling_at_deadline(
    websets_client, parent_mock, sample_webset_data, monkeypatch,
    timeout, poll_interval, sleeps,
):
    clock = _FakeClock()

    def sleep(seconds):
        clock.sleeps.append(seconds)
        clock.now += seconds

    monkeypatch.setattr(
        websets_client_module, "time",
        SimpleNamespace(time=clock.time, monotonic=clock.time, sleep=sleep),
    )
    parent_mock.request.return_value = {**sample_webset_data, "status": "running"}

    with pytest.raises(TimeoutError, match=f"did not become idle within {timeout} seconds"):
        websets_client.wait_until_idle("ws_123", timeout=timeout, poll_interval=poll_interval)

    assert clock.sleeps == sleeps
    assert clock.now == timeout
    assert parent_mock.request.call_count == max(1, len(sleeps))


@pytest.mark.asyncio
@pytest.mark.parametrize(("timeout", "poll_interval", "sleeps"), [
    (1, 5, [1]), (3, 1, [1, 1, 1]), (0, 5, []),
])
async def test_async_wait_until_idle_stops_polling_at_deadline(
    async_websets_client, async_parent_mock, sample_webset_data, fake_clock,
    timeout, poll_interval, sleeps,
):
    async_parent_mock.async_request.return_value = {**sample_webset_data, "status": "running"}

    with pytest.raises(TimeoutError, match=f"did not become idle within {timeout} seconds"):
        await async_websets_client.wait_until_idle("ws_123", timeout=timeout, poll_interval=poll_interval)

    assert fake_clock.sleeps == sleeps
    assert fake_clock.now == timeout
    assert async_parent_mock.async_request.await_count == max(1, len(sleeps))


@pytest.mark.asyncio
async def test_async_searches_client_create(async_websets_client, async_parent_mock):
    """Test async searches client creation."""
    search_response = {
        "id": "search_123",
        "object": "webset_search",
        "websetId": "ws_123",
        "status": "running",
        "query": "test query",
        "criteria": [],
        "count": 10,
        "maxPeoplePerCompany": 2,
        "progress": {"total": 100, "completed": 0, "found": 5, "completion": 0.0},
        "createdAt": "2023-01-01T00:00:00Z",
        "updatedAt": "2023-01-01T00:00:00Z"
    }
    async_parent_mock.async_request.return_value = search_response
    
    params = CreateWebsetSearchParameters(
        query="test query",
        count=10,
        max_people_per_company=2,
    )
    result = await async_websets_client.searches.create(webset_id="ws_123", params=params)

    expected_data = {
        "query": "test query",
        "count": 10,
        "maxPeoplePerCompany": 2,
        "behavior": "override",
    }
    
    async_parent_mock.async_request.assert_called_once_with(
        "/websets/v0/websets/ws_123/searches",
        data=expected_data,
        method="POST",
        params=None
    )
    assert result.id == "search_123"
    assert result.max_people_per_company == 2
    assert result.query == "test query"

@pytest.mark.asyncio
async def test_async_enrichments_client_create(async_websets_client, async_parent_mock):
    """Test async enrichments client creation."""
    enrichment_response = {
        "id": "enrichment_123",
        "object": "webset_enrichment",
        "websetId": "ws_123",
        "status": "pending",
        "description": "Test enrichment",
        "format": "text",
        "createdAt": "2023-01-01T00:00:00Z",
        "updatedAt": "2023-01-01T00:00:00Z"
    }
    async_parent_mock.async_request.return_value = enrichment_response
    
    params = CreateEnrichmentParameters(description="Test enrichment", format=Format.text)
    result = await async_websets_client.enrichments.create(webset_id="ws_123", params=params)
    
    # Verify the call was made with correct endpoint and method
    call_args = async_parent_mock.async_request.call_args
    assert call_args[0][0] == "/websets/v0/websets/ws_123/enrichments"
    assert call_args[1]["method"] == "POST"
    assert call_args[1]["params"] is None
    # Data should be converted to dict
    assert isinstance(call_args[1]["data"], dict)
    assert call_args[1]["data"]["description"] == "Test enrichment"
    assert call_args[1]["data"]["format"] == "text"
    assert result.id == "enrichment_123"
    assert result.description == "Test enrichment"
