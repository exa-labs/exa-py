"""Types for the Monitors API: search monitors and URL monitors."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Dict, List, Literal, Optional, Union

from pydantic import (
    BaseModel,
    Discriminator,
    Field,
    SerializationInfo,
    SerializerFunctionWrapHandler,
    Tag,
    model_serializer,
    model_validator,
)
from typing_extensions import Annotated, Self

from .._open_union import UNKNOWN_TAG, tag_discriminator


# --- Enums as Literal types ---

KnownMonitorType = Literal["search", "url"]
MonitorType = Union[KnownMonitorType, str]
"""Monitor type. A value not in ``KnownMonitorType`` is kept as a string."""

MonitorTypeFilter = Union[KnownMonitorType, Literal["all"], str]
"""Which monitors to list. ``search``, ``url``, or ``all`` for both. The API lists search monitors by default."""

KnownSearchMonitorStatus = Literal["active", "paused", "disabled"]
SearchMonitorStatus = Union[KnownSearchMonitorStatus, str]
"""Search Monitor status. A value not in ``KnownSearchMonitorStatus`` is kept as a string."""

KnownSearchMonitorRunStatus = Literal[
    "pending", "running", "completed", "failed", "cancelled"
]
SearchMonitorRunStatus = Union[KnownSearchMonitorRunStatus, str]
"""Search Monitor run status. A value not in ``KnownSearchMonitorRunStatus`` is kept as a string."""

KnownSearchMonitorRunFailReason = Literal[
    "api_key_invalid",
    "insufficient_credits",
    "invalid_params",
    "rate_limited",
    "source_not_available",
    "forbidden",
    "search_unavailable",
    "search_failed",
    "internal_error",
]
SearchMonitorRunFailReason = Union[KnownSearchMonitorRunFailReason, str]
"""Why a monitor run failed. A value not in ``KnownSearchMonitorRunFailReason`` is kept as a string."""

KnownSearchMonitorWebhookEvent = Literal[
    "monitor.created",
    "monitor.updated",
    "monitor.deleted",
    "monitor.run.created",
    "monitor.run.completed",
]
SearchMonitorWebhookEvent = Union[KnownSearchMonitorWebhookEvent, str]
"""Search Monitor webhook event. A value not in ``KnownSearchMonitorWebhookEvent`` is kept as a string."""


# --- Contents types ---

VERBOSITY_OPTION = Literal["compact", "standard", "full"]

SECTION_TAG = Literal[
    "unspecified", "header", "navigation", "banner",
    "body", "sidebar", "footer", "metadata",
]

LIVECRAWL_OPTION = Literal["never", "always", "fallback", "auto", "preferred"]


class SearchMonitorTextContents(BaseModel):
    """Options for text extraction in monitor results."""

    max_characters: Optional[int] = Field(default=None, alias="maxCharacters")
    include_html_tags: Optional[bool] = Field(default=None, alias="includeHtmlTags")
    verbosity: Optional[Union[VERBOSITY_OPTION, str]] = None
    include_sections: Optional[List[Union[SECTION_TAG, str]]] = Field(
        default=None, alias="includeSections"
    )
    exclude_sections: Optional[List[Union[SECTION_TAG, str]]] = Field(
        default=None, alias="excludeSections"
    )

    model_config = {"populate_by_name": True, "extra": "allow"}


class SearchMonitorHighlightsContents(BaseModel):
    """Options for highlights extraction in monitor results."""

    query: Optional[str] = None
    max_characters: Optional[int] = Field(default=None, alias="maxCharacters")
    num_sentences: Optional[int] = Field(
        default=None,
        alias="numSentences",  # DEPRECATED FIELD: legacy API key.
        deprecated=(
            "Deprecated. Use max_characters."
        ),
        description=(
            "Deprecated. Use max_characters."
        ),
    )
    highlights_per_url: Optional[int] = Field(
        default=None,
        alias="highlightsPerUrl",  # DEPRECATED FIELD: legacy API key.
        deprecated=(
            "Deprecated. Use max_characters."
        ),
        description=(
            "Deprecated. Use max_characters."
        ),
    )

    model_config = {"populate_by_name": True, "extra": "allow"}


class SearchMonitorSummaryContents(BaseModel):
    """Options for summary generation in monitor results."""

    query: Optional[str] = None
    schema_: Optional[Dict[str, Any]] = Field(default=None, alias="schema")

    model_config = {"populate_by_name": True, "extra": "allow"}


class SearchMonitorExtrasContents(BaseModel):
    """Options for additional data extraction in monitor results."""

    links: Optional[int] = None
    image_links: Optional[int] = Field(default=None, alias="imageLinks")

    model_config = {"populate_by_name": True, "extra": "allow"}


class SearchMonitorContents(BaseModel):
    """Options for retrieving page contents in monitor results.

    Mirrors the main search ContentsOptions. Text, highlights, and summary
    accept either True (for defaults) or an options object. The context field is
    deprecated and kept only for backward compatibility.
    """

    text: Optional[Union[bool, SearchMonitorTextContents]] = None
    highlights: Optional[Union[bool, SearchMonitorHighlightsContents]] = None
    summary: Optional[Union[bool, SearchMonitorSummaryContents]] = None
    extras: Optional[SearchMonitorExtrasContents] = None
    context: Optional[Union[bool, Dict[str, Any]]] = Field(
        default=None,
        deprecated=(
            "Deprecated. Use highlights or text."
        ),
        description=(
            "Deprecated. Use highlights or text."
        ),
    )
    livecrawl: Optional[Union[LIVECRAWL_OPTION, str]] = Field(
        default=None,
        deprecated="Deprecated. Use max_age_hours instead.",
        description=(
            "Deprecated. Use max_age_hours instead. Does not guarantee freshly "
            "fetched content. Cannot be combined with max_age_hours."
        ),
    )
    livecrawl_timeout: Optional[int] = Field(default=None, alias="livecrawlTimeout")
    max_age_hours: Optional[int] = Field(default=None, alias="maxAgeHours")
    filter_empty_results: Optional[bool] = Field(
        default=None, alias="filterEmptyResults"
    )
    subpages: Optional[int] = None
    subpage_target: Optional[Union[str, List[str]]] = Field(
        default=None, alias="subpageTarget"
    )

    model_config = {"populate_by_name": True, "extra": "allow"}


# --- Nested types ---


class SearchMonitorSearch(BaseModel):
    query: str
    num_results: Optional[int] = Field(default=None, alias="numResults")
    include_domains: Optional[List[str]] = Field(
        default=None, alias="includeDomains"
    )
    exclude_domains: Optional[List[str]] = Field(
        default=None, alias="excludeDomains"
    )
    contents: Optional[SearchMonitorContents] = None

    model_config = {
        "populate_by_name": True,
        "extra": "allow",
        "revalidate_instances": "always",
    }


class SearchMonitorTrigger(BaseModel):
    type: Union[Literal["interval"], str]
    period: str

    model_config = {
        "populate_by_name": True,
        "extra": "allow",
        "revalidate_instances": "always",
    }


class SearchMonitorWebhook(BaseModel):
    url: str
    events: Optional[List[SearchMonitorWebhookEvent]] = None

    model_config = {
        "populate_by_name": True,
        "extra": "allow",
        "revalidate_instances": "always",
    }


class GroundingCitation(BaseModel):
    url: str
    title: str

    model_config = {"populate_by_name": True, "extra": "allow"}


class GroundingEntry(BaseModel):
    field: str
    citations: List[GroundingCitation]
    confidence: Union[Literal["low", "medium", "high"], str]

    model_config = {"populate_by_name": True, "extra": "allow"}


class SearchMonitorRunOutput(BaseModel):
    results: Optional[List[Dict[str, Any]]] = None
    # Any JSON value. Text for a text outputSchema, otherwise JSON matching the schema.
    content: Optional[Any] = None
    grounding: Optional[List[GroundingEntry]] = None

    model_config = {"populate_by_name": True, "extra": "allow"}


# --- Main resource types ---


class SearchMonitor(BaseModel):
    id: str
    type: Literal["search"] = Field(
        default="search", description="The type of monitor."
    )
    name: Optional[str] = None
    status: SearchMonitorStatus
    search: SearchMonitorSearch
    trigger: Optional[SearchMonitorTrigger] = None
    output_schema: Optional[Dict[str, Any]] = Field(
        default=None, alias="outputSchema"
    )
    metadata: Optional[Dict[str, str]] = None
    webhook: SearchMonitorWebhook
    next_run_at: Optional[str] = Field(default=None, alias="nextRunAt")
    created_at: str = Field(alias="createdAt")
    updated_at: str = Field(alias="updatedAt")

    model_config = {"populate_by_name": True, "extra": "allow"}


class CreateSearchMonitorResponse(SearchMonitor):
    webhook_secret: str = Field(alias="webhookSecret")

    model_config = {"populate_by_name": True, "extra": "allow"}


class SearchMonitorRun(BaseModel):
    id: str
    monitor_id: str = Field(alias="monitorId")
    type: Literal["search"] = Field(
        default="search", description="The type of monitor that produced the run."
    )
    status: SearchMonitorRunStatus
    output: Optional[SearchMonitorRunOutput] = None
    fail_reason: Optional[SearchMonitorRunFailReason] = Field(
        default=None, alias="failReason"
    )
    started_at: Optional[str] = Field(default=None, alias="startedAt")
    completed_at: Optional[str] = Field(default=None, alias="completedAt")
    failed_at: Optional[str] = Field(default=None, alias="failedAt")
    cancelled_at: Optional[str] = Field(default=None, alias="cancelledAt")
    duration_ms: Optional[int] = Field(default=None, alias="durationMs")
    created_at: str = Field(alias="createdAt")
    updated_at: str = Field(alias="updatedAt")

    model_config = {"populate_by_name": True, "extra": "allow"}


# --- URL monitors ---


class UrlMonitor(BaseModel):
    """A monitor that checks one or more pages on a schedule and reports what changed."""

    id: str
    type: Literal["url"] = Field(description="The type of monitor.")
    name: Optional[str] = None
    status: SearchMonitorStatus
    url: Optional[str] = Field(
        default=None,
        description="The page to check. Set when the monitor checks a single page.",
    )
    urls: Optional[List[str]] = Field(
        default=None,
        description="The pages to check, in response order. Set when the monitor checks several pages.",
    )
    instructions: Optional[str] = Field(
        default=None,
        description="Only changes that satisfy these instructions are reported. None reports any text change.",
    )
    trigger: Optional[SearchMonitorTrigger] = None
    output_schema: Optional[Dict[str, Any]] = Field(
        default=None, alias="outputSchema"
    )
    metadata: Optional[Dict[str, str]] = None
    webhook: SearchMonitorWebhook
    next_run_at: Optional[str] = Field(default=None, alias="nextRunAt")
    created_at: str = Field(alias="createdAt")
    updated_at: str = Field(alias="updatedAt")

    model_config = {"populate_by_name": True, "extra": "allow"}


class CreateUrlMonitorResponse(UrlMonitor):
    webhook_secret: str = Field(alias="webhookSecret")

    model_config = {"populate_by_name": True, "extra": "allow"}


class UrlChangePageError(BaseModel):
    """Why a page could not be fetched or compared."""

    tag: str

    model_config = {"populate_by_name": True, "extra": "allow"}


class UrlChangePageUnchanged(BaseModel):
    """A page with no reported change. The first check, a check with no change, or a page error."""

    url: str
    has_change: Literal[False] = Field(alias="hasChange")
    status_code: Optional[int] = Field(
        default=None,
        alias="statusCode",
        description="HTTP response status. None when the fetch did not return one.",
    )
    fetched_at: Optional[str] = Field(
        default=None,
        alias="fetchedAt",
        description="When this copy of the page was fetched. None when the fetch failed.",
    )
    previous_fetched_at: Optional[str] = Field(
        default=None,
        alias="previousFetchedAt",
        description="When the copy compared against was fetched. None on the first check.",
    )
    error: Optional[UrlChangePageError] = Field(
        default=None,
        description="Set when the page could not be fetched or compared.",
    )

    model_config = {"populate_by_name": True, "extra": "allow"}


class UrlChangePageChanged(BaseModel):
    """A page with a reported change."""

    url: str
    has_change: Literal[True] = Field(alias="hasChange")
    status_code: Optional[int] = Field(
        default=None,
        alias="statusCode",
        description="HTTP response status. None when the fetch did not return one.",
    )
    fetched_at: Optional[str] = Field(
        default=None,
        alias="fetchedAt",
        description="When this copy of the page was fetched.",
    )
    previous_fetched_at: Optional[str] = Field(
        default=None,
        alias="previousFetchedAt",
        description="When the copy compared against was fetched.",
    )
    content: Any = Field(
        description="A text summary of the change, or JSON matching the monitor's outputSchema.",
    )
    diff: str = Field(description="The raw text diff between the two copies.")

    model_config = {"populate_by_name": True, "extra": "allow"}


class UnknownUrlChangePage(BaseModel):
    """A page result whose ``hasChange`` this SDK version does not recognize. Its other fields are kept as extra attributes."""

    url: str
    has_change: Any = Field(default=None, alias="hasChange")
    status_code: Optional[int] = Field(default=None, alias="statusCode")
    fetched_at: Optional[str] = Field(default=None, alias="fetchedAt")
    previous_fetched_at: Optional[str] = Field(
        default=None, alias="previousFetchedAt"
    )

    model_config = {"populate_by_name": True, "extra": "allow"}


def _has_change_tag(value: Any) -> str:
    if isinstance(value, Mapping):
        has_change = value.get("hasChange", value.get("has_change"))
    else:
        has_change = getattr(value, "has_change", None)
    if has_change is True:
        return "changed"
    if has_change is False:
        return "unchanged"
    return UNKNOWN_TAG


UrlChangePage = Annotated[
    Union[
        Annotated[UrlChangePageUnchanged, Tag("unchanged")],
        Annotated[UrlChangePageChanged, Tag("changed")],
        Annotated[UnknownUrlChangePage, Tag(UNKNOWN_TAG)],
    ],
    Discriminator(_has_change_tag),
]
"""One page's result in a URL monitor run, told apart by ``has_change``."""


