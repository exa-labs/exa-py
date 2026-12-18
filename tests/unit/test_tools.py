import json
from types import SimpleNamespace

import pytest

from exa_py import AsyncExa, Exa
from exa_py.api import SearchNotice


def response(*results):
    return SimpleNamespace(results=list(results))


def result(**kwargs):
    return SimpleNamespace(
        title=kwargs.get("title", "Example"),
        url=kwargs.get("url", "https://example.com"),
        published_date=kwargs.get("published_date"),
        author=kwargs.get("author"),
        highlights=kwargs.get("highlights"),
        text=kwargs.get("text"),
        summary=kwargs.get("summary"),
    )


def test_openai_tool_is_wire_safe_and_has_query_and_objective_schema(monkeypatch):
    exa = Exa("test")
    setattr(exa, "search", lambda query, **kwargs: response(result(highlights=["A fact"])))
    tool = exa.openai.web_search()

    assert list(tool) == ["type", "function"]
    assert json.loads(json.dumps(tool)) == tool
    assert tool["function"]["parameters"]["required"] == ["query", "objective"]
    assert "$schema" not in tool["function"]["parameters"]
    assert "title" not in tool["function"]["parameters"]
    assert "description" not in tool["function"]["parameters"]
    assert set(tool["function"]["parameters"]["properties"]) == {"query", "objective"}
    assert "run" not in json.dumps(tool)
    assert "A fact" in tool.run({"query": "news"})


@pytest.mark.parametrize("client_class", [Exa, AsyncExa])
def test_web_search_schema_advertises_objective_as_required(client_class):
    exa = client_class("test")
    schemas = [
        exa.tools.web_search().input_schema,
        exa.openai.web_search()["function"]["parameters"],
        exa.openai.responses.web_search()["parameters"],
        exa.anthropic.web_search()["input_schema"],
    ]
    for schema in schemas:
        assert schema["required"] == ["query", "objective"]
        # A required field advertises a plain non-null string with no default.
        objective = dict(schema["properties"]["objective"])
        objective.pop("description")
        objective.pop("title", None)
        assert objective == {"type": "string", "minLength": 1, "maxLength": 4096}


def test_web_search_forwards_objective_only_when_provided():
    exa = Exa("test")
    seen = []

    def search(query, **kwargs):
        seen.append(kwargs)
        return response(result(highlights=["x"]))

    setattr(exa, "search", search)
    tool = exa.tools.web_search()

    tool.run({"query": "q", "objective": "Compare H100 pricing for a cost report"})
    tool.run({"query": "q"})
    tool.run({"query": "q", "objective": None})
    empty = tool.run({"query": "q", "objective": ""})

    assert seen[0]["objective"] == "Compare H100 pricing for a cost report"
    assert "objective" not in seen[1]
    assert "objective" not in seen[2]
    assert empty.startswith("Error:") and "objective" in empty
    assert len(seen) == 3

    exa.openai.handle_tool_calls(
        {
            "tool_calls": [
                {
                    "id": "1",
                    "function": {
                        "name": "web_search",
                        "arguments": '{"query":"q","objective":"From chat"}',
                    },
                }
            ]
        }
    )
    assert seen[-1]["objective"] == "From chat"


def test_model_objective_overrides_configured_objective():
    exa = Exa("test")
    seen = []

    def search(query, **kwargs):
        seen.append(kwargs)
        return response(result(highlights=["x"]))

    setattr(exa, "search", search)
    tool = exa.anthropic.web_search(objective="Configured goal")

    tool.run({"query": "q", "objective": "Model goal"})
    tool.run({"query": "q"})

    assert seen[0]["objective"] == "Model goal"
    assert seen[1]["objective"] == "Configured goal"


