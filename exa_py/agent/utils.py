"""Utilities for the Exa Agent API."""

from __future__ import annotations

import json
from typing import Any, AsyncGenerator, Dict, Generator, Optional

import httpx
import requests

from .._response import parse_response
from ..errors import typed_timeouts
from .types import AgentEvent


def parse_sse_event_lines(event_lines: list[str]) -> Optional[AgentEvent]:
    event_id = None
    event_name = None
    data_lines = []

    for line in event_lines:
        if not line or ":" not in line:
            continue

        field, _, value = line.partition(":")
        value = value[1:] if value.startswith(" ") else value

        if field == "id":
            event_id = value
        elif field == "event":
            event_name = value
        elif field == "data":
            data_lines.append(value)

    if not event_name or not data_lines:
        return None

    raw_data = "\n".join(data_lines)
    try:
        data: Dict[str, Any] = json.loads(raw_data)
    except json.JSONDecodeError:
        data = {"value": raw_data}

    return parse_response(AgentEvent, {"id": event_id, "event": event_name, "data": data})


def _iter_sse_lines(response: requests.Response) -> Generator[str, None, None]:
    """Keep a CRLF split across chunks from producing an extra blank line."""
    pending = bytearray()
    after_cr = False
    for chunk in response.iter_content(chunk_size=512):
        if not chunk:
            continue
        if after_cr:
            chunk = chunk.removeprefix(b"\n")
        after_cr = chunk.endswith(b"\r")
        for part in chunk.splitlines(keepends=True):
            pending.extend(part)
            if part.endswith((b"\r", b"\n")):
                yield pending.rstrip(b"\r\n").decode("utf-8")
                pending.clear()
    if pending:
        yield pending.decode("utf-8")


@typed_timeouts
def stream_agent_events(response: requests.Response) -> Generator[AgentEvent, None, None]:
    event_lines: list[str] = []

    try:
        for line in _iter_sse_lines(response):
            if not line:
                if event_lines:
                    event = parse_sse_event_lines(event_lines)
                    if event:
                        yield event
                    event_lines = []
            else:
                event_lines.append(line)

        if event_lines:
            event = parse_sse_event_lines(event_lines)
            if event:
                yield event
    finally:
        close = getattr(response, "close", None)
        if close:
            close()


@typed_timeouts
async def async_stream_agent_events(
    response: httpx.Response,
) -> AsyncGenerator[AgentEvent, None]:
    event_lines: list[str] = []

    try:
        async for line in response.aiter_lines():
            if not line:
                if event_lines:
                    event = parse_sse_event_lines(event_lines)
                    if event:
                        yield event
                    event_lines = []
            else:
                event_lines.append(line)

        if event_lines:
            event = parse_sse_event_lines(event_lines)
            if event:
                yield event
    finally:
        aclose = getattr(response, "aclose", None)
        if aclose:
            await aclose()