class UrlChangeOutput(BaseModel):
    """The pages a URL monitor run checked, in the monitor's URL order."""

    results: List[UrlChangePage]
    has_more: bool = Field(
        default=False,
        alias="hasMore",
        description="Whether more results follow. Pass next_cursor to runs.get to read them.",
    )
    next_cursor: Optional[str] = Field(default=None, alias="nextCursor")

    model_config = {"populate_by_name": True, "extra": "allow"}


class UrlMonitorRun(BaseModel):
    id: str
    monitor_id: str = Field(alias="monitorId")
    type: Literal["url"] = Field(
        description="The type of monitor that produced the run."
    )
    status: SearchMonitorRunStatus
    output: Optional[UrlChangeOutput] = Field(
        default=None,
        description="The pages the run checked. None until the run completes.",
    )
    fail_reason: Optional[SearchMonitorRunFailReason] = Field(
        default=None, alias="failReason"
    )
    started_at: Optional[str] = Field(default=None, alias="startedAt")
    completed_at: Optional[str] = Field(default=None, alias="completedAt")
    failed_at: Optional[str] = Field(default=None, alias="failedAt")
    cancelled_at: Optional[str] = Field(default=None, alias="cancelledAt")
    duration_ms: Optional[int] = Field(default=None, alias="durationMs")
    created_at: str = Field(alias="createdAt")
    updated_at: str = Field(alias="updatedAt")

    model_config = {"populate_by_name": True, "extra": "allow"}


