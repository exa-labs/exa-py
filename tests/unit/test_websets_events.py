from unittest.mock import MagicMock

import pytest

from exa_py.websets.events.client import EventsClient
from exa_py.websets.types import EventType, UnknownEvent

# ============================================================================
# Fixtures
# ============================================================================


@pytest.fixture
def parent_mock():
    """Mock parent client."""
    mock = MagicMock()
    return mock

@pytest.fixture
def events_client(parent_mock):
    """Create EventsClient with mocked parent."""
    return EventsClient(parent_mock)

@pytest.fixture
def sample_webset_data():
    """Sample complete webset data for events."""
    return {
        "id": "ws_123",
        "object": "webset",
        "status": "idle",
        "dashboardUrl": "https://websets.exa.ai/websets/ws_123",
        "title": "Test Webset",
        "externalId": None,
        "searches": [],
        "enrichments": [],
        "monitors": [],
        "metadata": {},
        "createdAt": "2023-01-01T00:00:00Z",
        "updatedAt": "2023-01-01T00:00:00Z"
    }

@pytest.fixture
def sample_webset_item_data():
    """Sample complete webset item data for events."""
    return {
        "id": "item_456",
        "object": "webset_item",
        "source": "search",
        "sourceId": "search_123",
        "websetId": "ws_123",
        "properties": {
            "type": "company",
            "url": "https://example.com",
            "description": "Example company",
            "company": {
                "name": "Example Corp",
                "location": "San Francisco, CA"
            }
        },
        "evaluations": [],
        "enrichments": [],
        "createdAt": "2023-01-01T00:10:00Z",
        "updatedAt": "2023-01-01T00:10:00Z"
    }

@pytest.fixture
def sample_list_events_response(sample_webset_data, sample_webset_item_data):
    """Sample response for list events."""
    return {
        "data": [
            {
                "id": "event_123",
                "object": "event",
                "type": "webset.created",
                "createdAt": "2023-01-01T00:00:00Z",
                "data": sample_webset_data
            },
            {
                "id": "event_124",
                "object": "event",
                "type": "webset.idle",
                "createdAt": "2023-01-01T00:05:00Z",
                "data": sample_webset_data
            },
            {
                "id": "event_125",
                "object": "event",
                "type": "webset.item.created",
                "createdAt": "2023-01-01T00:10:00Z",
                "data": sample_webset_item_data
            }
        ],
        "hasMore": True,
        "nextCursor": "cursor_abc"
    }

@pytest.fixture
def sample_event_response(sample_webset_data):
    """Sample response for a single event."""
    return {
        "id": "event_123",
        "object": "event",
        "type": "webset.created",
        "createdAt": "2023-01-01T00:00:00Z",
        "data": sample_webset_data
    }

# ============================================================================
# EventsClient Tests
# ============================================================================

def test_list_events_basic(events_client, parent_mock, sample_list_events_response):
    """Test basic event listing."""
    parent_mock.request.return_value = sample_list_events_response

    result = events_client.list()

    # Verify the result
    assert len(result.data) == 3
    assert result.has_more is True
    assert result.next_cursor == "cursor_abc"
    assert result.data[0].type == "webset.created"
    assert result.data[1].type == "webset.idle"
    assert result.data[2].type == "webset.item.created"
    
    # Verify request was called correctly
    parent_mock.request.assert_called_once_with(
        "/websets/v0/events", 
        params={}, 
        method="GET",
        data=None
    )

def test_list_events_with_params(events_client, parent_mock, sample_list_events_response):
    """Test listing events with cursor, limit, and types."""
    parent_mock.request.return_value = sample_list_events_response

    events_client.list(
        cursor="cursor_xyz",
        limit=5,
        types=[EventType.webset_created, EventType.webset_idle]
    )

    # Verify request parameters
    parent_mock.request.assert_called_once_with(
        "/websets/v0/events",
        params={
            "cursor": "cursor_xyz",
            "limit": 5,
            "types": ["webset.created", "webset.idle"]
        },
        method="GET",
        data=None
    )


def test_get_event(events_client, parent_mock, sample_event_response):
    """Test getting a single event."""
    parent_mock.request.return_value = sample_event_response

    result = events_client.get("event_123")

    # Verify the result
    assert result.id == "event_123"
    assert result.type == "webset.created"
    
    # Verify request was called correctly
    parent_mock.request.assert_called_once_with(
        "/websets/v0/events/event_123",
        method="GET",
        data=None,
        params=None
    )

def test_get_event_different_types(events_client, parent_mock, sample_webset_data, sample_webset_item_data):
    """Test getting events of different types."""
    # Create sample search data
    sample_search_data = {
        "id": "search_123",
        "object": "webset_search",
        "websetId": "webset_123",
        "status": "completed",
        "query": "test query",
        "entity": {"type": "company"},
        "criteria": [],
        "count": 10,
        "behavior": "override",
        "progress": {"found": 10, "completion": 100.0},
        "metadata": {},
        "canceledAt": None,
        "canceledReason": None,
        "createdAt": "2023-01-01T00:00:00Z",
        "updatedAt": "2023-01-01T00:00:00Z"
    }
    
    event_types = [
        ("webset.deleted", "event_deleted", sample_webset_data),
        ("webset.idle", "event_idle", sample_webset_data),
        ("webset.paused", "event_paused", sample_webset_data),
        ("webset.item.enriched", "event_enriched", sample_webset_item_data),
        ("webset.search.created", "event_search_created", sample_search_data),
        ("webset.search.updated", "event_search_updated", sample_search_data),
        ("webset.search.canceled", "event_search_canceled", sample_search_data),
        ("webset.search.completed", "event_search_completed", sample_search_data),
    ]
    
    for event_type, event_id, event_data in event_types:
        response = {
            "id": event_id,
            "object": "event",
            "type": event_type,
            "createdAt": "2023-01-01T00:00:00Z",
            "data": event_data
        }
        parent_mock.request.return_value = response
        
        result = events_client.get(event_id)
        assert result.id == event_id
        assert result.type == event_type

def test_get_event_unknown_type(events_client, parent_mock):
    """Test getting an event with a type this SDK does not list keeps it as an UnknownEvent."""
    unknown_event = {
        "id": "event_unknown",
        "object": "event",
        "type": "unknown.type",
        "createdAt": "2023-01-01T00:00:00Z",
        "data": {}
    }
    parent_mock.request.return_value = unknown_event

    event = events_client.get("event_unknown")
    assert isinstance(event, UnknownEvent)
    assert event.type == "unknown.type"
    assert event.data == {}
