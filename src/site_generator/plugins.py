import importlib
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from .config import SiteConfig


@dataclass(frozen=True)
class PluginFile:
    source: Path
    destination: Path


@dataclass
class PluginResult:
    generated: list[PluginFile] = field(default_factory=list)
    removed: list[Path] = field(default_factory=list)

    def extend(self, other: "PluginResult") -> None:
        self.generated.extend(other.generated)
        self.removed.extend(other.removed)


class BuildPlugin(Protocol):
    def build(self, config: SiteConfig) -> PluginResult: ...


def run_build_plugins(
    config: SiteConfig, *, on_plugin: Callable[[str], None] | None = None
) -> PluginResult:
    result = PluginResult()
    root = str(config.root)
    if root not in sys.path:
        sys.path.insert(0, root)
    for module_name in config.plugins:
        if on_plugin is not None:
            on_plugin(module_name)
        module = importlib.import_module(module_name)
        build = getattr(module, "build", None)
        if not callable(build):
            raise TypeError(
                f"site generator plugin {module_name!r} has no build(config) hook"
            )
        plugin_result = build(config)
        if not isinstance(plugin_result, PluginResult):
            raise TypeError(
                f"site generator plugin {module_name!r} returned "
                f"{type(plugin_result).__name__}, expected PluginResult"
            )
        result.extend(plugin_result)
    return result
