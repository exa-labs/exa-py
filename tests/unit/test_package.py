"""The installed package: what it exports, what it reports, and that it imports."""

import importlib
import importlib.metadata
import pkgutil
import subprocess
import sys
from textwrap import dedent
from pathlib import Path
from unittest.mock import patch

import pytest

import exa_py
from exa_py import AsyncExa, Exa


def test_search_does_not_load_openai():
    script = """
        import asyncio
        import sys
        from unittest.mock import AsyncMock, Mock
        from typing import get_type_hints

        from exa_py import AsyncExa, Exa
        from exa_py import api, utils

        response = {"results": [], "requestId": "test-request"}
        exa = Exa("test-key")
        exa.request = Mock(return_value=response)
        assert exa.search("test").results == []

        async def search():
            async with AsyncExa("test-key") as exa:
                exa.async_request = AsyncMock(return_value=response)
                assert (await exa.search("test")).results == []

        asyncio.run(search())
        assert "openai" not in sys.modules

        from openai import OpenAI
        from openai.types.chat import ChatCompletion
        assert get_type_hints(Exa.wrap)["client"] is OpenAI
        assert api.OpenAI is OpenAI
        assert api.ExaOpenAICompletion is utils.ExaOpenAICompletion
        assert issubclass(utils.ExaOpenAICompletion, ChatCompletion)
    """
    subprocess.run([sys.executable, "-c", dedent(script)], check=True)


def test_user_agent_reports_the_installed_version():
    with patch("exa_py.utils.importlib.metadata.version", return_value="9.8.7") as version:
        assert Exa("test-key").headers["User-Agent"] == "exa-py/9.8.7"
        assert AsyncExa("test-key").headers["User-Agent"] == "exa-py/9.8.7"
    version.assert_called_with("exa-py")


def test_a_source_checkout_that_is_not_installed_reads_its_pyproject():
    tomllib = pytest.importorskip("tomllib")
    pyproject = Path(exa_py.__file__).resolve().parent.parent / "pyproject.toml"
    if not pyproject.exists():
        pytest.skip("not a source checkout")
    expected = tomllib.loads(pyproject.read_text())["project"]["version"]
    with patch(
        "exa_py.utils.importlib.metadata.version",
        side_effect=importlib.metadata.PackageNotFoundError("exa-py"),
    ):
        assert Exa("test-key").headers["User-Agent"] == f"exa-py/{expected}"


def test_a_custom_user_agent_is_kept():
    assert Exa("test-key", user_agent="my-app/1.0").headers["User-Agent"] == "my-app/1.0"


def test_every_module_of_the_package_imports():
    names = [module.name for module in pkgutil.walk_packages(exa_py.__path__, "exa_py.")]
    assert names
    for name in names:
        importlib.import_module(name)