# --- Monitors of any type ---


class UnknownMonitor(BaseModel):
    """A monitor whose ``type`` this SDK version does not list. Its other fields are kept as extra attributes."""

    id: str
    type: str
    name: Optional[str] = None
    status: SearchMonitorStatus
    trigger: Optional[SearchMonitorTrigger] = None
    output_schema: Optional[Dict[str, Any]] = Field(
        default=None, alias="outputSchema"
    )
    metadata: Optional[Dict[str, str]] = None
    webhook: SearchMonitorWebhook
    next_run_at: Optional[str] = Field(default=None, alias="nextRunAt")
    created_at: str = Field(alias="createdAt")
    updated_at: str = Field(alias="updatedAt")

    model_config = {"populate_by_name": True, "extra": "allow"}


class UnknownCreateMonitorResponse(UnknownMonitor):
    """A created monitor whose ``type`` this SDK version does not list."""

    webhook_secret: str = Field(alias="webhookSecret")

    model_config = {"populate_by_name": True, "extra": "allow"}


class UnknownMonitorRun(BaseModel):
    """A run of a monitor whose ``type`` this SDK version does not list. Its other fields are kept as extra attributes."""

    id: str
    monitor_id: str = Field(alias="monitorId")
    type: str
    status: SearchMonitorRunStatus
    output: Any = None
    fail_reason: Optional[SearchMonitorRunFailReason] = Field(
        default=None, alias="failReason"
    )
    started_at: Optional[str] = Field(default=None, alias="startedAt")
    completed_at: Optional[str] = Field(default=None, alias="completedAt")
    failed_at: Optional[str] = Field(default=None, alias="failedAt")
    cancelled_at: Optional[str] = Field(default=None, alias="cancelledAt")
    duration_ms: Optional[int] = Field(default=None, alias="durationMs")
    created_at: str = Field(alias="createdAt")
    updated_at: str = Field(alias="updatedAt")

    model_config = {"populate_by_name": True, "extra": "allow"}


