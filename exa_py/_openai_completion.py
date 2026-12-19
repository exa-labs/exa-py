"""OpenAI completion returned by the legacy wrap API."""

from typing import TYPE_CHECKING, Any, Optional

from openai.types.chat import ChatCompletion

if TYPE_CHECKING:
    from .api import SearchResponse


class ExaOpenAICompletion(ChatCompletion):
    """Exa wrapper for OpenAI completion."""

    def __init__(
        self,
        exa_result: Optional["SearchResponse[Any]"],
        id,
        choices,
        created,
        model,
        object,
        system_fingerprint=None,
        usage=None,
    ):
        super().__init__(
            id=id,
            choices=choices,
            created=created,
            model=model,
            object=object,
            system_fingerprint=system_fingerprint,
            usage=usage,
        )
        self.exa_result = exa_result

    @classmethod
    def from_completion(
        cls,
        exa_result: Optional["SearchResponse[Any]"],
        completion: ChatCompletion,
    ):
        return cls(
            exa_result=exa_result,
            id=completion.id,
            choices=completion.choices,
            created=completion.created,
            model=completion.model,
            object=completion.object,
            system_fingerprint=completion.system_fingerprint,
            usage=completion.usage,
        )
