"""Lenient deserialization for API responses (exa_py._response).

Verifies that SDK clients tolerate undocumented server changes across Pydantic
response models—missing required fields, unexpected ``None``, drifted field
types, unknown ``Literal``/``Enum`` values, unknown union variants missing
shared fields, extra keys, and unhashable tags—without breaking strict
``model_validate`` calls, constructors, or ``isinstance`` checks.
"""

from __future__ import annotations

import logging
from datetime import datetime
from types import MappingProxyType
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import TypeAdapter, ValidationError

from exa_py._response import parse_response, parse_union_response
from exa_py.agent.monitors.client import AgentMonitorsClient
from exa_py.agent.monitors.types import (
    AGENT_MONITORS_BETA_HEADER,
    AgentMonitorChange,
    AgentMonitorField,
)
from exa_py.agent.utils import parse_sse_event_lines
from exa_py.monitors.client import SearchMonitorsClient
from exa_py.monitors.types import (
    CreateSearchMonitorParams,
    CreateSearchMonitorResponse,
    SearchMonitor,
    SearchMonitorTrigger,
    UpdateSearchMonitorParams,
)
from exa_py.request_options import apaginate, paginate
from exa_py.websets.events.client import EventsClient
from exa_py.websets.imports.client import AsyncImportsClient, ImportsClient
from exa_py.websets.types import (
    Event,
    MonitorBehaviorSearchConfig,
    UnknownEvent,
    UnknownWebsetEntity,
    UnknownWebsetItemProperties,
    Webset,
    WebsetItem,
    WebsetItemCompanyProperties,
)

NOW = "2026-01-01T00:00:00Z"


def _search_monitor(**overrides):
    return {
        "id": "sm_1",
        "status": "active",
        "search": {"query": "q"},
        "trigger": {"type": "interval", "period": "1d"},
        "webhook": {"url": "https://example.com/hook"},
        "createdAt": NOW,
        "updatedAt": NOW,
        **overrides,
    }


def _webset(**overrides):
    return {
        "id": "ws_1",
        "object": "webset",
        "status": "idle",
        "dashboardUrl": "https://websets.exa.ai/ws_1",
        "searches": [],
        "enrichments": [],
        "monitors": [],
        "createdAt": NOW,
        "updatedAt": NOW,
        **overrides,
    }


class TestBackwardsCompatibility:
    def test_existing_classes_remain_callable_and_strict(self):
        trigger = SearchMonitorTrigger(type="interval", period="1d")
        assert isinstance(trigger, SearchMonitorTrigger)
        assert SearchMonitorTrigger.model_validate({"type": "interval", "period": "1h"}).period == "1h"

        created = CreateSearchMonitorParams(
            search={"query": "q"},
            trigger=trigger,
            webhook={"url": "https://example.com/hook"},
        )
        assert created.trigger is not None and created.trigger.period == "1d"
        assert UpdateSearchMonitorParams(trigger=trigger).trigger is not None

        change = AgentMonitorChange.model_validate(
            {
                "type": "content.upserted",
                "entity": {"id": "e_1"},
                "field": {"id": "f_1", "name": "price"},
                "content": {"value": "10", "updatedAt": NOW},
                "version": 1,
                "createdAt": NOW,
            }
        )
        assert isinstance(change, AgentMonitorChange)

        with pytest.raises(ValidationError):
            SearchMonitor.model_validate(_search_monitor(trigger={"type": "on_event"}))

        with pytest.raises(ValidationError):
            SearchMonitor.model_validate(_search_monitor(trigger={"type": {}}))


