"""Asynchronous Exa Agent API client."""

from __future__ import annotations

import asyncio
from typing import (
    Any,
    AsyncGenerator,
    Dict,
    List,
    Literal,
    Optional,
    Sequence,
    Type,
    Union,
    overload,
)
from typing_extensions import Unpack

from pydantic import BaseModel

from .._response import parse_response
from .async_base import AsyncAgentBaseClient
from .monitors.async_client import AsyncAgentMonitorsClient
from .client import (
    _DEFAULT_CREATE_AND_WAIT_TIMEOUT_MS,
    _DEFAULT_POLL_INTERVAL_MS,
    _DEFAULT_POLL_TIMEOUT_MS,
    _TERMINAL_RUN_STATUSES,
    _build_create_payload,
    _ensure_completed_run,
    _headers_for_betas,
    _remaining_poll_time,
)
from .types import (
    AGENT_MAX_EFFORT_BETA,
    AgentDataSource,
    AgentBudget,
    AgentEvent,
    AgentEffort,
    AgentInput,
    AgentRun,
    DeletedAgentRun,
    ListAgentRunEventsResponse,
    ListAgentRunsResponse,
)
from .utils import async_stream_agent_events
from ..request_options import ExtraRequestOptions, apaginate, options_for_next_page  # options_for_next_page: kept importable from here