AnyMonitor = Annotated[
    Union[
        Annotated[SearchMonitor, Tag("search")],
        Annotated[UrlMonitor, Tag("url")],
        Annotated[UnknownMonitor, Tag(UNKNOWN_TAG)],
    ],
    tag_discriminator("type", SearchMonitor, UrlMonitor, missing="search"),
]
"""A monitor of any type, told apart by ``type``. A monitor without ``type`` is a search monitor."""

AnyCreateMonitorResponse = Annotated[
    Union[
        Annotated[CreateSearchMonitorResponse, Tag("search")],
        Annotated[CreateUrlMonitorResponse, Tag("url")],
        Annotated[UnknownCreateMonitorResponse, Tag(UNKNOWN_TAG)],
    ],
    tag_discriminator(
        "type", CreateSearchMonitorResponse, CreateUrlMonitorResponse, missing="search"
    ),
]
"""A created monitor of any type, with its webhook secret."""

AnyMonitorRun = Annotated[
    Union[
        Annotated[SearchMonitorRun, Tag("search")],
        Annotated[UrlMonitorRun, Tag("url")],
        Annotated[UnknownMonitorRun, Tag(UNKNOWN_TAG)],
    ],
    tag_discriminator("type", SearchMonitorRun, UrlMonitorRun, missing="search"),
]
"""A run of a monitor of any type, told apart by ``type``. A run without ``type`` is a search monitor run."""


