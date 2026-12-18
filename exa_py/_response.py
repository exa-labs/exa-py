"""Lenient deserialization for API responses.

SDK client methods parse server JSON with ``parse_response`` (or
``parse_union_response`` for top-level unions like ``Event``). Payloads that
match the declared Pydantic model take the normal ``model_validate`` fast path.
When the server returns an undocumented shape—such as a missing required field
on a new variant, an unexpected ``None``, a drifted field type, or an unknown
``Literal``/``Enum``—parsing falls back to recursive ``model_construct`` so the
call still succeeds instead of raising ``ValidationError``.

Valid sibling fields and list elements continue to be validated normally (so
``datetime``, ``AnyUrl``, aliases, defaults, and custom validators still run on
them). Discriminated unions are routed via their ``Discriminator`` before
constructing the selected variant (or ``UNKNOWN_TAG`` fallback). Omitted
required fields are left unset rather than fabricated as ``None``, matching
``BaseModel.model_construct``.

Direct calls to ``Model.model_validate`` and request-body validation remain
strict.
"""

from __future__ import annotations

import collections.abc
import inspect
import logging
import types
import typing
from collections.abc import Hashable, Mapping
from typing import Any, Dict, List, Optional, Tuple, Type, TypeVar

from pydantic import (
    BaseModel,
    Discriminator,
    PydanticUserError,
    Tag,
    TypeAdapter,
    ValidationError,
)
from pydantic.fields import FieldInfo

from ._open_union import UNKNOWN_TAG

logger = logging.getLogger("exa_py")

ModelT = TypeVar("ModelT", bound=BaseModel)
T = TypeVar("T")

_NO_MATCH = object()
_UNSUPPORTED = object()

_UNION_ORIGINS: Tuple[Any, ...] = tuple(
    origin
    for origin in (typing.Union, getattr(types, "UnionType", None))
    if origin is not None
)
_LIST_ORIGINS: Tuple[Any, ...] = (
    list,
    collections.abc.Sequence,
    collections.abc.MutableSequence,
)
_MAPPING_ORIGINS: Tuple[Any, ...] = (
    dict,
    Mapping,
    collections.abc.MutableMapping,
)

_FIELD_CONFIG_KEYS: Tuple[str, ...] = (
    "str_strip_whitespace",
    "str_to_lower",
    "str_to_upper",
    "use_enum_values",
    "coerce_numbers_to_str",
    "strict",
    "allow_inf_nan",
    "ser_json_timedelta",
    "ser_json_bytes",
    "ser_json_inf_nan",
)

_HINTS_CACHE: Dict[Type[BaseModel], Dict[str, Any]] = {}
_ADAPTER_CACHE: Dict[Tuple[Any, Tuple[Any, ...], Tuple[Tuple[str, Any], ...]], Any] = {}


def _safe_error_summary(exc: ValidationError) -> List[Tuple[Tuple[Any, ...], str]]:
    """Return only error locations and types—never raw input values or secrets."""
    return [(err["loc"], err["type"]) for err in exc.errors(include_input=False)]


def _field_config_items(model: Type[BaseModel]) -> Tuple[Tuple[str, Any], ...]:
    cfg = model.model_config
    return tuple((key, cfg[key]) for key in _FIELD_CONFIG_KEYS if key in cfg)


def parse_response(model: Type[ModelT], data: Any) -> ModelT:
    """Parse an API response into ``model``, falling back to ``model_construct`` on drift.

    Raises ``ValidationError`` if ``data`` is not a mapping.
    """
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        if not isinstance(data, Mapping):
            raise
        logger.debug(
            "Falling back to model_construct for %s: %s",
            model.__name__,
            _safe_error_summary(exc),
        )
        return _construct_model(model, data)


def parse_union_response(adapter: TypeAdapter[T], tp: Any, data: Any) -> T:
    """Parse a top-level union API response, falling back to ``construct_type`` on drift.

    Raises ``ValidationError`` if ``data`` is not a mapping.
    """
    try:
        return adapter.validate_python(data)
    except ValidationError as exc:
        if not isinstance(data, Mapping):
            raise
        logger.debug(
            "Falling back to construct_type for %r: %s",
            tp,
            _safe_error_summary(exc),
        )
        return construct_type(tp, data, _skip_fast=True)


def construct_type(tp: Any, value: Any, *, _skip_fast: bool = False) -> Any:
    """Best-effort construct ``value`` against type annotation ``tp`` without raising ``ValidationError``."""
    return _construct_type(tp, (), value, skip_fast=_skip_fast)


def _get_hints(model: Type[BaseModel]) -> Dict[str, Any]:
    cached = _HINTS_CACHE.get(model)
    if cached is not None:
        return cached
    try:
        hints = typing.get_type_hints(model, include_extras=True)
    except Exception:
        hints = {}
    _HINTS_CACHE[model] = hints
    return hints


