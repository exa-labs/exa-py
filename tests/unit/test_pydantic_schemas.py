"""Pydantic models and dicts passed as output or summary schemas reach the API as JSON Schema."""

from typing import Any, Dict, List, Optional
from unittest.mock import AsyncMock, Mock

import pytest
from pydantic import BaseModel, Field, create_model

from exa_py import Exa


def sent_answer_schema(output_schema: Any) -> Dict[str, Any]:
    """The outputSchema `Exa.answer` sends for `output_schema`."""
    exa = Exa("test")
    exa.request = Mock(return_value={"answer": "test", "citations": []})
    exa.answer("test", output_schema=output_schema)
    return exa.request.call_args.args[1]["outputSchema"]


class SimpleModel(BaseModel):
    """Simple Pydantic model for testing."""

    name: str = Field(description="The name field")
    age: Optional[int] = Field(default=None, description="The age field")


class SnakeCaseModel(BaseModel):
    """Model with snake_case fields to ensure schema keys are preserved."""

    company_name: str = Field(description="The company name")


class TestIntegrationMocking:
    """Test integration with mocked Exa API calls."""

    def test_summary_with_pydantic_model(self, mocker):
        """Test that summary options work with Pydantic models."""

        # Mock the request method
        mock_request = mocker.patch.object(Exa, "request")
        mock_request.return_value = {
            "results": [],
            "autopromptString": "test",
            "resolvedSearchType": "neural",
        }

        exa = Exa("test_api_key")

        # This should not raise an error and should convert the schema
        exa.search_and_contents("test query", summary={"schema": SimpleModel})

        # Verify the request was called
        mock_request.assert_called_once()

        # Get the actual call arguments
        call_args = mock_request.call_args
        assert call_args[0][0] == "/search"  # endpoint

        # The payload should have the converted schema
        payload = call_args[0][1]
        assert "contents" in payload
        assert "summary" in payload["contents"]
        assert "schema" in payload["contents"]["summary"]

        # The schema should be a dict (converted from Pydantic)
        converted_schema = payload["contents"]["summary"]["schema"]
        assert isinstance(converted_schema, dict)
        assert converted_schema["type"] == "object"

    def test_search_contents_summary_with_pydantic_model(self, mocker):
        """Test that search contents summary schemas accept Pydantic models."""

        mock_request = mocker.patch.object(Exa, "request")
        mock_request.return_value = {
            "results": [],
            "autopromptString": "test",
            "resolvedSearchType": "neural",
        }

        exa = Exa("test_api_key")

        summary = {"schema": SnakeCaseModel}
        contents = {"summary": summary}
        exa.search("test query", contents=contents)
        assert contents["summary"] is summary
        assert summary["schema"] is SnakeCaseModel

        payload = mock_request.call_args[0][1]
        converted_schema = payload["contents"]["summary"]["schema"]
        assert isinstance(converted_schema, dict)
        assert converted_schema["type"] == "object"
        assert "company_name" in converted_schema["properties"]
        assert "companyName" not in converted_schema["properties"]

    @pytest.mark.asyncio
    async def test_async_search_contents_summary_with_pydantic_model(self, mocker):
        """Test that async search contents summary schemas accept Pydantic models."""
        from exa_py import AsyncExa

        mock_response = {
            "results": [],
            "autopromptString": "test",
            "resolvedSearchType": "neural",
        }
        async_exa = AsyncExa("test_api_key")

        mock_req = AsyncMock(return_value=mock_response)
        mocker.patch.object(async_exa, "async_request", new=mock_req)

        summary = {"schema": SnakeCaseModel}
        await async_exa.search("test query", contents={"summary": summary})
        assert summary["schema"] is SnakeCaseModel

        assert mock_req.call_args is not None
        payload = mock_req.call_args[0][1]
        converted_schema = payload["contents"]["summary"]["schema"]
        assert isinstance(converted_schema, dict)
        assert converted_schema["type"] == "object"
        assert "company_name" in converted_schema["properties"]
        assert "companyName" not in converted_schema["properties"]


class DescribedNestedModel(BaseModel):
    child: SimpleModel = Field(description="Child-specific description")
    maybe: Optional[SimpleModel] = None


SIMPLE_MODEL_SCHEMA = {
    "description": "Simple Pydantic model for testing.",
    "properties": {
        "name": {"description": "The name field", "title": "Name", "type": "string"},
        "age": {
            "anyOf": [{"type": "integer"}, {"type": "null"}],
            "default": None,
            "description": "The age field",
            "title": "Age",
        },
    },
    "required": ["name"],
    "title": "SimpleModel",
    "type": "object",
}


@pytest.mark.parametrize("schema", ["invalid", 123, [1, 2, 3]])
def test_an_unsupported_schema_type_is_rejected_without_a_request(schema):
    exa = Exa("test")
    exa.request = Mock()

    with pytest.raises(ValueError, match="Unsupported schema type"):
        exa.answer("test", output_schema=schema)

    exa.request.assert_not_called()


