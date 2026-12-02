"""Offline tests for the `warnings` array on /search responses and streams."""

from unittest.mock import patch

from exa_py import Exa
from exa_py import api as exa_api
from exa_py.api import SearchStreamChunk, SearchWarning

API_KEY = "test-key"

IGNORED_START = {
    "code": "IGNORED_FIELD",
    "path": "/startCrawlDate",
    "message": "startCrawlDate is no longer supported and is ignored. Remove it from the request.",
}

# The SSE payloads /search streams: text deltas, then one `results` event that
# carries `warnings`, then `done` and [DONE].
SEARCH_STREAM_LINES = [
    'data: {"requestId":"req-1","type":"text-delta","delta":"Hello",'
    '"choices":[{"index":0,"delta":{"role":"assistant","content":"Hello"},"finish_reason":null}]}',
    "",
    'data: {"requestId":"req-1","type":"results",'
    '"results":[{"url":"http://example.com","id":"1","title":"Example"}],'
    '"warnings":[{"code":"IGNORED_FIELD","path":"/startCrawlDate",'
    '"message":"startCrawlDate is no longer supported and is ignored. Remove it from the request."}]}',
    "",
    'data: {"requestId":"req-1","type":"done","output":null,"searchTime":12.5,"costDollars":{"total":0.007},'
    '"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}',
    "",
    "data: [DONE]",
]


class _FakeStreamResponse:
    def __init__(self, lines: list[str]):
        self._lines = lines
        self.status_code = 200
        self.text = ""

    def iter_lines(self):
        for line in self._lines:
            yield line.encode("utf-8")

    def close(self):
        return None


def test_parse_search_warnings_is_none_without_an_array():
    assert exa_api.parse_search_warnings(None) is None
    assert exa_api.parse_search_warnings({"code": "IGNORED_FIELD"}) is None


def test_parse_search_warnings_skips_malformed_items():
    raw = [
        IGNORED_START,
        "IGNORED_FIELD",
        {"code": "IGNORED_FIELD", "path": "/endCrawlDate"},
        {"code": 1, "path": "/endCrawlDate", "message": "m"},
    ]

    assert exa_api.parse_search_warnings(raw) == [SearchWarning(**IGNORED_START)]


def test_parse_search_warnings_keeps_unknown_codes():
    unknown = {"code": "SOME_FUTURE_CODE", "path": "/x", "message": "m"}

    assert exa_api.parse_search_warnings([unknown]) == [SearchWarning(**unknown)]


def test_stream_search_yields_warnings_chunk_offline():
    exa = Exa(API_KEY)

    with patch.object(
        exa, "request", return_value=_FakeStreamResponse(SEARCH_STREAM_LINES)
    ):
        stream = exa.stream_search("rust release notes")
        chunks = list(stream)

    assert chunks == [
        SearchStreamChunk(content="Hello"),
        SearchStreamChunk(warnings=[SearchWarning(**IGNORED_START)]),
    ]
    assert stream.cost_dollars == exa_api.CostDollars(total=0.007)


def test_stream_search_without_warnings_yields_text_only_offline():
    exa = Exa(API_KEY)
    lines = [
        'data: {"type":"text-delta","delta":"Hi","choices":[{"index":0,"delta":{"content":"Hi"},"finish_reason":null}]}',
        'data: {"type":"results","results":[]}',
        "data: [DONE]",
    ]

    with patch.object(exa, "request", return_value=_FakeStreamResponse(lines)):
        chunks = list(exa.stream_search("rust release notes"))

    assert chunks == [SearchStreamChunk(content="Hi")]