@pytest.mark.asyncio
async def test_async_web_search_forwards_objective_only_when_provided():
    exa = AsyncExa("test")
    seen = []

    async def search(query, **kwargs):
        seen.append(kwargs)
        return response(result(highlights=["x"]))

    setattr(exa, "search", search)
    tool = exa.tools.web_search()

    await tool.run({"query": "q", "objective": "Compare H100 pricing"})
    await tool.run({"query": "q"})
    await tool.run({"query": "q", "objective": None})
    empty = await tool.run({"query": "q", "objective": ""})

    assert seen[0]["objective"] == "Compare H100 pricing"
    assert "objective" not in seen[1]
    assert "objective" not in seen[2]
    assert empty.startswith("Error:") and "objective" in empty
    assert len(seen) == 3

    await exa.anthropic.handle_tool_use(
        {
            "content": [
                {
                    "type": "tool_use",
                    "id": "u",
                    "name": "web_search",
                    "input": {"query": "q", "objective": "From Anthropic"},
                }
            ]
        }
    )
    assert seen[-1]["objective"] == "From Anthropic"


def test_search_defaults_and_configured_options(monkeypatch):
    exa = Exa("test")
    seen = {}

    def search(query, **kwargs):
        seen.update(kwargs)
        return response(result(highlights=["x"]))

    setattr(exa, "search", search)
    exa.openai.web_search(num_results=4, type="auto").run({"query": "q"})
    assert seen["num_results"] == 4
    assert seen["type"] == "auto"
    assert seen["contents"] == {"highlights": True}


def test_explicit_content_limits():
    exa = Exa("test")
    seen = {}

    def search(query, **kwargs):
        seen.update(kwargs)
        return response(result(highlights=["x"]))

    setattr(exa, "search", search)
    tool = exa.openai.web_search(
        num_results=2,
        contents={"highlights": {"max_characters": 5000}},
    )
    tool.run({"query": "q"})
    assert seen["contents"]["highlights"]["max_characters"] == 5000


def test_model_visible_errors():
    exa = Exa("test")
    setattr(exa, "search", lambda query, **kwargs: response(
        result(title="Long", highlights=["x" * 200])
    ))
    tool = exa.tools.web_search()
    assert "x" * 200 in tool.run({"query": "q"})
    assert tool.execute({"query": "q"}).results[0].title == "Long"

    assert "Error:" in tool.run("bad")

    setattr(exa, "search", lambda query, **kwargs: (_ for _ in ()).throw(ValueError("upstream")))
    assert tool.run({"query": "q"}) == "Error: upstream"


def test_handlers_parallel_calls_and_unknown_tools():
    exa = Exa("test")
    calls = []

    def search(query, **kwargs):
        calls.append(query)
        return response(result(highlights=[query]))

    setattr(exa, "search", search)
    tool = exa.openai.web_search()
    message = {
        "tool_calls": [
            {"id": "1", "function": {"name": "web_search", "arguments": '{"query":"a"}'}},
            {"id": "2", "function": {"name": "web_search", "arguments": '{"query":"b"}'}},
            {"id": "3", "function": {"name": "other", "arguments": "{}"}},
        ]
    }
    outputs = exa.openai.handle_tool_calls(message)
    assert outputs == [
        {"role": "tool", "tool_call_id": "1", "content": "Title: Example\nURL: https://example.com\nPublished: N/A\nAuthor: N/A\nHighlights:\na"},
        {"role": "tool", "tool_call_id": "2", "content": "Title: Example\nURL: https://example.com\nPublished: N/A\nAuthor: N/A\nHighlights:\nb"},
        {"role": "tool", "tool_call_id": "3", "content": 'Error: unknown tool "other"'},
    ]
    assert calls == ["a", "b"]
    assert exa.openai.handle_tool_calls(message, tools=[]) == [
        {"role": "tool", "tool_call_id": "1", "content": 'Error: unknown tool "web_search"'},
        {"role": "tool", "tool_call_id": "2", "content": 'Error: unknown tool "web_search"'},
        {"role": "tool", "tool_call_id": "3", "content": 'Error: unknown tool "other"'},
    ]
    assert tool.name == "web_search"

    mixed = exa.openai.handle_tool_calls(
        message,
        tools=[tool, {"type": "function", "function": {"name": "other"}}],
    )
    assert [m["tool_call_id"] for m in mixed] == ["1", "2", "3"]
    assert "Highlights" in mixed[0]["content"]
    assert mixed[2]["content"] == 'Error: unknown tool "other"'