def _unwrap_annotated(tp: Any, metadata: Tuple[Any, ...]) -> Tuple[Any, Tuple[Any, ...]]:
    while typing.get_origin(tp) is typing.Annotated:
        inner = typing.get_args(tp)[0]
        metadata = tuple(getattr(tp, "__metadata__", ())) + metadata
        tp = inner
    return tp, metadata


def _validate_fast(
    tp: Any,
    metadata: Tuple[Any, ...],
    value: Any,
    config_items: Tuple[Tuple[str, Any], ...] = (),
) -> Any:
    if tp in (Any, object, None, type(None)):
        return value
    if not metadata and inspect.isclass(tp) and issubclass(tp, BaseModel):
        try:
            return tp.model_validate(value)
        except ValidationError:
            return _NO_MATCH

    key = (tp, metadata, config_items)
    cacheable = True
    try:
        adapter = _ADAPTER_CACHE.get(key)
    except TypeError:
        cacheable = False
        adapter = None

    if adapter is _UNSUPPORTED:
        return _NO_MATCH
    if adapter is None:
        try:
            annotated = typing.Annotated[(tp, *metadata)] if metadata else tp
            if config_items:
                cfg: Any = dict(config_items)
                try:
                    adapter = TypeAdapter(annotated, config=cfg)
                except PydanticUserError:
                    adapter = TypeAdapter(annotated)
            else:
                adapter = TypeAdapter(annotated)
        except Exception:
            if cacheable:
                _ADAPTER_CACHE[key] = _UNSUPPORTED
            return _NO_MATCH
        if cacheable:
            _ADAPTER_CACHE[key] = adapter

    try:
        return adapter.validate_python(value)
    except ValidationError:
        return _NO_MATCH


def _discriminator_spec(metadata: Tuple[Any, ...]) -> Any:
    for item in metadata:
        if isinstance(item, Discriminator):
            return item.discriminator
        if isinstance(item, FieldInfo) and item.discriminator is not None:
            return item.discriminator
    return None


def _single_literal_tags(model: Type[BaseModel]) -> Dict[str, Tuple[str, Optional[str]]]:
    """Map single-value string ``Literal`` tag values to ``(field_name, alias)``."""
    tags: Dict[str, Tuple[str, Optional[str]]] = {}
    for field_name, field_info in model.model_fields.items():
        ann, _ = _unwrap_annotated(field_info.annotation, ())
        if typing.get_origin(ann) is typing.Literal:
            vals = typing.get_args(ann)
            if len(vals) == 1 and isinstance(vals[0], str):
                tags[vals[0]] = (field_name, field_info.alias)
    return tags


def _matches_literal_field(
    model: Type[BaseModel], value: Mapping[Any, Any], field_key: Optional[str] = None
) -> bool:
    for lit_val, (field_name, alias) in _single_literal_tags(model).items():
        if field_key is not None and field_key not in (field_name, alias):
            continue
        if alias is not None and alias in value:
            if value[alias] == lit_val:
                return True
        elif field_name in value and value[field_name] == lit_val:
            return True
    return False


def _construct_union(
    args: Tuple[Any, ...],
    metadata: Tuple[Any, ...],
    value: Any,
    config_items: Tuple[Tuple[str, Any], ...] = (),
) -> Any:
    non_none = [arg for arg in args if arg is not type(None)]
    if not non_none:
        return value

    disc_spec = _discriminator_spec(metadata)
    if disc_spec is not None:
        if callable(disc_spec):
            try:
                tag = disc_spec(value)
            except Exception:
                tag = UNKNOWN_TAG
        elif isinstance(disc_spec, str):
            tag = (
                value.get(disc_spec)
                if isinstance(value, Mapping)
                else getattr(value, disc_spec, None)
            )
        else:
            tag = None

        by_tag: Dict[Any, Tuple[Any, Tuple[Any, ...]]] = {}
        fallback: Optional[Tuple[Any, Tuple[Any, ...]]] = None
        for member in non_none:
            inner, m_meta = _unwrap_annotated(member, ())
            member_tags = [m.tag for m in m_meta if isinstance(m, Tag)]
            non_tag_meta = tuple(m for m in m_meta if not isinstance(m, Tag))
            for m_tag in member_tags:
                if m_tag == UNKNOWN_TAG:
                    fallback = (inner, non_tag_meta)
                else:
                    by_tag[m_tag] = (inner, non_tag_meta)
            if (
                not member_tags
                and isinstance(disc_spec, str)
                and inspect.isclass(inner)
                and issubclass(inner, BaseModel)
            ):
                for lit_val, (fname, alias) in _single_literal_tags(inner).items():
                    if disc_spec in (fname, alias):
                        by_tag[lit_val] = (inner, non_tag_meta)

        chosen = by_tag.get(tag) if isinstance(tag, Hashable) else None
        if chosen is None:
            chosen = fallback
        if chosen is not None:
            return _construct_type(
                chosen[0], chosen[1], value, skip_fast=True, config_items=config_items
            )
        return value

    if len(non_none) == 1:
        return _construct_type(
            non_none[0], (), value, skip_fast=True, config_items=config_items
        )

    if isinstance(value, Mapping):
        models = [
            (inner, m_meta)
            for member in non_none
            for inner, m_meta in (_unwrap_annotated(member, ()),)
            if inspect.isclass(inner) and issubclass(inner, BaseModel)
        ]
        for model_cls, _ in models:
            if _matches_literal_field(model_cls, value):
                return _construct_model(model_cls, value)
        if len(models) == 1:
            return _construct_model(models[0][0], value)

    return value


