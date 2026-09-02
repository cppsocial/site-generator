import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field


class FrontendConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: Path = Path("frontend")
    output: Path = Path(".")
    command: list[str]
    development_command: list[str] | None = None
    artifacts: list[Path] = Field(default_factory=list)
    watch: list[Path] = Field(default_factory=list)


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
    frontend: FrontendConfig | None = None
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
    if frontend := resolved.get("frontend"):
        frontend["source"] = (base / frontend["source"]).resolve()
        frontend["watch"] = [
            (path if path.is_absolute() else base / path).resolve()
            for path in frontend["watch"]
        ]
        output = frontend["output"]
        if output.is_absolute() or ".." in output.parts:
            raise ValueError("frontend.output must remain within the site output")
        if any(path.is_absolute() or ".." in path.parts
               for path in frontend["artifacts"]):
            raise ValueError("frontend.artifacts must remain within frontend.output")
    return SiteConfig.model_validate(resolved)
