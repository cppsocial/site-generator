import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field


class SiteConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    root: Path = Path(".")
    content: Path = Path("content")
    schemas: Path = Path("schemas")
    templates: Path = Path("templates")
    assets: Path = Path("assets")
    data: Path = Path("data")
    output: Path = Path("build")
    schema_output: Path = Path("schemas")
    minify: bool = False
    plugins: list[str] = Field(default_factory=list)


def load_config(path: Path, overrides: dict[str, Path | bool | None]) -> SiteConfig:
    with path.open("rb") as file:
        values = tomllib.load(file)

    config = SiteConfig.model_validate(values.get("site", values))
    base = path.parent.resolve()
    resolved = config.model_dump()
    resolved["root"] = base
    for name in (
        "content",
        "schemas",
        "templates",
        "assets",
        "data",
        "output",
        "schema_output",
    ):
        value = resolved[name]
        resolved[name] = (
            value.resolve() if value.is_absolute() else (base / value).resolve()
        )
    for name, value in overrides.items():
        if value is not None:
            resolved[name] = value.resolve() if isinstance(value, Path) else value
    return SiteConfig.model_validate(resolved)
