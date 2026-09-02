import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from jinja2 import DictLoader, Environment

from site_generator.config import FrontendConfig, SiteConfig
from site_generator.frontend import build_frontend
from site_generator.site import (
    GeneratedFile,
    RenderManifest,
    _copy_assets,
    _load_yaml,
    _render_manifest,
    _write_text_if_changed,
)


class BuildChangeTests(unittest.TestCase):
    def test_frontend_artifacts_cannot_escape_the_output(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "frontend"
            source.mkdir()
            config = SiteConfig(
                root=root,
                output=root / "build",
                frontend=FrontendConfig(
                    source=source,
                    command=[sys.executable, "-c", "pass"],
                    artifacts=[Path("../outside")],
                ),
            )
            with self.assertRaisesRegex(ValueError, "remain within"):
                build_frontend(config)

    def test_frontend_build_expands_paths_and_reports_changes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "frontend"
            source.mkdir()
            script = source / "build.py"
            script.write_text(
                "import pathlib, sys\n"
                "path = pathlib.Path(sys.argv[1]) / 'static' / 'app.js'\n"
                "path.parent.mkdir(parents=True, exist_ok=True)\n"
                "path.write_text(sys.argv[2] + '\\n')\n",
                encoding="utf-8",
            )
            config = SiteConfig(
                root=root,
                output=root / "build",
                frontend=FrontendConfig(
                    source=source,
                    command=[
                        sys.executable,
                        str(script),
                        "{output}",
                        "{mode}",
                    ],
                    artifacts=[Path("static")],
                ),
            )

            generated, removed = build_frontend(config)
            self.assertEqual(
                [item.destination.relative_to(config.output) for item in generated],
                [Path("static/app.js")],
            )
            self.assertEqual(removed, [])
            generated, removed = build_frontend(config)
            self.assertEqual(generated, [])
            self.assertEqual(removed, [])
            generated, removed = build_frontend(config, development=True)
            self.assertEqual(len(generated), 1)
            self.assertEqual(
                generated[0].destination.read_text(encoding="utf-8"),
                "development\n",
            )

    def test_unchanged_render_is_reported_without_rewriting_output(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "content" / "_index.yaml"
            source.parent.mkdir()
            source.touch()
            output = root / "build"
            config = SimpleNamespace(output=output, minify=False)
            environment = Environment(loader=DictLoader({"page.html": "Hello"}))

            def render() -> GeneratedFile:
                return _render_manifest(
                    RenderManifest(
                        source,
                        Path("."),
                        {"_output": "index.html", "_template": "page.html"},
                    ),
                    config,
                    environment,
                )

            first = render()
            destination = output / "index.html"
            first_mtime = destination.stat().st_mtime_ns
            second = render()

            self.assertEqual(first.source, source)
            self.assertEqual(second.source, source)
            self.assertEqual(second.destination, destination)
            self.assertEqual(destination.stat().st_mtime_ns, first_mtime)

    def test_directory_imports_flatten_lists_and_map_filename_stems(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            values = root / "values"
            values.mkdir()
            (values / "b.yaml").write_text("- id: b\n", encoding="utf-8")
            (values / "a.yaml").write_text("- id: a\n", encoding="utf-8")
            listing = root / "list.yaml"
            listing.write_text("values: !import-list values\n", encoding="utf-8")
            mapping = root / "map.yaml"
            mapping.write_text("values: !import-map values\n", encoding="utf-8")

            self.assertEqual(_load_yaml(listing)["values"], [{"id": "a"}, {"id": "b"}])
            self.assertEqual(
                _load_yaml(mapping)["values"],
                {"a": [{"id": "a"}], "b": [{"id": "b"}]},
            )

    def test_includes_fall_back_to_repository_root(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            nested = root / "content" / "nested"
            nested.mkdir(parents=True)
            (root / "shared.txt").write_text("root text\n", encoding="utf-8")
            (root / "shared.yaml").write_text("source: root\n", encoding="utf-8")
            values = root / "values"
            values.mkdir()
            (values / "a.yaml").write_text("- id: a\n", encoding="utf-8")
            source = nested / "page.yaml"
            source.write_text(
                "text: !include shared.txt\n"
                "values: !import shared.yaml\n"
                "listing: !import-list values\n"
                "mapping: !import-map values\n",
                encoding="utf-8",
            )

            self.assertEqual(
                _load_yaml(source, root=root),
                {
                    "text": "root text\n",
                    "values": {"source": "root"},
                    "listing": [{"id": "a"}],
                    "mapping": {"a": [{"id": "a"}]},
                },
            )

    def test_includes_prefer_the_current_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            nested = root / "content" / "nested"
            nested.mkdir(parents=True)
            (root / "shared.yaml").write_text("source: root\n", encoding="utf-8")
            (nested / "shared.yaml").write_text(
                "source: current\n", encoding="utf-8"
            )
            source = nested / "page.yaml"
            source.write_text("values: !import shared.yaml\n", encoding="utf-8")

            self.assertEqual(
                _load_yaml(source, root=root),
                {"values": {"source": "current"}},
            )

    def test_text_comparison_preserves_crlf_output(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "calendar.ics"
            value = "BEGIN:VCALENDAR\r\nEND:VCALENDAR\r\n"

            self.assertTrue(_write_text_if_changed(destination, value))
            first_mtime = destination.stat().st_mtime_ns
            self.assertFalse(_write_text_if_changed(destination, value))

            self.assertEqual(destination.read_bytes(), value.encode("utf-8"))
            self.assertEqual(destination.stat().st_mtime_ns, first_mtime)

    def test_unchanged_assets_are_not_reported_or_rewritten(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            assets = root / "assets"
            output = root / "build"
            source = assets / "data" / "record.json"
            source.parent.mkdir(parents=True)
            source.write_text('{"value": 1}\n', encoding="utf-8")

            copied, removed = _copy_assets(assets, output, minify=False)
            self.assertEqual([item.source for item in copied], [source])
            self.assertEqual(removed, [])
            destination = output / "data" / "record.json"
            first_mtime = destination.stat().st_mtime_ns

            copied, removed = _copy_assets(assets, output, minify=False)
            self.assertEqual(copied, [])
            self.assertEqual(removed, [])
            self.assertEqual(destination.stat().st_mtime_ns, first_mtime)

    def test_changed_and_stale_assets_are_reported(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            assets = root / "assets"
            output = root / "build"
            source = assets / "static" / "site.js"
            source.parent.mkdir(parents=True)
            source.write_text("const value = 1;\n", encoding="utf-8")
            _copy_assets(assets, output, minify=False)
            stale = output / "static" / "stale.js"
            stale.write_text("stale\n", encoding="utf-8")
            source.write_text("const value = 2;\n", encoding="utf-8")

            copied, removed = _copy_assets(assets, output, minify=False)

            self.assertEqual([item.source for item in copied], [source])
            self.assertEqual(removed, [stale])
            self.assertFalse(stale.exists())


if __name__ == "__main__":
    unittest.main()
