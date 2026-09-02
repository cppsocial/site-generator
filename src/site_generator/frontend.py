import hashlib
import subprocess
from pathlib import Path

from .config import SiteConfig
from .plugins import PluginFile


def _files(root: Path, artifacts: list[Path]) -> dict[Path, str]:
    targets = [root / path for path in artifacts] if artifacts else [root]
    files = []
    for target in targets:
        if target.is_file():
            files.append(target)
        elif target.is_dir():
            files.extend(path for path in target.rglob("*") if path.is_file())
    return {
        path: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in files
    }


def build_frontend(
    config: SiteConfig, *, development: bool = False
) -> tuple[list[PluginFile], list[Path]]:
    frontend = config.frontend
    if frontend is None:
        return [], []
    if not frontend.source.is_dir():
        raise FileNotFoundError(frontend.source)
    output = (config.output / frontend.output).resolve()
    if not output.is_relative_to(config.output.resolve()):
        raise ValueError("frontend output must remain within the site output")
    if any(path.is_absolute() or ".." in path.parts
           for path in frontend.artifacts):
        raise ValueError("frontend artifacts must remain within frontend output")
    output.mkdir(parents=True, exist_ok=True)
    replacements = {
        "{root}": str(config.root),
        "{source}": str(frontend.source),
        "{output}": str(output),
        "{mode}": "development" if development else "production",
    }
    command = []
    configured_command = (
        frontend.development_command
        if development and frontend.development_command
        else frontend.command
    )
    for argument in configured_command:
        for placeholder, value in replacements.items():
            argument = argument.replace(placeholder, value)
        command.append(argument)
    if not command:
        raise ValueError("frontend.command must not be empty")
    before = _files(output, frontend.artifacts)
    subprocess.run(command, cwd=config.root, check=True)
    after = _files(output, frontend.artifacts)
    generated = [
        PluginFile(frontend.source, path)
        for path, digest in sorted(after.items())
        if before.get(path) != digest
    ]
    return generated, sorted(set(before) - set(after))
