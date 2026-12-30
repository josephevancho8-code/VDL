"""Lightweight virtual browser service for VDL."""

from html.parser import HTMLParser


class PageParser(HTMLParser):

    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("head", "script", "style"):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in ("head", "script", "style"):
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden and data.strip():
            self.parts.append(data.strip())


class BrowserService:

    def __init__(self, http):
        self.http = http
        self.url = ""
        self.content = ""

    def navigate(self, url):
        response = self.http.get(url)

        content_type = response["content_type"] or ""
        raw = response["content"].decode("utf-8", errors="replace")

        if "text/html" in content_type:
            parser = PageParser()
            parser.feed(raw)
            parser.close()
            content = "\n".join(parser.parts)
        elif "text/plain" in content_type:
            content = raw
        else:
            raise ValueError("Unsupported page content.")

        self.url = response["url"]
        self.content = content[:50000]

        return self.content
