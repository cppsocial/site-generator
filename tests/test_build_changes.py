import tempfile
import unittest
from pathlib import Path

from site_generator.site import _copy_assets, _write_text_if_changed


class BuildChangeTests(unittest.TestCase):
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
