from collections.abc import Callable
from typing import Any, TypeVar

from pydantic import BaseModel, ConfigDict, Field


class Schema(BaseModel):
    """Base class for schemas loaded by site-generator."""

    model_config = ConfigDict(extra="forbid")
    schema_reference: str | None = Field(default=None, alias="$schema", exclude=True)
    template_override: str | None = Field(default=None, alias="$template", exclude=True)
    output_override: str | None = Field(default=None, alias="$output", exclude=True)


SchemaType = TypeVar("SchemaType", bound=type[Schema])


def schema(
    identifier: str, *, template: str | None = None
) -> Callable[[SchemaType], SchemaType]:
    """Give a schema its stable generated path and optional default template."""
    normalized = identifier.strip("/")
    invalid_part = any(part in {"", ".", ".."} for part in normalized.split("/"))
    if not normalized or normalized.endswith(".json") or invalid_part:
        raise ValueError(f"invalid schema identifier: {identifier!r}")

    def decorate(model: SchemaType) -> SchemaType:
        model.__site_schema_id__ = normalized
        model.__site_template__ = template
        return model

    return decorate


def field(
    *,
    default_factory: Callable[[], Any] | None = None,
    discriminator: str | None = None,
) -> Any:
    """Declare generated defaults or a discriminated union."""
    options: dict[str, Any] = {}
    if default_factory is not None:
        options["default_factory"] = default_factory
    if discriminator is not None:
        options["discriminator"] = discriminator
    return Field(**options)
