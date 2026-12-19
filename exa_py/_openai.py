"""Load OpenAI's SDK types only when an OpenAI integration needs them."""

from importlib import import_module
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from openai import AsyncOpenAI as AsyncOpenAI, OpenAI as OpenAI
    from openai.types.chat import ChatCompletion as ChatCompletion
    from openai.types.chat.chat_completion_message_param import (
        ChatCompletionMessageParam as ChatCompletionMessageParam,
    )
    from openai.types.chat_model import ChatModel as ChatModel
    from ._openai_completion import ExaOpenAICompletion as ExaOpenAICompletion


_MODULES = {
    "AsyncOpenAI": "openai",
    "OpenAI": "openai",
    "ChatCompletion": "openai.types.chat",
    "ChatCompletionMessageParam": "openai.types.chat.chat_completion_message_param",
    "ChatModel": "openai.types.chat_model",
    "ExaOpenAICompletion": "exa_py._openai_completion",
}
__all__ = list(_MODULES)


def __getattr__(name: str) -> Any:
    if name in _MODULES:
        return getattr(import_module(_MODULES[name]), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