def test_custom_name_and_description_propagate():
    exa = Exa("test")
    setattr(exa, "search", lambda query, **kwargs: response(result(highlights=["custom hit"])))

    chat_tool = exa.openai.web_search(name="exa_web_search", description="Exa search")
    assert chat_tool["function"]["name"] == "exa_web_search"
    assert chat_tool["function"]["description"] == "Exa search"
    assert chat_tool.name == "exa_web_search"
    assert chat_tool.description == "Exa search"

    responses_tool = exa.openai.responses.web_search(
        name="exa_web_search", description="Exa search"
    )
    assert responses_tool["name"] == "exa_web_search"
    assert responses_tool["description"] == "Exa search"

    anthropic_tool = exa.anthropic.web_search(name="exa_web_search", description="Exa search")
    assert anthropic_tool == {
        "name": "exa_web_search",
        "description": "Exa search",
        "input_schema": anthropic_tool.json_schema,
    }

    default_tool = exa.openai.web_search()
    assert default_tool["function"]["name"] == "web_search"

    outputs = exa.openai.handle_tool_calls(
        {
            "tool_calls": [
                {"id": "1", "function": {"name": "exa_web_search", "arguments": '{"query":"q"}'}},
                {"id": "2", "function": {"name": "web_search", "arguments": '{"query":"q"}'}},
            ]
        }
    )
    assert all("custom hit" in output["content"] for output in outputs)
    assert [output["tool_call_id"] for output in outputs] == ["1", "2"]

    responses_outputs = exa.openai.responses.handle_tool_calls(
        [
            {
                "type": "function_call",
                "name": "exa_web_search",
                "call_id": "c",
                "arguments": '{"query":"q"}',
            }
        ]
    )
    assert "custom hit" in responses_outputs[0]["output"]

    anthropic_outputs = exa.anthropic.handle_tool_use(
        {"content": [{"type": "tool_use", "id": "u", "name": "exa_web_search", "input": {"query": "q"}}]}
    )
    assert "custom hit" in anthropic_outputs[0]["content"]


def test_custom_name_and_description_not_passed_to_search():
    exa = Exa("test")
    seen = {}

    def search(query, **kwargs):
        seen["query"] = query
        seen["kwargs"] = kwargs
        return response(result(highlights=["x"]))

    setattr(exa, "search", search)
    tool = exa.anthropic.web_search(
        name="exa_web_search",
        description="Exa search",
        num_results=3,
        category="news",
    )
    tool.run({"query": "q"})
    assert seen["query"] == "q"
    assert seen["kwargs"] == {
        "type": "auto",
        "num_results": 3,
        "contents": {"highlights": True},
        "category": "news",
    }


def test_differently_named_tools_coexist():
    exa = Exa("test")
    requests = []

    def search(query, **kwargs):
        requests.append((query, kwargs))
        return response(result(highlights=[query]))

    setattr(exa, "search", search)
    exa.openai.web_search()
    exa.openai.web_search(name="news_search", category="news", num_results=3)

    outputs = exa.openai.handle_tool_calls(
        {
            "tool_calls": [
                {"id": "1", "function": {"name": "web_search", "arguments": '{"query":"a"}'}},
                {"id": "2", "function": {"name": "news_search", "arguments": '{"query":"b"}'}},
            ]
        }
    )
    assert [output["tool_call_id"] for output in outputs] == ["1", "2"]
    assert requests == [
        ("a", {"type": "auto", "num_results": 10, "contents": {"highlights": True}}),
        (
            "b",
            {
                "type": "auto",
                "num_results": 3,
                "contents": {"highlights": True},
                "category": "news",
            },
        ),
    ]


def test_unknown_tool_calls_produce_error_outputs():
    exa = Exa("test")
    setattr(exa, "search", lambda query, **kwargs: response(result(highlights=["ok"])))
    exa.openai.web_search()

    chat_outputs = exa.openai.handle_tool_calls(
        {"tool_calls": [{"id": "1", "function": {"name": "missing", "arguments": "{}"}}]}
    )
    assert chat_outputs == [
        {"role": "tool", "tool_call_id": "1", "content": 'Error: unknown tool "missing"'}
    ]

    responses_outputs = exa.openai.responses.handle_tool_calls(
        [{"type": "function_call", "name": "missing", "call_id": "c", "arguments": "{}"}]
    )
    assert responses_outputs == [
        {
            "type": "function_call_output",
            "call_id": "c",
            "output": 'Error: unknown tool "missing"',
        }
    ]

    anthropic_outputs = exa.anthropic.handle_tool_use(
        {"content": [{"type": "tool_use", "id": "u", "name": "missing", "input": {}}]}
    )
    assert anthropic_outputs == [
        {
            "type": "tool_result",
            "tool_use_id": "u",
            "content": 'Error: unknown tool "missing"',
        }
    ]


