"""`decisions` on search: sent and returned with caller-chosen keys unchanged.

Question names and option keys are the caller's data. The SDK converts its own
option names from snake_case to camelCase, so these tests send names such as
``is_public`` and option keys such as ``mid_market`` through a local server and
check the bytes on the wire and the parsed answers keep them exactly. A request
with ``decisions`` carries no ``Exa-Beta`` header.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, List

import pytest

from exa_py import AsyncExa, Exa
from exa_py.api import (
    DecisionChoiceAnswer,
    DecisionNoulAnswer,
    DecisionRefusal,
    DecisionScoreAnswer,
    DecisionUnknownAnswer,
    Decisions,
    SearchDecisions,
    SearchStreamChunk,
    parse_search_decisions,
)

API_KEY = "test-key"
CLIENTS = ["sync", "async"]

DECISIONS: Decisions = {
    "decision_prompt": "Prefer the company's own filings.",
    "questions": {
        "is_public": {
            "type": "noul",
            "instructions": "Is the company publicly traded?",
            "criteria": {"true": "Listed on an exchange.", "false": "Privately held."},
        },
        "market_segment": {
            "type": "choice",
            "instructions": "Which segment does the company sell to?",
            "criteria": {
                "mid_market": "Companies with 100 to 1,000 employees.",
                "enterprise_large": "Companies with more than 1,000 employees.",
                "smallBusiness": "Companies with fewer than 100 employees.",
            },
        },
        "docs-depth": {
            "type": "score",
            "instructions": "How thoroughly do the sources document the API?",
            "criteria": ["Not documented", "Mentioned", "Fully documented"],
        },
        "has_cli": {"type": "noul", "instructions": "Does it offer an official CLI?"},
    },
}

WIRE_DECISIONS = {
    "decisionPrompt": DECISIONS["decision_prompt"],
    "questions": DECISIONS["questions"],
}

ANSWERS = {
    "answers": {
        "is_public": {"type": "noul", "noul": 0.9812},
        "market_segment": {
            "type": "choice",
            "choice": "mid_market",
            "probabilities": {
                "mid_market": 0.7,
                "enterprise_large": 0.2,
                "smallBusiness": 0.1,
            },
            "confidence": 0.82,
        },
        "docs-depth": {
            "type": "score",
            "score": 1.94,
            "legend": {"0": "Not documented", "1": "Mentioned", "2": "Fully documented"},
            "probabilities": {"0": 0, "1": 0.06, "2": 0.94},
            "confidence": 0.9,
        },
        "has_cli": {"type": "refusal"},
    }
}

EXPECTED = SearchDecisions(
    answers={
        "is_public": DecisionNoulAnswer(noul=0.9812),
        "market_segment": DecisionChoiceAnswer(
            choice="mid_market",
            probabilities={"mid_market": 0.7, "enterprise_large": 0.2, "smallBusiness": 0.1},
            confidence=0.82,
        ),
        "docs-depth": DecisionScoreAnswer(
            score=1.94,
            legend={"0": "Not documented", "1": "Mentioned", "2": "Fully documented"},
            probabilities={"0": 0, "1": 0.06, "2": 0.94},
            confidence=0.9,
        ),
        "has_cli": DecisionRefusal(),
    }
)

SEARCH_RESPONSE = {
    "requestId": "req-1",
    "results": [{"id": "https://example.com", "url": "https://example.com", "title": "Example"}],
    "decisions": ANSWERS,
}


class _Server:
    """A local API server that records each raw request body and Exa-Beta header and answers with a set reply."""

    def __init__(self) -> None:
        self.bodies: List[bytes] = []
        self.betas: List[Any] = []
        self.content_type = "application/json"
        self.body = b""
        server = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self):
                server.bodies.append(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                server.betas.append(self.headers.get("Exa-Beta"))
                self.send_response(200)
                self.send_header("Content-Type", server.content_type)
                self.send_header("Content-Length", str(len(server.body)))
                self.end_headers()
                self.wfile.write(server.body)
                self.wfile.flush()

            def log_message(self, format: str, *args: object) -> None:
                pass

        self._http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._http.daemon_threads = True
        self.url = f"http://127.0.0.1:{self._http.server_address[1]}"
        threading.Thread(target=self._http.serve_forever, daemon=True).start()

    def reply_json(self, payload: Any) -> None:
        self.content_type = "application/json"
        self.body = json.dumps(payload).encode("utf-8")

    def reply_events(self, events: List[Any]) -> None:
        self.content_type = "text/event-stream"
        self.body = "".join(f"data: {json.dumps(event)}\n\n" for event in events).encode("utf-8")

    def sent(self) -> Any:
        """The decoded body of the only request received."""
        assert len(self.bodies) == 1
        return json.loads(self.bodies[0])

    def close(self) -> None:
        self._http.shutdown()
        self._http.server_close()


@pytest.fixture
def server():
    api = _Server()
    try:
        yield api
    finally:
        api.close()


async def _call(client: str, base_url: str, method: str, **kwargs: Any) -> Any:
    """Call `method` with the sync or async client. A stream is read whole into its chunks."""
    if client == "sync":
        result = getattr(Exa(API_KEY, base_url=base_url), method)("q", **kwargs)
        return list(result) if method == "stream_search" else result
    async with AsyncExa(API_KEY, api_base=base_url) as exa:
        result = await getattr(exa, method)("q", **kwargs)
        return [chunk async for chunk in result] if method == "stream_search" else result


@pytest.mark.asyncio
@pytest.mark.parametrize("client", CLIENTS)
async def test_search_sends_decisions_unchanged_and_parses_the_answers(server, client):
    server.reply_json(SEARCH_RESPONSE)

    response = await _call(
        client,
        server.url,
        "search",
        type="lite",
        decisions=DECISIONS,
        output_schema={"type": "text"},
        system_prompt="Prefer official sources",
    )

    sent = server.sent()
    assert server.betas == [None]
    assert sent["decisions"] == WIRE_DECISIONS
    assert "decision_prompt" in DECISIONS
    assert list(sent["decisions"]) == ["decisionPrompt", "questions"]
    assert list(sent["decisions"]["questions"]) == [
        "is_public",
        "market_segment",
        "docs-depth",
        "has_cli",
    ]
    assert list(sent["decisions"]["questions"]["market_segment"]["criteria"]) == [
        "mid_market",
        "enterprise_large",
        "smallBusiness",
    ]
    assert sent["systemPrompt"] == "Prefer official sources"
    assert sent["outputSchema"] == {"type": "text"}
    assert response.decisions == EXPECTED


@pytest.mark.asyncio
@pytest.mark.parametrize("client", CLIENTS)
async def test_search_and_contents_sends_decisions_unchanged(server, client):
    server.reply_json(SEARCH_RESPONSE)

    with pytest.warns(DeprecationWarning):
        response = await _call(
            client,
            server.url,
            "search_and_contents",
            decisions=DECISIONS,
        )

    assert server.betas == [None]
    assert server.sent()["decisions"] == WIRE_DECISIONS
    assert response.decisions == EXPECTED


@pytest.mark.asyncio
@pytest.mark.parametrize("client", CLIENTS)
async def test_search_without_decisions_leaves_them_out(server, client):
    server.reply_json({"results": []})

    response = await _call(client, server.url, "search")

    assert "decisions" not in server.sent()
    assert server.betas == [None]
    assert response.decisions is None


@pytest.mark.asyncio
@pytest.mark.parametrize("client", CLIENTS)
async def test_stream_search_yields_the_decisions_of_the_done_chunk(server, client):
    server.reply_events(
        [
            {"type": "text-delta", "delta": "Hi", "choices": [{"delta": {"content": "Hi"}}]},
            {"type": "done", "output": None, "searchTime": 12, "decisions": ANSWERS},
        ]
    )

    chunks = await _call(
        client,
        server.url,
        "stream_search",
        decisions=DECISIONS,
        output_schema={"type": "text"},
    )

    assert server.betas == [None]
    assert server.sent()["decisions"] == WIRE_DECISIONS
    assert server.sent()["stream"] is True
    assert chunks == [SearchStreamChunk(content="Hi"), SearchStreamChunk(decisions=EXPECTED)]


@pytest.mark.asyncio
@pytest.mark.parametrize("client", CLIENTS)
async def test_stream_search_answered_as_json_yields_the_decisions_last(server, client):
    server.reply_json(SEARCH_RESPONSE)

    chunks = await _call(client, server.url, "stream_search", decisions=DECISIONS)

    assert server.betas == [None]
    assert server.sent()["decisions"] == WIRE_DECISIONS
    assert [chunk.decisions for chunk in chunks] == [None, EXPECTED]
    assert chunks[0].citations is not None


@pytest.mark.asyncio
async def test_decision_prompt_casing_edges(server):
    server.reply_json(SEARCH_RESPONSE)
    await _call(
        "sync",
        server.url,
        "search",
        decisions={"decision_prompt": None, "questions": DECISIONS["questions"]},
    )
    assert server.sent()["decisions"] == {"questions": DECISIONS["questions"]}

    server.bodies.clear()
    await _call(
        "sync",
        server.url,
        "search",
        decisions=WIRE_DECISIONS,
    )
    assert server.sent()["decisions"] == WIRE_DECISIONS

    with pytest.raises(ValueError, match="decision_prompt.*decisionPrompt"):
        await _call(
            "sync",
            server.url,
            "search",
            decisions={
                "decision_prompt": "snake",
                "decisionPrompt": "camel",
                "questions": DECISIONS["questions"],
            },
        )


def test_an_answer_of_an_unknown_or_malformed_type_is_kept_whole():
    levels = {"0": "Low", "1": "High"}
    unreadable: dict[str, dict[str, Any]] = {
        "future_question": {"type": "ranking", "order": ["a", "b"]},
        "broken_choice": {"type": "choice", "choice": "a"},
        "listed_score": {
            "type": "score",
            "score": 1,
            "legend": levels,
            "probabilities": [0, 1],
            "confidence": 1,
        },
        "score_with_unnamed_levels": {
            "type": "score",
            "score": 1,
            "legend": {"0": 0, "1": 1},
            "probabilities": {"0": 0, "1": 1},
            "confidence": 1,
        },
        "score_without_confidence": {
            "type": "score",
            "score": 1,
            "legend": levels,
            "probabilities": {"0": 0, "1": 1},
        },
        "noul_without_noul": {"type": "noul", "probability": 0.5},
    }

    assert parse_search_decisions(
        {"answers": {**unreadable, "not_an_object": 0.5}}
    ) == SearchDecisions(
        answers={name: DecisionUnknownAnswer(raw=answer) for name, answer in unreadable.items()}
    )


@pytest.mark.parametrize("raw", [None, [], {}, {"answers": None}, {"answers": []}])
def test_a_payload_without_an_answers_object_has_no_decisions(raw):
    assert parse_search_decisions(raw) is None