def _construct_type(
    tp: Any,
    metadata: Tuple[Any, ...],
    value: Any,
    *,
    skip_fast: bool = False,
    config_items: Tuple[Tuple[str, Any], ...] = (),
) -> Any:
    if value is None:
        return None
    tp, metadata = _unwrap_annotated(tp, metadata)
    if tp in (Any, object):
        return value

    if not skip_fast:
        validated = _validate_fast(tp, metadata, value, config_items)
        if validated is not _NO_MATCH:
            return validated

    origin = typing.get_origin(tp)
    if origin in _UNION_ORIGINS:
        return _construct_union(typing.get_args(tp), metadata, value, config_items)

    if inspect.isclass(tp) and issubclass(tp, BaseModel):
        if isinstance(value, Mapping):
            return _construct_model(tp, value)
        return value

    if origin in _LIST_ORIGINS and isinstance(value, list):
        args = typing.get_args(tp)
        elem_tp = args[0] if args else Any
        return [
            _construct_type(elem_tp, (), item, config_items=config_items)
            for item in value
        ]

    if origin in _MAPPING_ORIGINS and isinstance(value, Mapping):
        args = typing.get_args(tp)
        val_tp = args[1] if len(args) == 2 else Any
        return {
            k: _construct_type(val_tp, (), v, config_items=config_items)
            for k, v in value.items()
        }

    if origin is tuple and isinstance(value, (list, tuple)):
        args = typing.get_args(tp)
        if len(args) == 2 and args[1] is Ellipsis:
            return tuple(
                _construct_type(args[0], (), item, config_items=config_items)
                for item in value
            )
        if args and len(args) == len(value):
            return tuple(
                _construct_type(a, (), item, config_items=config_items)
                for a, item in zip(args, value)
            )

    return value


def _construct_model(model: Type[ModelT], data: Mapping[Any, Any]) -> ModelT:
    working: Mapping[Any, Any] = data
    decorators = getattr(model, "__pydantic_decorators__", None)
    if decorators is not None:
        for dec in decorators.model_validators.values():
            if dec.info.mode == "before":
                try:
                    transformed = dec.func(dict(working))
                except Exception:
                    continue
                if isinstance(transformed, Mapping):
                    working = transformed

    hints = _get_hints(model)
    config_items = _field_config_items(model)
    values: Dict[str, Any] = {}
    fields_set = set()
    consumed = set()

    for field_name, field_info in model.model_fields.items():
        alias = field_info.alias
        if alias is not None and alias in working:
            raw = working[alias]
            consumed.add(alias)
            consumed.add(field_name)
        elif field_name in working:
            raw = working[field_name]
            consumed.add(field_name)
            if alias is not None:
                consumed.add(alias)
        else:
            continue

        if field_name in hints:
            field_tp: Any = hints[field_name]
            disc = field_info.discriminator
            if isinstance(disc, Discriminator):
                field_meta: Tuple[Any, ...] = (disc,)
            elif disc is not None:
                field_meta = (Discriminator(disc),)
            else:
                field_meta = ()
        else:
            field_tp = field_info.annotation
            field_meta = tuple(field_info.metadata)

        values[field_name] = _construct_type(
            field_tp, field_meta, raw, config_items=config_items
        )
        fields_set.add(field_name)

    instance = model.model_construct(fields_set, **values)
    if model.model_config.get("extra") == "allow":
        extras = {
            k: v for k, v in working.items() if k not in consumed and isinstance(k, str)
        }
        if extras:
            existing = instance.__pydantic_extra__
            if existing is None:
                object.__setattr__(instance, "__pydantic_extra__", extras)
            else:
                existing.update(extras)
            instance.__pydantic_fields_set__.update(extras)
    return instance