def test_responses_and_anthropic_tools():
    exa = Exa("test")
    setattr(exa, "search", lambda query, **kwargs: response(result(highlights=["ok"])))
    responses_tool = exa.openai.responses.web_search()
    assert responses_tool["type"] == "function"
    assert responses_tool.definition == dict(responses_tool)
    assert "$schema" not in responses_tool["parameters"]
    response_items = [
        {
            "type": "function_call",
            "name": "web_search",
            "call_id": "c",
            "arguments": '{"query":"q"}',
        }
    ]
    output = exa.openai.handle_tool_calls(response_items)
    assert output[0]["type"] == "function_call_output"
    assert exa.openai.responses.handle_tool_calls(response_items) == output

    anthropic_tool = exa.anthropic.web_search()
    assert anthropic_tool == {
        "name": "web_search",
        "description": anthropic_tool.description,
        "input_schema": anthropic_tool.json_schema,
    }
    assert "$schema" not in anthropic_tool["input_schema"]
    tool_results = exa.anthropic.handle_tool_use(
        {"content": [{"type": "tool_use", "id": "u", "name": "web_search", "input": {"query": "q"}}]}
    )
    assert tool_results[0]["type"] == "tool_result"


@pytest.mark.asyncio
async def test_async_tools_and_handlers():
    exa = AsyncExa("test")

    async def search(query, **kwargs):
        return response(result(highlights=[query]))

    setattr(exa, "search", search)
    tool = exa.openai.web_search()
    assert isinstance(tool, dict)
    assert await tool.run({"query": "q"})
    outputs = await exa.openai.handle_tool_calls(
        {
            "tool_calls": [
                {"id": "1", "function": {"name": "web_search", "arguments": '{"query":"q"}'}},
                {"id": "2", "function": {"name": "missing", "arguments": "{}"}},
            ]
        }
    )
    assert outputs[0]["tool_call_id"] == "1"
    assert outputs[1] == {
        "role": "tool",
        "tool_call_id": "2",
        "content": 'Error: unknown tool "missing"',
    }

    responses_outputs = await exa.openai.responses.handle_tool_calls(
        [{"type": "function_call", "name": "missing", "call_id": "c", "arguments": "{}"}]
    )
    assert responses_outputs == [
        {
            "type": "function_call_output",
            "call_id": "c",
            "output": 'Error: unknown tool "missing"',
        }
    ]

    anthropic_tool = exa.anthropic.web_search()
    assert anthropic_tool["name"] == "web_search"
    outputs = await exa.anthropic.handle_tool_use(
        {
            "content": [
                {"type": "tool_use", "id": "u", "name": "web_search", "input": {"query": "q"}},
                {"type": "tool_use", "id": "v", "name": "missing", "input": {}},
            ]
        }
    )
    assert outputs[0]["tool_use_id"] == "u"
    assert outputs[1] == {
        "type": "tool_result",
        "tool_use_id": "v",
        "content": 'Error: unknown tool "missing"',
    }


def test_contents_tool_is_wire_safe_and_takes_urls():
    exa = Exa("test")
    seen = {}

    def get_contents(urls, **kwargs):
        seen["kwargs"] = kwargs
        return response(result(text="Page text"))

    setattr(exa, "get_contents", get_contents)
    tool = exa.openai.get_contents()

    assert list(tool) == ["type", "function"]
    assert json.loads(json.dumps(tool)) == tool
    assert tool["function"]["name"] == "get_contents"
    assert tool["function"]["parameters"]["required"] == ["urls"]
    assert set(tool["function"]["parameters"]["properties"]) == {"urls"}
    assert tool["function"]["parameters"]["properties"]["urls"]["type"] == "array"
    assert "$schema" not in tool["function"]["parameters"]
    assert "run" not in json.dumps(tool)
    assert "Text: Page text" in tool.run({"urls": ["https://example.com"]})
    assert seen["kwargs"] == {}


