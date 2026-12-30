"""Controlled HTTP connectivity for VDL applications."""

from urllib.request import Request, urlopen
from urllib.parse import urlsplit


class HTTPService:

    MAX_RESPONSE_BYTES = 5 * 1024 * 1024

    def __init__(self, network):
        self.network = network

    def get(self, url):
        self.network.require_connection()

        parsed = urlsplit(url)

        if parsed.scheme not in ("http", "https"):
            raise ValueError("Only HTTP and HTTPS are supported.")

        if not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Invalid network address.")

        request = Request(
            url,
            headers={"User-Agent": "VDL-Runtime/2.0"}
        )

        with urlopen(request, timeout=10) as response:
            self.network.require_connection()

            content = response.read(self.MAX_RESPONSE_BYTES + 1)

            if len(content) > self.MAX_RESPONSE_BYTES:
                raise ValueError("Response exceeds size limit.")

            self.network.require_connection()

            return {
                "url": response.geturl(),
                "status": response.status,
                "content_type": response.headers.get("Content-Type"),
                "content": content,
            }
