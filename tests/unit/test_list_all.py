"""Every list_all/get_all pages through its listing the same way, on Exa and AsyncExa.

Each listing is driven through two stubbed pages. The test pins the items
returned and the arguments each page fetch got: the caller's ``cursor`` on the
first page, the next cursor after it, an extra ``cursor`` query that is sent
with the first page only, and extra headers sent with every page.
"""

from types import SimpleNamespace

import pytest

from exa_py import AsyncExa, Exa

BETAS = {"betas": ["test-beta"]}

# (name, path to the client, list_all, get_all, path to the page fetch from the client,
#  leading arguments, extra keyword arguments)
LISTINGS = [
    ("agent.runs", "agent.runs", "list_all", "get_all", "list", (), {}),
    ("beta.agent.runs", "beta.agent.runs", "list_all", "get_all", "list", (), BETAS),
    ("beta.agent.monitors", "beta.agent.monitors", "list_all", "get_all", "list", (), BETAS),
    ("entities", "beta.agent.monitors.entities", "list_all", "get_all", "list", ("am_1",), BETAS),
    ("changes", "beta.agent.monitors.changes", "list_all", "get_all", "list", ("am_1",), BETAS),
    ("monitors", "monitors", "list_all", "get_all", "list", (), {}),
    ("monitors.runs", "monitors.runs", "list_all", "get_all", "list", ("sm_1",), {}),
    ("websets", "websets", "list_all", "get_all", "list", (), {}),
    ("websets.events", "websets.events", "list_all", "get_all", "list", (), {}),
    ("websets.imports", "websets.imports", "list_all", "get_all", "list", (), {}),
    ("websets.items", "websets.items", "list_all", "get_all", "list", ("ws_1",), {}),
    ("websets.monitors", "websets.monitors", "list_all", "get_all", "list", (), {}),
    ("websets.webhooks", "websets.webhooks", "list_all", "get_all", "list", (), {}),
    (
        "webhook attempts",
        "websets.webhooks",
        "list_all_attempts",
        "get_all_attempts",
        "attempts.list",
        ("wh_1",),
        {},
    ),
]

PAGES = [
    SimpleNamespace(data=["a", "b"], has_more=True, next_cursor="c1"),
    SimpleNamespace(data=["c"], has_more=False, next_cursor=None),
]


def _resolve(root, path):
    for part in path.split("."):
        root = getattr(root, part)
    return root


def _stub_pages(client, fetch_path, *, is_async):
    """Replace the page fetch with two pages; return the recorded calls."""
    owner_path, _, method = fetch_path.rpartition(".")
    owner = _resolve(client, owner_path) if owner_path else client
    calls = []

    def record(args, kwargs):
        calls.append((args, dict(kwargs)))
        return PAGES[len(calls) - 1]

    if is_async:

        async def fetch(*args, **kwargs):
            return record(args, kwargs)

    else:

        def fetch(*args, **kwargs):
            return record(args, kwargs)

    setattr(owner, method, fetch)
    return calls


def _assert_calls(calls, lead):
    assert [args for args, _ in calls] == [lead, lead]
    first, second = (kwargs for _, kwargs in calls)
    assert first["cursor"] == "c0"
    assert second["cursor"] == "c1"
    assert first["limit"] == second["limit"] == 2
    assert first["extra_query"] == {"cursor": "x0", "debug": "1"}
    assert second["extra_query"] == {"debug": "1"}
    assert first["extra_headers"] == second["extra_headers"] == {"X-Trace": "t1"}


def _list_all_kwargs(extra_kwargs):
    return {
        **extra_kwargs,
        "cursor": "c0",
        "limit": 2,
        "extra_query": {"cursor": "x0", "debug": "1"},
        "extra_headers": {"X-Trace": "t1"},
    }


IDS = [listing[0] for listing in LISTINGS]


@pytest.mark.parametrize(
    ("name", "path", "list_all", "get_all", "fetch", "lead", "extra"),
    LISTINGS,
    ids=IDS,
)
def test_sync_list_all_and_get_all(name, path, list_all, get_all, fetch, lead, extra):
    client = _resolve(Exa("test-key"), path)
    kwargs = _list_all_kwargs(extra)

    calls = _stub_pages(client, fetch, is_async=False)
    assert list(getattr(client, list_all)(*lead, **kwargs)) == ["a", "b", "c"]
    _assert_calls(calls, lead)

    calls = _stub_pages(client, fetch, is_async=False)
    assert getattr(client, get_all)(*lead, **kwargs) == ["a", "b", "c"]
    _assert_calls(calls, lead)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "path", "list_all", "get_all", "fetch", "lead", "extra"),
    LISTINGS,
    ids=IDS,
)
async def test_async_list_all_and_get_all(
    name, path, list_all, get_all, fetch, lead, extra
):
    client = _resolve(AsyncExa("test-key"), path)
    kwargs = _list_all_kwargs(extra)

    calls = _stub_pages(client, fetch, is_async=True)
    assert [item async for item in getattr(client, list_all)(*lead, **kwargs)] == ["a", "b", "c"]
    _assert_calls(calls, lead)

    calls = _stub_pages(client, fetch, is_async=True)
    assert await getattr(client, get_all)(*lead, **kwargs) == ["a", "b", "c"]
    _assert_calls(calls, lead)


@pytest.mark.parametrize(
    ("page", "expected_calls"),
    [
        (SimpleNamespace(data=["a"], has_more=True, next_cursor=None), 1),
        (SimpleNamespace(data=[], has_more=False, next_cursor=None), 1),
    ],
    ids=["more without a cursor", "empty first page"],
)
def test_list_all_stops_after_the_last_page(page, expected_calls):
    client = Exa("test-key").websets
    calls = []

    def fetch(**kwargs):
        calls.append(kwargs)
        return page

    client.list = fetch
    assert client.get_all() == page.data
    assert len(calls) == expected_calls


@pytest.mark.parametrize(
    ("cursor", "query", "tokens", "expected"),
    [
        ("start", {}, ["start"], ["start"]),
        ("start", {"cursor": None}, ["start"], ["start"]),
        ("ignored", {"cursor": "start"}, ["ignored", "start"], ["start", "ignored"]),
        (None, {}, ["a", "b", "a"], [None, "a", "b"]),
        (None, {}, ["a", "b", None], [None, "a", "b"]),
    ],
    ids=["self", "none-override", "query-override", "cycle", "terminal"],
)
@pytest.mark.parametrize("asynchronous", [False, True], ids=["sync", "async"])
async def test_cursor_progress(cursor, query, tokens, expected, asynchronous):
    from exa_py.request_options import apaginate, merge_query, paginate

    calls = []
    seen = []

    def fetch(current, options):
        params = merge_query({"cursor": current}, options.get("extra_query"))
        calls.append(params["cursor"])
        # A repeated request fails immediately even without the cycle guard.
        token = tokens[len(calls) - 1]
        return SimpleNamespace(
            data=[] if len(calls) == 2 else [len(calls)],
            has_more=token is not None,
            next_cursor=token or "a",
        )

    async def afetch(current, options):
        return fetch(current, options)

    async def consume():
        extra = {"extra_query": query}
        if asynchronous:
            async for item in apaginate(afetch, extra, cursor):
                seen.append(item)
        else:
            seen.extend(paginate(fetch, extra, cursor))

    if tokens[-1] is not None:
        with pytest.raises(RuntimeError, match="repeated cursor"):
            await consume()
    else:
        await consume()
    assert calls == expected
    assert seen == ([1, 3] if len(tokens) == 3 else [1])
