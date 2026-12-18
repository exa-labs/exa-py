"""Every search-style method builds its SearchResponse from the API payload the same way.

search, search_and_contents, get_contents, find_similar and find_similar_and_contents
each return a SearchResponse of Result objects, on both Exa and AsyncExa. This
pins every Result field, the response-level fields each endpoint keeps, and that a
field the SDK does not declare stays readable.
"""

import copy
import dataclasses
import pickle
from typing import Any, Dict, List, Optional, get_type_hints
from unittest.mock import AsyncMock, patch

import pytest

from exa_py import AsyncExa, Exa
from exa_py.api import (
    ApiWarning,
    CompanyEntity,
    ContentStatus,
    CostDollars,
    DeepSearchOutput,
    Result,
    ResultWithSummary,
    ResultWithText,
    ResultWithTextAndSummary,
    SearchNotice,
)

API_KEY = "test-key"

RAW_RESULT = {
    "url": "https://example.com/a",
    "id": "https://example.com/a",
    "title": "Example A",
    "score": 0.42,
    "publishedDate": "2025-01-02T00:00:00.000Z",
    "author": "Ada",
    "image": "https://example.com/a.png",
    "favicon": "https://example.com/favicon.ico",
    "subpages": [{"id": "https://example.com/a/1", "url": "https://example.com/a/1"}],
    "extras": {"links": ["https://example.com/b"], "imageLinks": ["https://example.com/c.png"]},
    "crawlDate": "2025-01-03T00:00:00.000Z",
    "snapshotAt": "2025-01-04T00:00:00.000Z",
    "text": "Body text",
    "summary": "A summary",
    "highlights": ["a highlight"],
    "highlightScores": [0.9],
    "entities": [
        {"id": "company-1", "type": "company", "version": 1, "properties": {"name": "Acme"}}
    ],
    "futureField": {"callerName": 1, "caller_name": 2},
}

RESPONSE = {
    "results": [RAW_RESULT],
    "resolvedSearchType": "neural",
    "autoDate": "2025-01-01",
    "context": "combined context",
    "output": {"content": "synthesized", "grounding": []},
    "costDollars": {"total": 0.005, "search": {"neural": 0.005}},
    "searchTime": 123.4,
    "warnings": [{"code": "IGNORED_FIELD", "path": "/foo", "message": "foo is ignored"}],
    "notices": [{"code": "RESTRICTIONS_RELAXED", "path": "/query", "message": "relaxed"}],
    "statuses": [{"id": "https://example.com/a", "status": "success", "source": "cached"}],
    "requestId": "req-123",
    "futureResponseField": "kept",
}

# Which response-level fields each endpoint reads from the payload.
SEARCH_FIELDS = {"context", "output", "warnings", "notices"}
ENDPOINTS = [
    ("search", "a query", SEARCH_FIELDS),
    ("search_and_contents", "a query", SEARCH_FIELDS),
    ("get_contents", ["https://example.com/a"], {"context", "statuses"}),
    ("find_similar", "https://example.com", set()),
    ("find_similar_and_contents", "https://example.com", {"context"}),
]

EXPECTED_OPTIONAL = {
    "context": "combined context",
    "output": DeepSearchOutput(content="synthesized", grounding=[]),
    "warnings": [ApiWarning(code="IGNORED_FIELD", path="/foo", message="foo is ignored")],
    "notices": [SearchNotice(code="RESTRICTIONS_RELAXED", path="/query", message="relaxed")],
    "statuses": [ContentStatus(id="https://example.com/a", status="success", source="cached")],
}


def test_subpage_type_matches_the_raw_dictionaries():
    assert get_type_hints(Result)["subpages"] == Optional[List[Dict[str, Any]]]


