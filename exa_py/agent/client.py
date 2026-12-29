"""Synchronous Exa Agent API client."""

from __future__ import annotations

import time
from typing import (
    Any,
    Dict,
    Generator,
    Iterator,
    List,
    Literal,
    Optional,
    Sequence,
    Type,
    Union,
    overload,
)
from typing_extensions import TypeIs, Unpack

from pydantic import BaseModel

from exa_py.utils import _convert_schema_input

from .._response import parse_response
from .base import AgentBaseClient
from .betas import headers_for_betas as _headers_for_betas
from .monitors.client import AgentMonitorsClient
from .types import (
    AGENT_MAX_EFFORT_BETA,
    AgentDataSource,
    AgentEvent,
    AgentEffort,
    AgentBudget,
    AgentInput,
    AgentRun,
    AgentRunCancelledError,
    AgentRunFailedError,
    CreateAgentRunParams,
    DeletedAgentRun,
    ListAgentRunEventsResponse,
    ListAgentRunsResponse,
)
from .utils import stream_agent_events
from ..request_options import ExtraRequestOptions, options_for_next_page, paginate  # options_for_next_page: kept importable from here

_DEFAULT_POLL_INTERVAL_MS = 1000
_DEFAULT_POLL_TIMEOUT_MS = 3600000
_DEFAULT_CREATE_AND_WAIT_TIMEOUT_MS = 120000
_TERMINAL_RUN_STATUSES = {"completed", "failed", "cancelled"}


def _remaining_poll_time(run_id: str, timeout_ms: int, deadline: float, now: float) -> float:
    """Seconds left for polling, checked before sleeping and before another GET."""
    remaining = deadline - now
    if remaining <= 0:
        raise TimeoutError(f"Agent run {run_id} did not complete within {timeout_ms}ms")
    return remaining


def _is_pydantic_model(schema: Any) -> TypeIs[Type[BaseModel]]:
    try:
        return isinstance(schema, type) and issubclass(schema, BaseModel)
    except TypeError:
        return False


def _ensure_completed_run(run: AgentRun) -> AgentRun:
    if run.status == "failed":
        raise AgentRunFailedError(run)
    if run.status == "cancelled":
        raise AgentRunCancelledError(run)
    return run


def _build_create_payload(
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
) -> Dict[str, Any]:
    schema = (
        _convert_schema_input(output_schema)
        if _is_pydantic_model(output_schema)
        else output_schema
    )
    run_input = (
        input
        if isinstance(input, AgentInput) or input is None
        else AgentInput.model_validate(input)
    )
    return CreateAgentRunParams(
        query=query,
        system_prompt=system_prompt,
        input=run_input,
        output_schema=schema,
        effort=effort,
        budget=budget,
        previous_run_id=previous_run_id,
        metadata=metadata,
        data_sources=data_sources,
        user_identifier=user_identifier,
        browse=browse,
    ).model_dump(by_alias=True, exclude_none=True)