class TestLenientResponseParsing:
    def test_monitors_list_keeps_valid_and_drifted_items(self):
        mock_client = MagicMock()
        mock_client.request.return_value = {
            "data": [
                _search_monitor(id="sm_1"),
                _search_monitor(
                    id="sm_2",
                    statusReason="paused_by_system",
                    trigger={"type": "on_event", "debounceMs": 500},
                ),
            ],
            "hasMore": False,
            "nextCursor": None,
        }
        page = SearchMonitorsClient(mock_client).list()
        assert len(page.data) == 2

        first, second = page.data
        assert isinstance(first.trigger, SearchMonitorTrigger)
        assert first.trigger.period == "1d"

        assert isinstance(second.trigger, SearchMonitorTrigger)
        assert second.trigger.type == "on_event"
        assert not hasattr(second.trigger, "period")
        assert getattr(second.trigger, "period", None) is None
        assert second.trigger.model_extra == {"debounceMs": 500}
        assert "period" not in second.trigger.model_dump()
        assert second.model_extra == {"statusReason": "paused_by_system"}

    def test_monitors_extra_fields_preserved_on_valid_fast_path(self):
        mock_client = MagicMock()
        mock_client.request.return_value = _search_monitor(statusReason="manual")
        monitor = SearchMonitorsClient(mock_client).get("sm_1")
        assert monitor.model_extra == {"statusReason": "manual"}

    def test_agent_monitor_change_missing_variant_fields(self):
        mock_client = MagicMock()
        mock_client.request.return_value = {
            "data": [
                {"type": "entity.archived", "entityId": "e_1", "version": "v2"},
            ],
            "hasMore": False,
            "nextCursor": None,
        }
        page = AgentMonitorsClient(mock_client).changes.list("am_1", betas=[AGENT_MONITORS_BETA_HEADER])
        change = page.data[0]
        assert isinstance(change, AgentMonitorChange)
        assert change.type == "entity.archived"
        assert change.version == "v2"
        assert not hasattr(change, "entity")
        assert change.model_extra == {"entityId": "e_1"}

    def test_events_client_get_and_list_missing_shared_fields(self):
        mock_client = MagicMock()
        drifted_event = {
            "id": "ev_2",
            "object": "event",
            "type": "webset.archived",
            "createdAt": NOW,
            "reason": "expired",
        }
        mock_client.request.return_value = drifted_event
        event = EventsClient(mock_client).get("ev_2")
        assert isinstance(event, UnknownEvent)
        assert event.type == "webset.archived"
        assert isinstance(event.created_at, datetime)
        assert not hasattr(event, "data")
        assert event.model_extra == {"reason": "expired"}

        mock_client.request.return_value = {
            "data": [{"id": "ev_3", "type": "webset.archived"}],
            "hasMore": False,
            "nextCursor": None,
        }
        page = EventsClient(mock_client).list()
        assert isinstance(page.data[0], UnknownEvent)
        assert not hasattr(page.data[0], "created_at")

    def test_forward_ref_unions_keep_valid_and_fallback_variants(self):
        unknown_item = parse_response(
            WebsetItem,
            {
                "id": "i_1",
                "properties": {"type": "job_posting", "title": "Engineer"},
                "createdAt": NOW,
            },
        )
        assert isinstance(unknown_item.properties, UnknownWebsetItemProperties)
        assert getattr(unknown_item.properties, "title") == "Engineer"
        assert isinstance(unknown_item.created_at, datetime)

        valid_props_missing_date = parse_response(
            WebsetItem,
            {
                "id": "i_2",
                "properties": {
                    "type": "company",
                    "url": "https://exa.ai",
                    "description": "Search",
                    "company": {"name": "Exa"},
                },
            },
        )
        assert isinstance(valid_props_missing_date.properties, WebsetItemCompanyProperties)

        cfg = parse_response(
            MonitorBehaviorSearchConfig,
            {"entity": {"type": "new_kind", "extraField": 1}},
        )
        assert isinstance(cfg.entity, UnknownWebsetEntity)
        assert getattr(cfg.entity, "extraField") == 1

    def test_unknown_literal_null_type_drift_and_reserved_extra_keys(self):
        ws = parse_response(
            Webset,
            _webset(
                object="webset_v2",
                createdAt="not-a-date",
                cls="reserved-name",
                _fields_set="also-reserved",
            ),
        )
        assert ws.object == "webset_v2"
        assert ws.created_at == "not-a-date"
        assert isinstance(ws.updated_at, datetime)
        assert ws.model_extra == {"cls": "reserved-name", "_fields_set": "also-reserved"}

        null_period = parse_response(
            SearchMonitor,
            _search_monitor(trigger={"type": "on_event", "period": None}),
        )
        assert null_period.trigger is not None
        assert null_period.trigger.period is None

        unhashable_tag = parse_response(
            WebsetItem,
            {"id": "i_3", "properties": {"type": {"nested": 1}}},
        )
        assert isinstance(unhashable_tag.properties, UnknownWebsetItemProperties)

        proxy_input = MappingProxyType(_search_monitor(trigger={"type": "on_event"}))
        parsed_proxy = parse_response(SearchMonitor, proxy_input)
        assert parsed_proxy.trigger is not None and parsed_proxy.trigger.type == "on_event"

    def test_non_mapping_top_level_still_raises(self):
        with pytest.raises(ValidationError):
            parse_response(SearchMonitor, ["not", "an", "object"])
        with pytest.raises(ValidationError):
            parse_union_response(TypeAdapter(Event), Event, "not-an-object")

    def test_sse_event_with_non_dict_json_data_does_not_crash(self):
        event = parse_sse_event_lines(["id: 1", "event: custom", 'data: ["a", "b"]'])
        assert event is not None
        assert event.event == "custom"
        assert event.data == ["a", "b"]

    def test_fallback_debug_log_omits_sensitive_input_values(self, caplog):
        secret = "whsec_super_secret_do_not_log"
        payload = _search_monitor(trigger={"type": "on_event"}, webhookSecret=secret)
        with caplog.at_level(logging.DEBUG, logger="exa_py"):
            created = parse_response(CreateSearchMonitorResponse, payload)
        assert created.webhook_secret == secret
        assert caplog.text
        assert secret not in caplog.text
        assert "whsec_" not in caplog.text

    def test_fallback_preserves_model_config_and_before_validators(self):
        ws = parse_response(Webset, _webset(id="  ws_trimmed  ", createdAt="not-a-date"))
        assert ws.id == "ws_trimmed"

        field = parse_response(
            AgentMonitorField,
            {"id": "f_1", "name": "price", "type": "static"},
        )
        assert field.mode == "static"
        assert not hasattr(field, "description")

    def test_constructed_trigger_is_revalidated_on_write_params(self):
        drifted = parse_response(SearchMonitor, _search_monitor(trigger={"type": "on_event"}))
        assert drifted.trigger is not None
        with pytest.raises(ValidationError):
            CreateSearchMonitorParams(
                search={"query": "q"},
                trigger=drifted.trigger,
                webhook={"url": "https://example.com/hook"},
            )
        with pytest.raises(ValidationError):
            UpdateSearchMonitorParams(trigger=drifted.trigger)

    def test_paginate_rejects_non_list_data(self):
        bad_page = parse_response(
            SearchMonitor,
            _search_monitor(),
        )
        object.__setattr__(bad_page, "data", {"unexpected": "dict"})
        with pytest.raises(TypeError, match="list"):
            list(paginate(lambda _c, _e: bad_page, {}))

    @pytest.mark.asyncio
    async def test_apaginate_rejects_non_list_data(self):
        bad_page = MagicMock(data="not-a-list", has_more=False, next_cursor=None)
        async def fetch(_c, _e):
            return bad_page
        with pytest.raises(TypeError, match="list"):
            [item async for item in apaginate(fetch, {})]

    def test_imports_create_does_not_upload_when_id_missing(self):
        mock_client = MagicMock()
        mock_client.request.return_value = {"uploadUrl": "https://upload.example.com/put"}
        with patch("exa_py.websets.imports.client._upload_csv") as upload_mock:
            with pytest.raises(ValueError, match="id"):
                ImportsClient(mock_client).create(
                    {"size": 10, "count": 1, "format": "csv", "entity": {"type": "company"}},
                    csv_data="name\nExa\n",
                )
            upload_mock.assert_not_called()

    @pytest.mark.asyncio
    async def test_async_imports_create_does_not_upload_when_id_missing(self):
        mock_client = MagicMock()
        mock_client.async_request = AsyncMock(
            return_value={"uploadUrl": "https://upload.example.com/put"}
        )
        with patch("exa_py.websets.imports.client._async_upload_csv", new=AsyncMock()) as upload_mock:
            with pytest.raises(ValueError, match="id"):
                await AsyncImportsClient(mock_client).create(
                    {"size": 10, "count": 1, "format": "csv", "entity": {"type": "company"}},
                    csv_data="name\nExa\n",
                )
            upload_mock.assert_not_called()
