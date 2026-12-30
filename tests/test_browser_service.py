"""Tests for the VDL browser service."""

import unittest
from unittest.mock import Mock, patch

from vdl.runtime.browser import BrowserService
from vdl.runtime.network import NetworkService
from vdl.runtime.http_service import HTTPService


class BrowserServiceTests(unittest.TestCase):

    def test_html_rendering(self):
        http = Mock()
        http.get.return_value = {
            "url": "https://example.com",
            "content_type": "text/html",
            "content": (
                b"<html><head><title>Test</title></head>"
                b"<body><p>Welcome to VDL</p>"
                b"<script>Hidden code</script></body></html>"
            ),
        }

        browser = BrowserService(http)
        content = browser.navigate("https://example.com")

        self.assertEqual(content, "Welcome to VDL")
        self.assertEqual(browser.url, "https://example.com")

    def test_plain_text(self):
        http = Mock()
        http.get.return_value = {
            "url": "https://example.com",
            "content_type": "text/plain",
            "content": b"VDL browser test",
        }

        browser = BrowserService(http)

        self.assertEqual(
            browser.navigate("https://example.com"),
            "VDL browser test"
        )

    def test_offline_restriction(self):
        network = NetworkService()
        network.set_wifi(False)

        browser = BrowserService(HTTPService(network))

        with patch("vdl.runtime.http_service.urlopen") as request:
            with self.assertRaises(ConnectionError):
                browser.navigate("https://example.com")

            request.assert_not_called()
