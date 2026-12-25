"""The sync and async clients turn the same event stream into the same chunks."""

from typing import AsyncIterator, List
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from exa_py import AsyncExa, Exa
from exa_py.api import AnswerResult, StreamChunk

LINES = [
    'data: {"choices":[{"index":0,"delta":{"content":"Paris"},"finish_reason":null}]}',
    "",
    "data: 1",
    'data:{"choices":[{"delta":{"content":"!"}}]}',
    'data: {"citations":[{"id":"1","url":"https://a.example","title":"A","publishedDate":"2026-01-01"}]}',
    "data: not json",
    'data: {"warnings":[{"code":"IGNORED_FIELD","path":"/x","message":"x is ignored."}]}',
    "data: [DONE]",
]
CITATION = AnswerResult(
    id="1", url="https://a.example", title="A", published_date="2026-01-01"
)


def _sync_chunks(method: str) -> List[StreamChunk]:
    raw = MagicMock(status_code=200, headers={"content-type": "text/event-stream"})
    raw.iter_lines.return_value = [line.encode() for line in LINES]
    exa = Exa("test-key")
    with patch.object(exa, "request", return_value=raw):
        return list(getattr(exa, method)("q"))


async def _async_chunks(method: str) -> List[StreamChunk]:
    async def lines() -> AsyncIterator[str]:
        for line in LINES:
            yield line

    raw = MagicMock(
        status_code=200,
        headers={"content-type": "text/event-stream"},
        aiter_lines=lines,
        aclose=AsyncMock(),
    )
    ax = AsyncExa("test-key")
    with patch.object(ax, "async_request", new=AsyncMock(return_value=raw)):
        return [chunk async for chunk in await getattr(ax, method)("q")]


@pytest.mark.asyncio
@pytest.mark.filterwarnings("ignore::UserWarning")
@pytest.mark.parametrize("method", ["stream_answer", "stream_search"])
async def test_sync_and_async_streams_yield_the_same_chunks(method: str) -> None:
    sync = _sync_chunks(method)

    assert [(c.content, c.citations) for c in sync[:3]] == [
        ("Paris", None),
        ("!", None),
        (None, [CITATION]),
    ]
    assert sync == await _async_chunks(method)