class AgentRunEventsClient(AgentBaseClient):
    """Synchronous client for Agent run events."""

    def list(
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
            from exa_py import Exa

            exa = Exa("EXA_API_KEY")

            events = exa.agent.runs.events.list(
                "agent_run_123",
                limit=20,
            )
            print(events.data[0].event if events.data else "no events yet")
        """
        params = self.build_pagination_params(cursor, limit)
        response = self.request(f"/{run_id}/events", method="GET", params=params, **extra)
        return parse_response(ListAgentRunEventsResponse, response)


class AgentRunsClient(AgentBaseClient):
    """Synchronous client for Agent runs."""

    events: AgentRunEventsClient

    def __init__(self, client: Any):
        super().__init__(client)
        self.events = AgentRunEventsClient(client)

    @overload
    def create(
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
    def create(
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
    ) -> Generator[AgentEvent, None, None]: ...

    def create(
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
    ) -> Union[AgentRun, Generator[AgentEvent, None, None]]:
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
            The created Agent run, or a generator of Agent events when stream is True.

        Examples:
            from exa_py import Exa

            exa = Exa("EXA_API_KEY")

            run = exa.agent.runs.create(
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

        response = self.request("", method="POST", data=payload, stream=stream, **extra)
        if stream:
            assert not isinstance(response, dict)
            return stream_agent_events(response)
        return parse_response(AgentRun, response)

    def get(self, run_id: str, **extra: Unpack[ExtraRequestOptions]) -> AgentRun:
        """Get an Agent run by ID.

        Args:
            run_id: The ID of the Agent run.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            The Agent run.

        Examples:
            from exa_py import Exa

            exa = Exa("EXA_API_KEY")

            run = exa.agent.runs.get("agent_run_123")
            print(run.status)
        """
        response = self.request(f"/{run_id}", method="GET", **extra)
        return parse_response(AgentRun, response)

    def list(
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
            from exa_py import Exa

            exa = Exa("EXA_API_KEY")

            runs = exa.agent.runs.list(limit=10)
            print([run.id for run in runs.data])
        """
        params = self.build_pagination_params(cursor, limit)
        response = self.request("", method="GET", params=params, **extra)
        return parse_response(ListAgentRunsResponse, response)

    def list_all(self, *, cursor: Optional[str] = None, limit: Optional[int] = None, **extra: Unpack[ExtraRequestOptions]) -> Iterator[AgentRun]:
        """Iterate through all Agent runs, handling pagination automatically.

        Args:
            cursor: Cursor of the page to start from.
            limit: Maximum number of runs to return per page (1-100, default 20).
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Yields:
            AgentRun: Each Agent run.

        Examples:
            from exa_py import Exa

            exa = Exa("EXA_API_KEY")

            for run in exa.agent.runs.list_all():
                print(run.id)
        """
        yield from paginate(
            lambda cursor, extra: self.list(cursor=cursor, limit=limit, **extra),
            extra,
            cursor,
        )

    def get_all(self, *, cursor: Optional[str] = None, limit: Optional[int] = None, **extra: Unpack[ExtraRequestOptions]) -> List[AgentRun]:
        """Collect all Agent runs into a list.

        Args:
            cursor: Cursor of the page to start from.
            limit: Maximum number of runs to return per page (1-100, default 20).
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            List of all Agent runs.

        Examples:
            from exa_py import Exa

            exa = Exa("EXA_API_KEY")

            runs = exa.agent.runs.get_all()
            print(len(runs))
        """
        return list(self.list_all(limit=limit, cursor=cursor, **extra))

    def cancel(self, run_id: str, **extra: Unpack[ExtraRequestOptions]) -> AgentRun:
        """Cancel a queued or running Agent run.

        Args:
            run_id: The ID of the Agent run.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            The cancelled Agent run.

        Examples:
            from exa_py import Exa

            exa = Exa("EXA_API_KEY")

            run = exa.agent.runs.cancel("agent_run_123")
            print(run.status)
        """
        response = self.request(f"/{run_id}/cancel", method="POST", **extra)
        return parse_response(AgentRun, response)

    def stop(self, run_id: str, **extra: Unpack[ExtraRequestOptions]) -> AgentRun:
        """Stop a running Agent run, completing it early with the results gathered so far.

        Only supported for `ultra` effort runs.

        Args:
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Examples:
            from exa_py import Exa

            exa = Exa("EXA_API_KEY")

            run = exa.agent.runs.stop("agent_run_123")
            print(run.stop_reason)
        """
        response = self.request(f"/{run_id}/stop", method="POST", **extra)
        return parse_response(AgentRun, response)

    def delete(self, run_id: str, **extra: Unpack[ExtraRequestOptions]) -> DeletedAgentRun:
        """Delete an Agent run.

        Args:
            run_id: The ID of the Agent run.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            Deletion status for the Agent run.

        Examples:
            from exa_py import Exa

            exa = Exa("EXA_API_KEY")

            deleted = exa.agent.runs.delete("agent_run_123")
            print(deleted.deleted)
        """
        response = self.request(f"/{run_id}", method="DELETE", **extra)
        return parse_response(DeletedAgentRun, response)

    def poll_until_finished(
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
            from exa_py import Exa

            exa = Exa("EXA_API_KEY")

            run = exa.agent.runs.poll_until_finished("agent_run_123")
            print(run.status)
        """
        deadline = time.monotonic() + timeout_ms / 1000
        poll_interval_sec = poll_interval / 1000

        while True:
            run = self.get(run_id, **extra)
            if run.status in _TERMINAL_RUN_STATUSES:
                return run

            remaining = _remaining_poll_time(run_id, timeout_ms, deadline, time.monotonic())
            time.sleep(min(poll_interval_sec, remaining))
            _remaining_poll_time(run_id, timeout_ms, deadline, time.monotonic())

    def create_and_wait(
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
            poll_interval: Delay between polls in milliseconds.
            timeout_ms: Maximum time to wait in milliseconds.
            **extra: Per-call request options (``extra_headers``, ``extra_query``, ``extra_body``).

        Returns:
            The completed Agent run.

        Examples:
            from exa_py import Exa

            exa = Exa("EXA_API_KEY")

            run = exa.agent.runs.create_and_wait(
                query="Find companies building browser automation tools",
                timeout_ms=600000,
            )
            print(run.status)
        """
        run = self.create(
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
        terminal_run = self.poll_until_finished(
            run.id,
            poll_interval=poll_interval,
            timeout_ms=timeout_ms,
            **extra,
        )
        return _ensure_completed_run(terminal_run)


class AgentBetaRunEventsClient(AgentRunEventsClient):
    """Deprecated compatibility wrapper for Agent run events."""

    def list(
        self,
        run_id: str,
        *,
        betas: Optional[Sequence[str]] = None,
        cursor: Optional[str] = None,
        limit: Optional[int] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> ListAgentRunEventsResponse:
        params = self.build_pagination_params(cursor, limit)
        response = self.request(
            f"/{run_id}/events",
            method="GET",
            params=params,
            headers=_headers_for_betas(betas),
            **extra,
        )
        return parse_response(ListAgentRunEventsResponse, response)


class AgentBetaRunsClient(AgentRunsClient):
    """Deprecated compatibility wrapper for Agent runs."""

    events: AgentBetaRunEventsClient  # pyrefly: ignore[bad-override-mutable-attribute]

    def __init__(self, client: Any):
        super().__init__(client)
        self.events = AgentBetaRunEventsClient(client)

    @overload
    def create(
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
    def create(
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
    ) -> Generator[AgentEvent, None, None]: ...

    def create(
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
    ) -> Union[AgentRun, Generator[AgentEvent, None, None]]:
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
        response = self.request(
            "",
            method="POST",
            data=payload,
            stream=stream,
            headers=_headers_for_betas(betas),
            **extra,
        )
        if stream:
            assert not isinstance(response, dict)
            return stream_agent_events(response)
        return parse_response(AgentRun, response)

    def get(self, run_id: str, *, betas: Optional[Sequence[str]] = None, **extra: Unpack[ExtraRequestOptions]) -> AgentRun:
        response = self.request(
            f"/{run_id}", method="GET", headers=_headers_for_betas(betas),
            **extra,
        )
        return parse_response(AgentRun, response)

    def list(
        self,
        *,
        betas: Optional[Sequence[str]] = None,
        cursor: Optional[str] = None,
        limit: Optional[int] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> ListAgentRunsResponse:
        params = self.build_pagination_params(cursor, limit)
        response = self.request(
            "", method="GET", params=params, headers=_headers_for_betas(betas),
            **extra,
        )
        return parse_response(ListAgentRunsResponse, response)

    def list_all(
        self, *, cursor: Optional[str] = None, betas: Optional[Sequence[str]] = None, limit: Optional[int] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> Iterator[AgentRun]:
        yield from paginate(
            lambda cursor, extra: self.list(betas=betas, cursor=cursor, limit=limit, **extra),
            extra,
            cursor,
        )

    def get_all(
        self, *, cursor: Optional[str] = None, betas: Optional[Sequence[str]] = None, limit: Optional[int] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> List[AgentRun]:
        return list(self.list_all(betas=betas, limit=limit, cursor=cursor, **extra))

    def cancel(self, run_id: str, *, betas: Optional[Sequence[str]] = None, **extra: Unpack[ExtraRequestOptions]) -> AgentRun:
        response = self.request(
            f"/{run_id}/cancel", method="POST", headers=_headers_for_betas(betas),
            **extra,
        )
        return parse_response(AgentRun, response)

    def stop(self, run_id: str, *, betas: Optional[Sequence[str]] = None, **extra: Unpack[ExtraRequestOptions]) -> AgentRun:
        response = self.request(
            f"/{run_id}/stop",
            method="POST",
            headers=_headers_for_betas(
                betas if betas is not None else [AGENT_MAX_EFFORT_BETA]
            ),
            **extra,
        )
        return parse_response(AgentRun, response)

    def delete(
        self, run_id: str, *, betas: Optional[Sequence[str]] = None,
        **extra: Unpack[ExtraRequestOptions],
    ) -> DeletedAgentRun:
        response = self.request(
            f"/{run_id}", method="DELETE", headers=_headers_for_betas(betas),
            **extra,
        )
        return parse_response(DeletedAgentRun, response)

    def poll_until_finished(
        self,
        run_id: str,
        *,
        betas: Optional[Sequence[str]] = None,
        poll_interval: int = _DEFAULT_POLL_INTERVAL_MS,
        timeout_ms: int = _DEFAULT_POLL_TIMEOUT_MS,
        **extra: Unpack[ExtraRequestOptions],
    ) -> AgentRun:
        deadline = time.monotonic() + timeout_ms / 1000
        poll_interval_sec = poll_interval / 1000

        while True:
            run = self.get(run_id, betas=betas, **extra)
            if run.status in _TERMINAL_RUN_STATUSES:
                return run

            remaining = _remaining_poll_time(run_id, timeout_ms, deadline, time.monotonic())
            time.sleep(min(poll_interval_sec, remaining))
            _remaining_poll_time(run_id, timeout_ms, deadline, time.monotonic())

    def create_and_wait(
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
        run = self.create(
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
        terminal_run = self.poll_until_finished(
            run.id,
            betas=betas,
            poll_interval=poll_interval,
            timeout_ms=timeout_ms,
            **extra,
        )
        return _ensure_completed_run(terminal_run)


class AgentNamespace:
    """Synchronous Agent namespace."""

    runs: AgentRunsClient

    def __init__(self, client: Any):
        self.runs = AgentRunsClient(client)


class AgentBetaNamespace(AgentNamespace):
    """Synchronous beta Agent namespace."""

    runs: AgentBetaRunsClient  # pyrefly: ignore[bad-override-mutable-attribute]
    monitors: AgentMonitorsClient

    def __init__(self, client: Any):
        super().__init__(client)
        self.runs = AgentBetaRunsClient(client)
        self.monitors = AgentMonitorsClient(client)


class BetaClient:
    """Synchronous beta namespace."""

    agent: AgentBetaNamespace

    def __init__(self, client: Any):
        self.agent = AgentBetaNamespace(client)