def test_contents_passes_urls_and_options_through():
    exa = Exa("test")
    seen = {}

    def get_contents(urls, **kwargs):
        seen["urls"] = urls
        seen["kwargs"] = kwargs
        return response(result(summary="A summary"))

    setattr(exa, "get_contents", get_contents)
    tool = exa.tools.get_contents(
        name="read_pages",
        description="Read pages",
        summary=True,
        livecrawl="preferred",
    )
    output = tool.run({"urls": ["https://example.com", "https://exa.ai"]})

    assert seen["urls"] == ["https://example.com", "https://exa.ai"]
    assert seen["kwargs"] == {"summary": True, "livecrawl": "preferred"}
    assert "Summary: A summary" in output
    assert tool.name == "read_pages"
    assert tool.description == "Read pages"


def test_contents_reports_empty_and_failed_results():
    exa = Exa("test")
    setattr(exa, "get_contents", lambda urls, **kwargs: response())
    tool = exa.tools.get_contents()
    assert tool.run({"urls": ["https://example.com"]}) == "No contents found."
    assert "Error:" in tool.run({"urls": "not-a-list"})

    setattr(exa, "get_contents", lambda urls, **kwargs: (_ for _ in ()).throw(
        ValueError("upstream")
    ))
    assert tool.run({"urls": ["https://example.com"]}) == "Error: upstream"


def status(url, tag=None):
    if tag is None:
        return SimpleNamespace(id=url, status="success", source="cached", error=None)
    return SimpleNamespace(
        id=url,
        status="error",
        source=None,
        error=SimpleNamespace(tag=tag, http_status_code=None),
    )


def test_contents_tells_the_model_which_urls_failed_and_what_each_failure_means():
    exa = Exa("test")
    setattr(exa, "get_contents", lambda urls, **kwargs: SimpleNamespace(
        results=[result(url="https://ok.example", text="Page text")],
        statuses=[
            status("https://ok.example"),
            status("https://gone.example", "CRAWL_NOT_FOUND"),
            status("https://blocked.example", "SOURCE_NOT_AVAILABLE"),
            status("https://other.example", "CRAWL_UNKNOWN_ERROR"),
        ],
    ))
    output = exa.tools.get_contents().run({"urls": ["https://ok.example"]})

    assert "Text: Page text" in output
    assert output.split("\n")[-3:] == [
        "Error fetching https://gone.example: CRAWL_NOT_FOUND. "
        "Exa could not retrieve the page at this URL. Do not retry it; search for another URL or source.",
        "Error fetching https://blocked.example: SOURCE_NOT_AVAILABLE. "
        "Exa could not fetch this page: the site blocked or restricted access, "
        "or the fetch was stopped. Retrying will not help; use another source.",
        "Error fetching https://other.example: CRAWL_UNKNOWN_ERROR",
    ]


def test_contents_reports_only_the_failures_when_no_url_was_read():
    exa = Exa("test")
    setattr(exa, "get_contents", lambda urls, **kwargs: SimpleNamespace(
        results=[],
        statuses=[status("https://slow.example", "CRAWL_LIVECRAWL_TIMEOUT")],
    ))
    output = exa.tools.get_contents().run({"urls": ["https://slow.example"]})

    assert output == (
        "Error fetching https://slow.example: CRAWL_LIVECRAWL_TIMEOUT. "
        "Fetching the page timed out. One retry may work; otherwise use another source."
    )


def test_contents_names_the_http_status_of_a_failure_without_a_tag():
    exa = Exa("test")
    setattr(exa, "get_contents", lambda urls, **kwargs: SimpleNamespace(
        results=[],
        statuses=[
            SimpleNamespace(
                id="https://gone.example",
                status="error",
                source=None,
                error=SimpleNamespace(tag=None, http_status_code=404),
            ),
            SimpleNamespace(id="https://odd.example", status="error", source=None, error=None),
        ],
    ))
    output = exa.tools.get_contents().run({"urls": ["https://gone.example"]})

    assert output.split("\n") == [
        "Error fetching https://gone.example: HTTP 404. Exa could not retrieve the page "
        "at this URL. Do not retry it; search for another URL or source.",
        "Error fetching https://odd.example: UNKNOWN_ERROR",
    ]


