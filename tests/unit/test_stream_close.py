"""A sync stream releases its connection when the caller stops reading early."""

import io
from unittest.mock import patch

import pytest
import requests

from exa_py import Exa

TEXT_DELTA = 'data: {"choices":[{"index":0,"delta":{"content":"partial"},"finish_reason":null}]}'


@pytest.mark.parametrize("method", ["stream_answer", "stream_search"])
def test_breaking_out_of_a_sync_stream_closes_its_connection(method):
    response = requests.Response()
    response.status_code = 200
    response.headers["content-type"] = "text/event-stream"
    response.raw = io.BytesIO(f"{TEXT_DELTA}\n\n{TEXT_DELTA}\n\ndata: [DONE]\n\n".encode())
    exa = Exa("test-key")
    with patch.object(exa, "request", return_value=response):
        stream = getattr(exa, method)("q")

    for _ in stream:
        break

    assert response.raw.closed, "the stream's connection was left open after break"
