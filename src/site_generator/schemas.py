import importlib.util
import json
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from types import ModuleType
from urllib.parse import unquote, urlparse

from .schema import Schema


class SchemaError(ValueError):
    pass


@dataclass(frozen=True)
class SchemaDefinition:
    model: type[Schema]
    template: str | None


@dataclass(frozen=True)
class SchemaRegistry:
    definitions: dict[str, SchemaDefinition]

    def resolve(self, reference: str) -> SchemaDefinition:
        path = PurePosixPath(unquote(urlparse(reference).path)).with_suffix("")
        matches = [
            definition
            for identifier, definition in self.definitions.items()
            if path.parts[-len(PurePosixPath(identifier).parts) :]
            == PurePosixPath(identifier).parts
        ]
        if len(matches) == 1:
            return matches[0]
        available = ", ".join(sorted(self.definitions))
        if matches:
            raise SchemaError(f"ambiguous schema reference {reference!r}")
        raise SchemaError(
            f"unknown schema {reference!r}; available schemas: {available}"
        )

    def write_json_schemas(self, output: Path) -> list[Path]:
        output.mkdir(parents=True, exist_ok=True)
        generated: list[Path] = []
        for identifier, definition in self.definitions.items():
            path = output / f"{identifier}.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                json.dumps(definition.model.model_json_schema(), indent=2) + "\n"
            )
            generated.append(path)
        return generated


def load_schemas(directory: Path) -> SchemaRegistry:
    if not directory.is_dir():
        raise SchemaError(f"schema directory does not exist: {directory}")
    parent = str(directory.resolve().parent)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    definitions: dict[str, SchemaDefinition] = {}
    for path in sorted(directory.rglob("*.py")):
        if path.name.startswith("_"):
            continue
        module = _load_module(path, directory)
        for model in _models_in(module):
            identifier = getattr(model, "__site_schema_id__", None)
            if identifier is None:
                continue
            if identifier in definitions:
                raise SchemaError(f"duplicate schema identifier: {identifier}")
            definitions[identifier] = SchemaDefinition(
                model, getattr(model, "__site_template__", None)
            )
    return SchemaRegistry(definitions)


def _load_module(path: Path, directory: Path) -> ModuleType:
    relative = path.relative_to(directory).with_suffix("")
    name = "_site_generator_schemas_" + "_".join(relative.parts)
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SchemaError(f"could not load schema module: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _models_in(module: ModuleType) -> list[type[Schema]]:
    return [
        value
        for value in vars(module).values()
        if isinstance(value, type)
        and issubclass(value, Schema)
        and value is not Schema
        and value.__module__ == module.__name__
    ]
