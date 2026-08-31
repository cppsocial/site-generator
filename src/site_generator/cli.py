import argparse
from pathlib import Path

from .config import load_config
from .develop import develop
from .site import build_site, emit_schemas, report_build


def main() -> None:
    parser = argparse.ArgumentParser(prog="site-generator")
    parser.add_argument("--config", type=Path, default=Path("site.toml"))
    parser.add_argument("--content", type=Path)
    parser.add_argument("--schemas", type=Path)
    parser.add_argument("--templates", type=Path)
    parser.add_argument("--assets", type=Path)
    parser.add_argument("--data", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--schema-output", type=Path)
    parser.add_argument("--minify", action=argparse.BooleanOptionalAction)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build")
    develop_parser = commands.add_parser("develop")
    develop_parser.add_argument("--host", default="localhost")
    develop_parser.add_argument("--port", type=int, default=1313)
    develop_parser.add_argument("--interval", type=float, default=0.25)
    schema_parser = commands.add_parser("schemas")
    schema_parser.add_argument("--output", type=Path, dest="schemas_output")

    args = parser.parse_args()
    config = load_config(
        args.config,
        {
            "content": args.content,
            "schemas": args.schemas,
            "templates": args.templates,
            "assets": args.assets,
            "data": args.data,
            "output": args.output,
            "schema_output": args.schema_output,
            "minify": args.minify,
        },
    )
    if args.command == "build":
        report_build(
            build_site(
                config, progress=lambda message: print(message, flush=True)
            )
        )
    elif args.command == "develop":
        develop(
            config,
            config_path=args.config.resolve(),
            host=args.host,
            port=args.port,
            interval=args.interval,
        )
    else:
        generated = emit_schemas(config, args.schemas_output)
        for path in generated:
            try:
                display = path.resolve().relative_to(Path.cwd().resolve())
            except ValueError:
                display = path
            print(f"Generated {display}")
        print(f"Schema generation complete: {len(generated)} files.")
