import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from jinja2 import DictLoader, Environment

from site_generator.site import (
    GeneratedFile,
    RenderManifest,
    _copy_assets,
    _load_yaml,
    _render_manifest,
    _write_text_if_changed,
)


class BuildChangeTests(unittest.TestCase):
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
