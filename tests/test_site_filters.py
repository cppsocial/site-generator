import unittest

from site_generator.site import _card_icon, _favicon_url


class SiteFilterTests(unittest.TestCase):
    def test_explicit_card_icon_overrides_the_deduced_favicon(self) -> None:
        self.assertEqual(
            _card_icon("https://example.com/docs", "/static/example.svg"),
            "/static/example.svg",
        )
        self.assertEqual(
            _card_icon("https://example.com/docs"),
            _favicon_url("https://example.com/docs"),
        )

    def test_null_card_icon_disables_discovery(self) -> None:
        self.assertEqual(_card_icon("https://example.com/docs", None), "")

    def test_favicon_uses_only_the_external_site_origin(self) -> None:
        self.assertEqual(
            _favicon_url("https://example.com/docs/page?version=2#install"),
            "https://www.google.com/s2/favicons?"
            "domain_url=https%3A%2F%2Fexample.com&sz=128",
        )

    def test_favicon_keeps_non_default_ports(self) -> None:
        self.assertEqual(
            _favicon_url("http://localhost:8080/docs", 64),
            "https://www.google.com/s2/favicons?"
            "domain_url=http%3A%2F%2Flocalhost%3A8080&sz=64",
        )

    def test_favicon_rejects_non_web_and_relative_urls(self) -> None:
        self.assertEqual(_favicon_url("/resources/"), "")
        self.assertEqual(_favicon_url("mailto:hello@example.com"), "")
        self.assertEqual(_favicon_url(None), "")

    def test_favicon_size_is_bounded(self) -> None:
        self.assertTrue(_favicon_url("https://example.com", 8).endswith("&sz=16"))
        self.assertTrue(_favicon_url("https://example.com", 999).endswith("&sz=256"))


if __name__ == "__main__":
    unittest.main()