@pytest.mark.parametrize(
    ("tag", "meaning"),
    [
        ("CRAWL_HTTP_410", "Exa could not retrieve the page at this URL."),
        ("CRAWL_HTTP_429", "The site is limiting requests. Retrying now will not help"),
        ("CRAWL_HTTP_401", "This page needs a login."),
        ("CRAWL_EMPTY_CONTENT", "Exa could not get readable text from this page"),
        ("CRAWL_REDIRECT_LOOP", "Retrying will not help; use another URL or source."),
        ("CRAWL_NETWORK_ERROR", "One retry may work"),
        ("CRAWL_HTTP_502", "One retry may work"),
    ],
)
def test_contents_tells_the_model_what_a_failure_means_for_its_next_step(tag, meaning):
    exa = Exa("test")
    setattr(exa, "get_contents", lambda urls, **kwargs: SimpleNamespace(
        results=[],
        statuses=[status("https://failed.example", tag)],
    ))
    output = exa.tools.get_contents().run({"urls": ["https://failed.example"]})

    assert output.startswith(f"Error fetching https://failed.example: {tag}. ")
    assert meaning in output


def test_contents_and_search_tools_coexist_across_providers():
    exa = Exa("test")
    setattr(exa, "search", lambda query, **kwargs: response(result(highlights=["a fact"])))
    setattr(exa, "get_contents", lambda urls, **kwargs: response(result(text="Page text")))
    exa.openai.web_search()
    exa.openai.get_contents()

    outputs = exa.openai.handle_tool_calls(
        {
            "tool_calls": [
                {"id": "1", "function": {"name": "web_search", "arguments": '{"query":"q"}'}},
                {
                    "id": "2",
                    "function": {
                        "name": "get_contents",
                        "arguments": '{"urls":["https://example.com"]}',
                    },
                },
            ]
        }
    )
    assert "a fact" in outputs[0]["content"]
    assert "Text: Page text" in outputs[1]["content"]

    responses_tool = exa.openai.responses.get_contents()
    assert responses_tool["type"] == "function"
    assert responses_tool["name"] == "get_contents"
    assert responses_tool.definition == dict(responses_tool)

    anthropic_tool = exa.anthropic.get_contents()
    assert anthropic_tool == {
        "name": "get_contents",
        "description": anthropic_tool.description,
        "input_schema": anthropic_tool.json_schema,
    }
    tool_results = exa.anthropic.handle_tool_use(
        {
            "content": [
                {
                    "type": "tool_use",
                    "id": "u",
                    "name": "get_contents",
                    "input": {"urls": ["https://example.com"]},
                }
            ]
        }
    )
    assert "Text: Page text" in tool_results[0]["content"]


@pytest.mark.asyncio
async def test_async_contents_tools_and_handlers():
    exa = AsyncExa("test")
    seen = {}

    async def get_contents(urls, **kwargs):
        seen["urls"] = urls
        return response(result(text="Page text"))

    setattr(exa, "get_contents", get_contents)
    tool = exa.openai.get_contents()
    assert "Text: Page text" in await tool.run({"urls": ["https://example.com"]})
    assert seen["urls"] == ["https://example.com"]

    outputs = await exa.openai.handle_tool_calls(
        {
            "tool_calls": [
                {
                    "id": "1",
                    "function": {
                        "name": "get_contents",
                        "arguments": '{"urls":["https://example.com"]}',
                    },
                }
            ]
        }
    )
    assert "Text: Page text" in outputs[0]["content"]

    responses_outputs = await exa.openai.responses.handle_tool_calls(
        [
            {
                "type": "function_call",
                "name": "get_contents",
                "call_id": "c",
                "arguments": '{"urls":["https://example.com"]}',
            }
        ]
    )
    assert "Text: Page text" in responses_outputs[0]["output"]

    anthropic_tool = exa.anthropic.get_contents()
    assert anthropic_tool["name"] == "get_contents"
    tool_results = await exa.anthropic.handle_tool_use(
        {
            "content": [
                {
                    "type": "tool_use",
                    "id": "u",
                    "name": "get_contents",
                    "input": {"urls": ["https://example.com"]},
                }
            ]
        }
    )
    assert "Text: Page text" in tool_results[0]["content"]