class AsyncAgentRunEventsClient(AsyncAgentBaseClient):
    """Asynchronous client for Agent run events."""

    async def list(
        self,
        run_id: str,
        *,
        cursor: Optional[str] = None,
        limit: Optional[int] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> ListAgentRunEventsResponse:
        """List stored events for an Agent run.

        Args:
            run_id: The ID of the Agent run.
            cursor: Pagination cursor from a previous response.
            limit: Maximum number of events to return (1-100, default 20).
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            List of Agent run events with pagination info.

        Examples:
            from exa_py import AsyncExa

            exa = AsyncExa("EXA_API_KEY")

            events = await exa.agent.runs.events.list(
                "agent_run_123",
                limit=20,
            )
            print(events.data[0].event if events.data else "no events yet")
        """
        params = self.build_pagination_params(cursor, limit)
        response = await self.request(f"/{run_id}/events", method="GET", params=params, **extra)
        return parse_response(ListAgentRunEventsResponse, response)


class AsyncAgentRunsClient(AsyncAgentBaseClient):
    """Asynchronous client for Agent runs."""

    events: AsyncAgentRunEventsClient

    def __init__(self, client: Any):
        super().__init__(client)
        self.events = AsyncAgentRunEventsClient(client)

    @overload
    async def create(
        self,
        *,
        query: str,
        system_prompt: Optional[str] = None,
        input: Optional[Union[Dict[str, Any], AgentInput]] = None,
        output_schema: Optional[Union[Dict[str, Any], Type[BaseModel]]] = None,
        effort: Optional[AgentEffort] = None,
        budget: Optional[Union[Dict[str, Any], AgentBudget]] = None,
        previous_run_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        data_sources: Optional[List[AgentDataSource]] = None,
        user_identifier: Optional[str] = None,
        browse: Optional[bool] = None,
        stream: Literal[False] = False,
        **extra: Unpack[ExtraRequestOptions],
    ) -> AgentRun: ...

    @overload
    async def create(
        self,
        *,
        query: str,
        system_prompt: Optional[str] = None,
        input: Optional[Union[Dict[str, Any], AgentInput]] = None,
        output_schema: Optional[Union[Dict[str, Any], Type[BaseModel]]] = None,
        effort: Optional[AgentEffort] = None,
        budget: Optional[Union[Dict[str, Any], AgentBudget]] = None,
        previous_run_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        data_sources: Optional[List[AgentDataSource]] = None,
        user_identifier: Optional[str] = None,
        browse: Optional[bool] = None,
        stream: Literal[True] = True,
        **extra: Unpack[ExtraRequestOptions],
    ) -> AsyncGenerator[AgentEvent, None]: ...

    async def create(
        self,
        *,
        query: str,
        system_prompt: Optional[str] = None,
        input: Optional[Union[Dict[str, Any], AgentInput]] = None,
        output_schema: Optional[Union[Dict[str, Any], Type[BaseModel]]] = None,
        effort: Optional[AgentEffort] = None,
        budget: Optional[Union[Dict[str, Any], AgentBudget]] = None,
        previous_run_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        data_sources: Optional[List[AgentDataSource]] = None,
        user_identifier: Optional[str] = None,
        browse: Optional[bool] = None,
        stream: bool = False,
        **extra: Unpack[ExtraRequestOptions],
    ) -> Union[AgentRun, AsyncGenerator[AgentEvent, None]]:
        """Create an Agent run.

        Args:
            query: The task or question for the Agent run.
            system_prompt: Optional instructions that steer the Agent.
            input: Optional structured input data for the Agent.
            output_schema: Optional JSON schema or Pydantic model for structured output.
            effort: Optional cost and reasoning effort preference. Defaults to auto.
            budget: Optional per-run spend ceiling for `auto` and `ultra` effort. A
                default applies when omitted.
            previous_run_id: Optional prior run ID to continue from.
            metadata: Optional metadata to attach to the run.
            data_sources: Optional Exa Connect data providers to enable for the run.
            user_identifier: Optional opaque ID you assign to the end user this run
                is made for, such as a UUID, used to attribute usage to that end user.
                Must not contain personal information such as an email address, phone
                number, username or name. Hash such values before sending them. 1 to
                64 characters: letters, digits, ``_`` and ``-``. Retained even when
                your team has Zero Data Retention enabled. Does not affect results. A
                follow-up run (``previous_run_id``) that omits it inherits the
                identifier of the run it continues.
            browse: ``True`` lets the Agent use a cloud browser during the run.
                Off by default. Only ``auto`` and ``ultra`` effort browse.
            stream: Whether to stream server-sent Agent events instead of returning a run.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            The created Agent run, or an async generator of Agent events when stream is True.

        Examples:
            from exa_py import AsyncExa

            exa = AsyncExa("EXA_API_KEY")

            run = await exa.agent.runs.create(
                query="Find companies building browser automation tools",
            )
            print(run.id)
        """
        payload = _build_create_payload(
            query=query,
            system_prompt=system_prompt,
            input=input,
            output_schema=output_schema,
            effort=effort,
            budget=budget,
            previous_run_id=previous_run_id,
            metadata=metadata,
            data_sources=data_sources,
            user_identifier=user_identifier,
            browse=browse,
        )

        response = await self.request("", method="POST", data=payload, stream=stream, **extra)
        if stream:
            assert not isinstance(response, dict)
            return async_stream_agent_events(response)
        return parse_response(AgentRun, response)

    async def get(self, run_id: str, **extra: Unpack[ExtraRequestOptions]) -> AgentRun:
        """Get an Agent run by ID.

        Args:
            run_id: The ID of the Agent run.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            The Agent run.

        Examples:
            from exa_py import AsyncExa

            exa = AsyncExa("EXA_API_KEY")

            run = await exa.agent.runs.get("agent_run_123")
            print(run.status)
        """
        response = await self.request(f"/{run_id}", method="GET", **extra)
        return parse_response(AgentRun, response)

    async def list(
        self,
        *,
        cursor: Optional[str] = None,
        limit: Optional[int] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> ListAgentRunsResponse:
        """List Agent runs.

        Args:
            cursor: Pagination cursor from a previous response.
            limit: Maximum number of runs to return (1-100, default 20).
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            List of Agent runs with pagination info.

        Examples:
            from exa_py import AsyncExa

            exa = AsyncExa("EXA_API_KEY")

            runs = await exa.agent.runs.list(limit=10)
            print([run.id for run in runs.data])
        """
        params = self.build_pagination_params(cursor, limit)
        response = await self.request("", method="GET", params=params, **extra)
        return parse_response(ListAgentRunsResponse, response)

    async def list_all(
        self,
        *,
        cursor: Optional[str] = None,
        limit: Optional[int] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> AsyncGenerator[AgentRun, None]:
        """Iterate through all Agent runs, handling pagination automatically.

        Args:
            cursor: Cursor of the page to start from.
            limit: Maximum number of runs to return per page (1-100, default 20).
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Yields:
            AgentRun: Each Agent run.

        Examples:
            from exa_py import AsyncExa

            exa = AsyncExa("EXA_API_KEY")

            async for run in exa.agent.runs.list_all():
                print(run.id)
        """
        async for run in apaginate(
            lambda cursor, extra: self.list(cursor=cursor, limit=limit, **extra),
            extra,
            cursor,
        ):
            yield run

    async def get_all(self, *, cursor: Optional[str] = None, limit: Optional[int] = None, **extra: Unpack[ExtraRequestOptions]) -> List[AgentRun]:
        """Collect all Agent runs into a list.

        Args:
            cursor: Cursor of the page to start from.
            limit: Maximum number of runs to return per page (1-100, default 20).
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            List of all Agent runs.

        Examples:
            from exa_py import AsyncExa

            exa = AsyncExa("EXA_API_KEY")

            runs = await exa.agent.runs.get_all()
            print(len(runs))
        """
        return [run async for run in self.list_all(limit=limit, cursor=cursor, **extra)]

    async def cancel(self, run_id: str, **extra: Unpack[ExtraRequestOptions]) -> AgentRun:
        """Cancel a queued or running Agent run.

        Args:
            run_id: The ID of the Agent run.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            The cancelled Agent run.

        Examples:
            from exa_py import AsyncExa

            exa = AsyncExa("EXA_API_KEY")

            run = await exa.agent.runs.cancel("agent_run_123")
            print(run.status)
        """
        response = await self.request(f"/{run_id}/cancel", method="POST", **extra)
        return parse_response(AgentRun, response)

    async def stop(self, run_id: str, **extra: Unpack[ExtraRequestOptions]) -> AgentRun:
        """Stop a running Agent run, completing it early with the results gathered so far.

        Only supported for `ultra` effort runs.

        Args:
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Examples:
            from exa_py import AsyncExa

            exa = AsyncExa("EXA_API_KEY")

            run = await exa.agent.runs.stop("agent_run_123")
            print(run.stop_reason)
        """
        response = await self.request(f"/{run_id}/stop", method="POST", **extra)
        return parse_response(AgentRun, response)

    async def delete(self, run_id: str, **extra: Unpack[ExtraRequestOptions]) -> DeletedAgentRun:
        """Delete an Agent run.

        Args:
            run_id: The ID of the Agent run.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            Deletion status for the Agent run.

        Examples:
            from exa_py import AsyncExa

            exa = AsyncExa("EXA_API_KEY")

            deleted = await exa.agent.runs.delete("agent_run_123")
            print(deleted.deleted)
        """
        response = await self.request(f"/{run_id}", method="DELETE", **extra)
        return parse_response(DeletedAgentRun, response)

    async def poll_until_finished(
        self,
        run_id: str,
        *,
        poll_interval: int = _DEFAULT_POLL_INTERVAL_MS,
        timeout_ms: int = _DEFAULT_POLL_TIMEOUT_MS,
        **extra: Unpack[ExtraRequestOptions],
    ) -> AgentRun:
        """Poll an Agent run until it reaches a terminal status.

        Args:
            run_id: The ID of the Agent run.
            poll_interval: Delay between polls in milliseconds.
            timeout_ms: Maximum time to wait in milliseconds.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            The terminal Agent run.

        Examples:
            from exa_py import AsyncExa

            exa = AsyncExa("EXA_API_KEY")

            run = await exa.agent.runs.poll_until_finished("agent_run_123")
            print(run.status)
        """
        loop = asyncio.get_event_loop()
        deadline = loop.time() + timeout_ms / 1000
        poll_interval_sec = poll_interval / 1000

        while True:
            run = await self.get(run_id, **extra)
            if run.status in _TERMINAL_RUN_STATUSES:
                return run

            remaining = _remaining_poll_time(run_id, timeout_ms, deadline, loop.time())
            await asyncio.sleep(min(poll_interval_sec, remaining))
            _remaining_poll_time(run_id, timeout_ms, deadline, loop.time())

    async def create_and_wait(
        self,
        *,
        query: str,
        system_prompt: Optional[str] = None,
        input: Optional[Union[Dict[str, Any], AgentInput]] = None,
        output_schema: Optional[Union[Dict[str, Any], Type[BaseModel]]] = None,
        effort: Optional[AgentEffort] = None,
        budget: Optional[Union[Dict[str, Any], AgentBudget]] = None,
        previous_run_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        data_sources: Optional[List[AgentDataSource]] = None,
        user_identifier: Optional[str] = None,
        browse: Optional[bool] = None,
        poll_interval: int = _DEFAULT_POLL_INTERVAL_MS,
        timeout_ms: int = _DEFAULT_CREATE_AND_WAIT_TIMEOUT_MS,
        **extra: Unpack[ExtraRequestOptions],
    ) -> AgentRun:
        """Create an Agent run and wait for it to reach a terminal status.

        Args:
            query: The task or question for the Agent run.
            system_prompt: Optional instructions that steer the Agent.
            input: Optional structured input data for the Agent.
            output_schema: Optional JSON schema or Pydantic model for structured output.
            effort: Optional cost and reasoning effort preference. Defaults to auto.
            previous_run_id: Optional prior run ID to continue from.
            metadata: Optional metadata to attach to the run.
            data_sources: Optional Exa Connect data providers to enable for the run.
            user_identifier: Optional opaque ID you assign to the end user this run
                is made for, such as a UUID, used to attribute usage to that end user.
                Must not contain personal information such as an email address, phone
                number, username or name. Hash such values before sending them. 1 to
                64 characters: letters, digits, ``_`` and ``-``. Retained even when
                your team has Zero Data Retention enabled. Does not affect results. A
                follow-up run (``previous_run_id``) that omits it inherits the
                identifier of the run it continues.
            browse: ``True`` lets the Agent use a cloud browser during the run.
                Off by default. Only ``auto`` and ``ultra`` effort browse.
            poll_interval: Delay between polls in milliseconds.
            timeout_ms: Maximum time to wait in milliseconds.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            The completed Agent run.

        Examples:
            from exa_py import AsyncExa

            exa = AsyncExa("EXA_API_KEY")

            run = await exa.agent.runs.create_and_wait(
                query="Find companies building browser automation tools",
                timeout_ms=600000,
            )
            print(run.status)
        """
        run = await self.create(
            query=query,
            system_prompt=system_prompt,
            input=input,
            output_schema=output_schema,
            effort=effort,
            budget=budget,
            previous_run_id=previous_run_id,
            metadata=metadata,
            data_sources=data_sources,
            user_identifier=user_identifier,
            browse=browse,
            **extra,
        )
        terminal_run = await self.poll_until_finished(
            run.id,
            poll_interval=poll_interval,
            timeout_ms=timeout_ms,
            **extra,
        )
        return _ensure_completed_run(terminal_run)


class AsyncAgentBetaRunEventsClient(AsyncAgentRunEventsClient):
    """Deprecated compatibility wrapper for asynchronous Agent run events."""

    async def list(
        self,
        run_id: str,
        *,
        betas: Optional[Sequence[str]] = None,
        cursor: Optional[str] = None,
        limit: Optional[int] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> ListAgentRunEventsResponse:
        params = self.build_pagination_params(cursor, limit)
        response = await self.request(
            f"/{run_id}/events",
            method="GET",
            params=params,
            headers=_headers_for_betas(betas),
            **extra,
        )
        return parse_response(ListAgentRunEventsResponse, response)


class AsyncAgentBetaRunsClient(AsyncAgentRunsClient):
    """Deprecated compatibility wrapper for asynchronous Agent runs."""

    events: AsyncAgentBetaRunEventsClient  # pyrefly: ignore[bad-override-mutable-attribute]

    def __init__(self, client: Any):
        super().__init__(client)
        self.events = AsyncAgentBetaRunEventsClient(client)

    @overload
    async def create(
        self,
        *,
        betas: Optional[Sequence[str]] = None,
        query: str,
        system_prompt: Optional[str] = None,
        input: Optional[Union[Dict[str, Any], AgentInput]] = None,
        output_schema: Optional[Union[Dict[str, Any], Type[BaseModel]]] = None,
        effort: Optional[AgentEffort] = None,
        budget: Optional[Union[Dict[str, Any], AgentBudget]] = None,
        previous_run_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        data_sources: Optional[List[AgentDataSource]] = None,
        user_identifier: Optional[str] = None,
        browse: Optional[bool] = None,
        stream: Literal[False] = False,
        **extra: Unpack[ExtraRequestOptions],
    ) -> AgentRun: ...

    @overload
    async def create(
        self,
        *,
        betas: Optional[Sequence[str]] = None,
        query: str,
        system_prompt: Optional[str] = None,
        input: Optional[Union[Dict[str, Any], AgentInput]] = None,
        output_schema: Optional[Union[Dict[str, Any], Type[BaseModel]]] = None,
        effort: Optional[AgentEffort] = None,
        budget: Optional[Union[Dict[str, Any], AgentBudget]] = None,
        previous_run_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        data_sources: Optional[List[AgentDataSource]] = None,
        user_identifier: Optional[str] = None,
        browse: Optional[bool] = None,
        stream: Literal[True] = True,
        **extra: Unpack[ExtraRequestOptions],
    ) -> AsyncGenerator[AgentEvent, None]: ...

    async def create(
        self,
        *,
        betas: Optional[Sequence[str]] = None,
        query: str,
        system_prompt: Optional[str] = None,
        input: Optional[Union[Dict[str, Any], AgentInput]] = None,
        output_schema: Optional[Union[Dict[str, Any], Type[BaseModel]]] = None,
        effort: Optional[AgentEffort] = None,
        budget: Optional[Union[Dict[str, Any], AgentBudget]] = None,
        previous_run_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        data_sources: Optional[List[AgentDataSource]] = None,
        user_identifier: Optional[str] = None,
        browse: Optional[bool] = None,
        stream: bool = False,
        **extra: Unpack[ExtraRequestOptions],
    ) -> Union[AgentRun, AsyncGenerator[AgentEvent, None]]:
        payload = _build_create_payload(
            query=query,
            system_prompt=system_prompt,
            input=input,
            output_schema=output_schema,
            effort=effort,
            budget=budget,
            previous_run_id=previous_run_id,
            metadata=metadata,
            data_sources=data_sources,
            user_identifier=user_identifier,
            browse=browse,
        )
        response = await self.request(
            "",
            method="POST",
            data=payload,
            stream=stream,
            headers=_headers_for_betas(betas),
            **extra,
        )
        if stream:
            assert not isinstance(response, dict)
            return async_stream_agent_events(response)
        return parse_response(AgentRun, response)

    async def get(
        self, run_id: str, *, betas: Optional[Sequence[str]] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> AgentRun:
        response = await self.request(
            f"/{run_id}", method="GET", headers=_headers_for_betas(betas),
            **extra,
        )
        return parse_response(AgentRun, response)

    async def list(
        self,
        *,
        betas: Optional[Sequence[str]] = None,
        cursor: Optional[str] = None,
        limit: Optional[int] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> ListAgentRunsResponse:
        params = self.build_pagination_params(cursor, limit)
        response = await self.request(
            "", method="GET", params=params, headers=_headers_for_betas(betas),
            **extra,
        )
        return parse_response(ListAgentRunsResponse, response)

    async def list_all(
        self,
        *,
        cursor: Optional[str] = None,
        betas: Optional[Sequence[str]] = None,
        limit: Optional[int] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> AsyncGenerator[AgentRun, None]:
        async for run in apaginate(
            lambda cursor, extra: self.list(betas=betas, cursor=cursor, limit=limit, **extra),
            extra,
            cursor,
        ):
            yield run

    async def get_all(
        self, *, cursor: Optional[str] = None, betas: Optional[Sequence[str]] = None, limit: Optional[int] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> List[AgentRun]:
        return [run async for run in self.list_all(betas=betas, limit=limit, cursor=cursor, **extra)]

    async def cancel(
        self, run_id: str, *, betas: Optional[Sequence[str]] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> AgentRun:
        response = await self.request(
            f"/{run_id}/cancel", method="POST", headers=_headers_for_betas(betas),
            **extra,
        )
        return parse_response(AgentRun, response)

    async def stop(
        self, run_id: str, *, betas: Optional[Sequence[str]] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> AgentRun:
        response = await self.request(
            f"/{run_id}/stop",
            method="POST",
            headers=_headers_for_betas(
                betas if betas is not None else [AGENT_MAX_EFFORT_BETA]
            ),
            **extra,
        )
        return parse_response(AgentRun, response)

    async def delete(
        self, run_id: str, *, betas: Optional[Sequence[str]] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> DeletedAgentRun:
        response = await self.request(
            f"/{run_id}", method="DELETE", headers=_headers_for_betas(betas),
            **extra,
        )
        return parse_response(DeletedAgentRun, response)

    async def poll_until_finished(
        self,
        run_id: str,
        *,
        betas: Optional[Sequence[str]] = None,
        poll_interval: int = _DEFAULT_POLL_INTERVAL_MS,
        timeout_ms: int = _DEFAULT_POLL_TIMEOUT_MS,
        **extra: Unpack[ExtraRequestOptions],
    ) -> AgentRun:
        loop = asyncio.get_event_loop()
        deadline = loop.time() + timeout_ms / 1000
        poll_interval_sec = poll_interval / 1000

        while True:
            run = await self.get(run_id, betas=betas, **extra)
            if run.status in _TERMINAL_RUN_STATUSES:
                return run

            remaining = _remaining_poll_time(run_id, timeout_ms, deadline, loop.time())
            await asyncio.sleep(min(poll_interval_sec, remaining))
            _remaining_poll_time(run_id, timeout_ms, deadline, loop.time())

    async def create_and_wait(
        self,
        *,
        betas: Optional[Sequence[str]] = None,
        query: str,
        system_prompt: Optional[str] = None,
        input: Optional[Union[Dict[str, Any], AgentInput]] = None,
        output_schema: Optional[Union[Dict[str, Any], Type[BaseModel]]] = None,
        effort: Optional[AgentEffort] = None,
        budget: Optional[Union[Dict[str, Any], AgentBudget]] = None,
        previous_run_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        data_sources: Optional[List[AgentDataSource]] = None,
        user_identifier: Optional[str] = None,
        browse: Optional[bool] = None,
        poll_interval: int = _DEFAULT_POLL_INTERVAL_MS,
        timeout_ms: int = _DEFAULT_CREATE_AND_WAIT_TIMEOUT_MS,
        **extra: Unpack[ExtraRequestOptions],
    ) -> AgentRun:
        run = await self.create(
            betas=betas,
            query=query,
            system_prompt=system_prompt,
            input=input,
            output_schema=output_schema,
            effort=effort,
            budget=budget,
            previous_run_id=previous_run_id,
            metadata=metadata,
            data_sources=data_sources,
            user_identifier=user_identifier,
            browse=browse,
            **extra,
        )
        terminal_run = await self.poll_until_finished(
            run.id,
            betas=betas,
            poll_interval=poll_interval,
            timeout_ms=timeout_ms,
            **extra,
        )
        return _ensure_completed_run(terminal_run)


class AsyncAgentNamespace:
    """Asynchronous Agent namespace."""

    runs: AsyncAgentRunsClient

    def __init__(self, client: Any):
        self.runs = AsyncAgentRunsClient(client)


class AsyncAgentBetaNamespace(AsyncAgentNamespace):
    """Asynchronous beta Agent namespace."""

    runs: AsyncAgentBetaRunsClient  # pyrefly: ignore[bad-override-mutable-attribute]
    monitors: AsyncAgentMonitorsClient

    def __init__(self, client: Any):
        super().__init__(client)
        self.runs = AsyncAgentBetaRunsClient(client)
        self.monitors = AsyncAgentMonitorsClient(client)


class AsyncBetaClient:
    """Asynchronous beta namespace."""

    agent: AsyncAgentBetaNamespace

    def __init__(self, client: Any):
        self.agent = AsyncAgentBetaNamespace(client)