# --- Request params ---


class CreateSearchMonitorParams(BaseModel):
    name: Optional[str] = None
    search: SearchMonitorSearch
    trigger: Optional[SearchMonitorTrigger] = None
    output_schema: Optional[Dict[str, Any]] = Field(
        default=None, alias="outputSchema"
    )
    metadata: Optional[Dict[str, str]] = None
    webhook: SearchMonitorWebhook

    model_config = {"populate_by_name": True}


class UpdateSearchMonitorParams(BaseModel):
    name: Optional[str] = None
    status: Optional[SearchMonitorStatus] = None
    search: Optional[SearchMonitorSearch] = None
    trigger: Optional[SearchMonitorTrigger] = None
    output_schema: Optional[Dict[str, Any]] = Field(
        default=None, alias="outputSchema"
    )
    metadata: Optional[Dict[str, str]] = None
    webhook: Optional[SearchMonitorWebhook] = None

    model_config = {"populate_by_name": True}


class CreateUrlMonitorParams(BaseModel):
    """Parameters to create a URL monitor. Set exactly one of ``url`` or ``urls``."""

    type: Literal["url"] = "url"
    name: Optional[str] = None
    url: Optional[str] = Field(
        default=None, description="The HTTP or HTTPS page to check."
    )
    urls: Optional[List[str]] = Field(
        default=None,
        description="Up to 100 unique HTTP or HTTPS pages to check, in response order.",
    )
    instructions: Optional[str] = Field(
        default=None,
        description=(
            "Only report changes that satisfy these instructions, up to 4096 characters. "
            "Omit to report any text change."
        ),
    )
    trigger: Optional[SearchMonitorTrigger] = None
    output_schema: Optional[Dict[str, Any]] = Field(
        default=None, alias="outputSchema"
    )
    metadata: Optional[Dict[str, str]] = None
    webhook: SearchMonitorWebhook

    model_config = {"populate_by_name": True}

    @model_validator(mode="after")
    def _one_target(self) -> Self:
        if (self.url is None) == (self.urls is None):
            raise ValueError("Set exactly one of url or urls.")
        return self