RELAXED_NOTICE = (
    "No results matched the site restriction site:example.com in the query; "
    "these results come from a search with that restriction removed."
)
RELAXED_DETAILS = {"relaxed": [{"kind": "site", "operator": "site:example.com"}]}
IGNORED_WARNING = {
    "code": "IGNORED_FIELD",
    "path": "/useAutoprompt",
    "message": "useAutoprompt is ignored. Remove it from the request.",
}


def search_payload(**extra):
    return {
        "requestId": "request-1",
        "results": [
            {
                "id": "result-1",
                "url": "https://example.com",
                "title": "Example",
                "highlights": ["A fact"],
            }
        ],
        **extra,
    }


def test_search_parses_notices():
    exa = Exa("test")
    exa.request = lambda *args, **kwargs: search_payload(
        notices=[
            {
                "code": "RESTRICTIONS_RELAXED",
                "path": "/query",
                "message": RELAXED_NOTICE,
                "details": RELAXED_DETAILS,
            },
            {"code": "A_FUTURE_CODE", "path": "/query", "message": "A second notice."},
            {"code": "MALFORMED"},
        ]
    )

    assert exa.search("site:example.com news").notices == [
        SearchNotice(
            code="RESTRICTIONS_RELAXED",
            path="/query",
            message=RELAXED_NOTICE,
            details=RELAXED_DETAILS,
        ),
        SearchNotice(code="A_FUTURE_CODE", path="/query", message="A second notice."),
    ]

    exa.request = lambda *args, **kwargs: search_payload()
    assert exa.search("news").notices is None


def test_web_search_leads_output_with_one_note_line_per_notice():
    exa = Exa("test")
    payloads = [
        search_payload(),
        search_payload(
            notices=[
                {
                    "code": "RESTRICTIONS_RELAXED",
                    "path": "/query",
                    "message": RELAXED_NOTICE,
                    "details": RELAXED_DETAILS,
                },
                {"code": "A_FUTURE_CODE", "path": "/query", "message": "A second notice."},
            ]
        ),
    ]
    exa.request = lambda *args, **kwargs: payloads.pop(0)
    tool = exa.openai.web_search()

    plain = tool.run({"query": "site:example.com news"})
    with_notices = tool.run({"query": "site:example.com news"})

    assert "Note:" not in plain
    assert with_notices == f"Note: {RELAXED_NOTICE}\nNote: A second notice.\n\n{plain}"


def test_web_search_shows_notices_when_there_are_no_results():
    exa = Exa("test")
    setattr(exa, "search", lambda query, **kwargs: SimpleNamespace(
        results=[],
        notices=[SearchNotice(code="RESTRICTIONS_RELAXED", path="/query", message=RELAXED_NOTICE)],
    ))

    assert exa.tools.web_search().run({"query": "news"}) == (
        f"Note: {RELAXED_NOTICE}\n\nNo search results found."
    )


def test_web_search_keeps_warnings_out_of_the_output():
    exa = Exa("test")
    exa.request = lambda *args, **kwargs: search_payload(warnings=[IGNORED_WARNING])

    output = exa.anthropic.web_search().run({"query": "news"})

    assert "useAutoprompt" not in output
    assert "Note:" not in output


@pytest.mark.asyncio
async def test_async_web_search_shows_notices_and_leaves_out_warnings():
    exa = AsyncExa("test")

    async def search(query, **kwargs):
        return SimpleNamespace(
            results=[result(highlights=["A fact"])],
            notices=[SearchNotice(code="RESTRICTIONS_RELAXED", path="/query", message=RELAXED_NOTICE)],
            warnings=[SimpleNamespace(**IGNORED_WARNING)],
        )

    setattr(exa, "search", search)
    output = await exa.openai.web_search().run({"query": "news"})

    assert output.startswith(f"Note: {RELAXED_NOTICE}\n\nTitle: Example")
    assert "useAutoprompt" not in output