def assert_response(response, kept_fields):
    assert len(response.results) == 1
    result = response.results[0]
    assert isinstance(result, Result)
    assert result.url == "https://example.com/a"
    assert result.id == "https://example.com/a"
    assert result.title == "Example A"
    assert result.score == 0.42
    assert result.published_date == "2025-01-02T00:00:00.000Z"
    assert result.author == "Ada"
    assert result.image == "https://example.com/a.png"
    assert result.favicon == "https://example.com/favicon.ico"
    assert result.subpages == [{"id": "https://example.com/a/1", "url": "https://example.com/a/1"}]
    assert result.extras == {
        "links": ["https://example.com/b"],
        "image_links": ["https://example.com/c.png"],
    }
    assert result.crawl_date == "2025-01-03T00:00:00.000Z"
    assert result.snapshot_at == "2025-01-04T00:00:00.000Z"
    assert result.text == "Body text"
    assert result.summary == "A summary"
    assert result.highlights == ["a highlight"]
    assert result.highlight_scores == [0.9]
    assert result.entities is not None
    assert len(result.entities) == 1
    assert isinstance(result.entities[0], CompanyEntity)
    assert result.entities[0].id == "company-1"
    assert result.entities[0].properties.name == "Acme"
    # Only the field's own name is converted: keys inside its value can be the caller's data.
    assert result.model_extra == {"future_field": {"callerName": 1, "caller_name": 2}}
    assert result.future_field == {"callerName": 1, "caller_name": 2}

    assert response.resolved_search_type == "neural"
    assert response.auto_date == "2025-01-01"
    assert response.cost_dollars == CostDollars(total=0.005, search={"neural": 0.005})
    assert response.search_time == 123.4
    assert response.request_id == "req-123"
    for field, expected in EXPECTED_OPTIONAL.items():
        assert getattr(response, field) == (expected if field in kept_fields else None), field
    # A declared field an endpoint does not keep is not an undeclared one.
    assert response.model_extra == {"future_response_field": "kept"}
    assert response.future_response_field == "kept"


@pytest.mark.parametrize(("method", "arg", "kept_fields"), ENDPOINTS)
def test_sync_response_parsing(method, arg, kept_fields):
    exa = Exa(API_KEY)
    with patch.object(exa, "request", return_value=RESPONSE):
        response = getattr(exa, method)(arg)

    assert_response(response, kept_fields)


@pytest.mark.asyncio
@pytest.mark.parametrize(("method", "arg", "kept_fields"), ENDPOINTS)
async def test_async_response_parsing(method, arg, kept_fields):
    exa = AsyncExa(API_KEY)
    with patch.object(exa, "async_request", new=AsyncMock(return_value=RESPONSE)):
        response = await getattr(exa, method)(arg)

    assert_response(response, kept_fields)


@pytest.mark.parametrize(("method", "arg", "kept_fields"), ENDPOINTS)
def test_missing_optional_fields_parse_as_none(method, arg, kept_fields):
    exa = Exa(API_KEY)
    with patch.object(exa, "request", return_value={"results": [{"url": "https://example.com/a"}]}):
        response = getattr(exa, method)(arg)

    assert response.results[0].url == "https://example.com/a"
    assert response.results[0].entities is None
    assert response.results[0].crawl_date is None
    assert response.resolved_search_type is None
    assert response.auto_date is None
    assert response.cost_dollars is None
    assert response.search_time is None
    assert response.warnings is None
    assert response.request_id is None
    assert response.statuses == ([] if "statuses" in kept_fields else None)
    assert response.model_extra == {}
    assert response.results[0].model_extra == {}
    with pytest.raises(AttributeError):
        response.results[0].future_field


def test_undeclared_fields_survive_copying_and_asdict():
    exa = Exa(API_KEY)
    with patch.object(exa, "request", return_value=RESPONSE):
        result = exa.search("a query").results[0]

    assert copy.deepcopy(result) == result
    assert pickle.loads(pickle.dumps(result)) == result
    assert dataclasses.asdict(result)["model_extra"] == {
        "future_field": {"callerName": 1, "caller_name": 2}
    }


def test_result_stored_before_model_extra_existed_still_reads():
    stored = Result("https://example.com/a", "id-1")
    del stored.__dict__["model_extra"]

    assert stored.model_extra == {}
    assert dataclasses.asdict(stored)["model_extra"] == {}


@pytest.mark.parametrize("cls", [ResultWithText, ResultWithSummary, ResultWithTextAndSummary])
def test_every_result_class_can_be_replaced(cls):
    result = cls("https://example.com/a", "id-1", model_extra={"future_field": 1})

    assert dataclasses.replace(result, title="New").future_field == 1


def test_result_positional_arguments_keep_their_order():
    result = Result("https://example.com/a", "id-1", "Title", 0.1, None, None, None, None,
                    None, None, None, None, None, "Body text", "A summary")

    assert (result.title, result.text, result.summary) == ("Title", "Body text", "A summary")
    assert result.model_extra == {}