class UpdateUrlMonitorWebhookParams(BaseModel):
    """Webhook fields to change on a URL monitor. Omitted fields keep their current value."""

    url: Optional[str] = None
    events: Optional[List[SearchMonitorWebhookEvent]] = None

    model_config = {"populate_by_name": True}


_CLEARABLE_URL_MONITOR_FIELDS = ("instructions", "trigger", "output_schema", "metadata")


def _selected(name: str, include: Any, exclude: Any) -> bool:
    """Whether ``model_dump``'s ``include`` and ``exclude`` keep the whole field ``name``."""
    if include is not None and name not in include:
        return False
    if exclude is not None and name in exclude:
        return isinstance(exclude, Mapping) and exclude[name] is not True and exclude[name] is not ...
    return True


class UpdateUrlMonitorParams(BaseModel):
    """Parameters to update a URL monitor. Set at most one of ``url`` or ``urls``.

    Only the fields you set are sent. Set ``instructions``, ``trigger``,
    ``output_schema`` or ``metadata`` to None explicitly to clear it. A None
    ``trigger`` removes the schedule. Changing ``instructions`` starts a new baseline.
    """

    name: Optional[str] = None
    status: Optional[SearchMonitorStatus] = None
    url: Optional[str] = Field(
        default=None, description="Replace the checked pages with this page."
    )
    urls: Optional[List[str]] = Field(
        default=None, description="Replace the checked pages with these pages."
    )
    instructions: Optional[str] = Field(
        default=None,
        description="Only report changes that satisfy these instructions. Set to None to clear them.",
    )
    trigger: Optional[SearchMonitorTrigger] = None
    output_schema: Optional[Dict[str, Any]] = Field(
        default=None, alias="outputSchema"
    )
    metadata: Optional[Dict[str, str]] = None
    webhook: Optional[Union[SearchMonitorWebhook, UpdateUrlMonitorWebhookParams]] = None

    model_config = {"populate_by_name": True}

    @model_validator(mode="after")
    def _at_most_one_target(self) -> Self:
        if self.url is not None and self.urls is not None:
            raise ValueError("Set url or urls, not both.")
        return self

    @model_serializer(mode="wrap")
    def _send_cleared_fields(
        self, handler: SerializerFunctionWrapHandler, info: SerializationInfo
    ) -> Dict[str, Any]:
        data = handler(self)
        for name in _CLEARABLE_URL_MONITOR_FIELDS:
            if not _selected(name, info.include, info.exclude):
                continue
            if name in self.model_fields_set and getattr(self, name) is None:
                alias = type(self).model_fields[name].alias
                data[alias if info.by_alias and alias else name] = None
        return data


# --- Response types ---


class TriggerSearchMonitorResponse(BaseModel):
    triggered: bool

    model_config = {"populate_by_name": True, "extra": "allow"}


class ListSearchMonitorsResponse(BaseModel):
    """A page of search monitors."""

    data: List[SearchMonitor]
    has_more: bool = Field(alias="hasMore")
    next_cursor: Optional[str] = Field(default=None, alias="nextCursor")

    model_config = {"populate_by_name": True, "extra": "allow"}


class ListUrlMonitorsResponse(BaseModel):
    """A page of URL monitors."""

    data: List[UrlMonitor]
    has_more: bool = Field(alias="hasMore")
    next_cursor: Optional[str] = Field(default=None, alias="nextCursor")

    model_config = {"populate_by_name": True, "extra": "allow"}


class ListMonitorsResponse(BaseModel):
    """A page of monitors of any type. Each item is told apart by ``type``."""

    data: List[AnyMonitor]
    has_more: bool = Field(alias="hasMore")
    next_cursor: Optional[str] = Field(default=None, alias="nextCursor")

    model_config = {"populate_by_name": True, "extra": "allow"}


class ListSearchMonitorRunsResponse(BaseModel):
    data: List[AnyMonitorRun]
    has_more: bool = Field(alias="hasMore")
    next_cursor: Optional[str] = Field(default=None, alias="nextCursor")

    model_config = {"populate_by_name": True, "extra": "allow"}
