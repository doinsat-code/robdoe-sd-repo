#!/usr/bin/env python3
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from html.parser import HTMLParser

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

try:
    from witness import witness
except ImportError:
    witness = None


class LinkTextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.text_chunks = []
        self._skip = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip = True
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._skip = False

    def handle_data(self, data):
        if not self._skip:
            cleaned = data.strip()
            if cleaned:
                self.text_chunks.append(cleaned)


def scrape_url(url: str, timeout: int = 15) -> dict:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Termux-Sovereign-Scraper/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw_bytes = resp.read()
            status = resp.status
            final_url = resp.geturl()
    except urllib.error.HTTPError as e:
        raw_bytes = e.read() if e.fp else b""
        status = e.code
        final_url = e.geturl() or url

    sha256_digest = hashlib.sha256(raw_bytes).hexdigest()
    html_text = raw_bytes.decode("utf-8", errors="replace")

    parser = LinkTextExtractor()
    parser.feed(html_text)

    record = {
        "requested_url": url,
        "final_url": final_url,
        "status": status,
        "bytes": len(raw_bytes),
        "sha256": sha256_digest,
        "link_count": len(parser.links),
        "links": parser.links[:50],
        "text_preview": " ".join(parser.text_chunks)[:500],
    }

    if witness is not None:
        witness(
            source="wireless_scrape",
            kind="HTTP_GET",
            payload=f"{final_url} | status={status} | sha256={sha256_digest}",
        )

    return record


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 wireless_scrape.py <URL>")
        sys.exit(1)
    result = scrape_url(sys.argv[1])
    print(json.dumps(result, indent=2))