@pytest.mark.parametrize(
    "annotations",
    [
        {"description": "A described child"},
        {"title": "Child title"},
        {"description": "A described child", "examples": [{"name": "Ada"}]},
    ],
)
def test_a_ref_with_annotations_is_inlined_with_them(annotations):
    model = create_model("AnnotatedParent", child=(SimpleModel, Field(**annotations)))
    schema = sent_answer_schema(model)

    assert "$defs" not in schema
    assert "$ref" not in repr(schema)
    child = schema["properties"]["child"]
    for key, value in annotations.items():
        assert child[key] == value
    # The field's annotations must not drop the referenced model's own rules.
    assert child["type"] == "object"
    assert child["properties"]["name"]["type"] == "string"
    assert "name" in child["required"]


@pytest.mark.parametrize(
    "constraints",
    [
        # The model requires `name`; the field adds `age`. Both must hold.
        {"required": ["age"]},
        # Must still see the properties the model's schema evaluates.
        {"unevaluatedProperties": False},
        {"allOf": [{"maxProperties": 2}]},
    ],
)
def test_a_ref_with_constraints_keeps_them_beside_the_model_schema(constraints):
    model = create_model(
        "ConstrainedParent",
        child=(SimpleModel, Field(description="A child", json_schema_extra=constraints)),
    )
    schema = sent_answer_schema(model)

    assert "$ref" not in repr(schema)
    # The $ref's siblings stay at the field's level, and the model schema is applied
    # in place through allOf, ahead of any allOf entries the field already had.
    assert schema["properties"]["child"] == {
        "description": "A child",
        **constraints,
        "allOf": [SIMPLE_MODEL_SCHEMA, *constraints.get("allOf", [])],
    }


def test_an_unresolvable_ref_is_kept_and_its_siblings_are_still_inlined():
    # The external $ref and the #/$defs reference in "items" share one node.
    model = create_model(
        "ExternalParent",
        children=(
            List[SimpleModel],
            Field(json_schema_extra={"$ref": "https://example.com/external.json"}),
        ),
    )
    schema = sent_answer_schema(model)

    children = schema["properties"]["children"]
    assert children["$ref"] == "https://example.com/external.json"
    assert children["items"] == SIMPLE_MODEL_SCHEMA


@pytest.mark.parametrize("asynchronous", [False, True])
def test_answer_sends_a_described_nested_schema_fully_inlined(asynchronous):
    import asyncio
    from exa_py import AsyncExa

    response = {"answer": "test", "citations": []}
    if asynchronous:
        client = AsyncExa("test")
        client.async_request = AsyncMock(return_value=response)
        asyncio.run(client.answer("test", output_schema=DescribedNestedModel))
        request_mock = client.async_request
    else:
        client = Exa("test")
        client.request = Mock(return_value=response)
        client.answer("test", output_schema=DescribedNestedModel)
        request_mock = client.request

    schema = request_mock.call_args.args[1]["outputSchema"]
    assert "$defs" not in schema
    assert "$ref" not in repr(schema)
    assert schema["properties"]["child"] == {**SIMPLE_MODEL_SCHEMA, "description": "Child-specific description"}
    assert schema["properties"]["maybe"]["anyOf"] == [SIMPLE_MODEL_SCHEMA, {"type": "null"}]


SNAKE_CASE_SCHEMA = {
    "type": "object",
    "properties": {"company_name": {"type": "string"}},
}


@pytest.mark.parametrize("schema", [SNAKE_CASE_SCHEMA, SnakeCaseModel], ids=["dict", "pydantic"])
@pytest.mark.parametrize("asynchronous", [False, True], ids=["sync", "async"])
def test_stream_search_sends_a_summary_schema_as_search_does(asynchronous, schema):
    import asyncio
    from exa_py import AsyncExa

    contents = {"summary": {"schema": schema}}
    stream = Mock(status_code=200)
    if asynchronous:
        client = AsyncExa("test")
        client.async_request = AsyncMock(return_value=stream)
        asyncio.run(client.stream_search("test", contents=contents))
        request_mock = client.async_request
    else:
        client = Exa("test")
        client.request = Mock(return_value=stream)
        client.stream_search("test", contents=contents)
        request_mock = client.request

    sent = request_mock.call_args.args[1]["contents"]["summary"]["schema"]
    assert isinstance(sent, dict)
    assert sent["type"] == "object"
    assert list(sent["properties"]) == ["company_name"]
    assert contents["summary"]["schema"] is schema


@pytest.mark.parametrize(
    "method", ["get_contents", "search_and_contents", "find_similar_and_contents"]
)
@pytest.mark.parametrize("asynchronous", [False, True], ids=["sync", "async"])
def test_summary_options_keep_the_callers_pydantic_model(method, asynchronous):
    import asyncio

    from exa_py import AsyncExa

    options = {"schema": SnakeCaseModel, "query": "extract the company name"}
    if asynchronous:
        client = AsyncExa("test")
        client.async_request = AsyncMock(return_value={"results": []})
        asyncio.run(getattr(client, method)("https://example.com/", summary=options))
    else:
        client = Exa("test")
        client.request = Mock(return_value={"results": []})
        getattr(client, method)("https://example.com/", summary=options)

    assert options == {"schema": SnakeCaseModel, "query": "extract the company name"}
