"""Validate generated SEO links and media before publishing."""
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse
from xml.etree import ElementTree as ET

from build_site import BASE, OUT, LABELS, SERIES, ISTANBUL, available
from datetime import datetime

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []
        self.meta = {}
        self.canonicals = []
        self.graph = []
        self.h1 = 0
        self.json = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.refs.extend(attrs[k] for k in ("href", "src", "poster") if k in attrs)
        if tag == "meta":
            self.meta[attrs.get("name")] = attrs.get("content")
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonicals.append(attrs["href"])
        if tag == "h1":
            self.h1 += 1
        if tag == "script":
            self.json = attrs.get("type") == "application/ld+json"

    def handle_data(self, data):
        if self.json:
            self.graph.extend(json.loads(data)["@graph"])

    def handle_endtag(self, tag):
        if tag == "script":
            self.json = False

def require(condition, detail):
    if not condition:
        raise ValueError(detail)

def verify():
    home = (OUT / "index.html").read_text(encoding="utf-8")
    for key, (folder, _, _) in SERIES.items():
        count = home.count(f'data-type="{key}"')
        require(key in LABELS and f'data-kind="{key}"' in home, key)
        series = (OUT / folder / "index.html").read_text(encoding="utf-8")
        require(count and count == series.count(f'data-type="{key}"'), key)
    current = {src.with_suffix(".mp4").name for src, _, _ in available(datetime.now(ISTANBUL))}
    actual = {video.name for video in (OUT / "lessons").glob("*.mp4")}
    require(actual == current, f"Unexpected or missing lessons: {actual ^ current}")
    require(home.count('data-type="') == len(actual), "Archive count mismatch")
    sitemap = ET.parse(OUT / "sitemap.xml")
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9", "v": "http://www.google.com/schemas/sitemap-video/1.1"}
    listed = {n.text for n in sitemap.findall("s:url/s:loc", ns)}
    pages = set()
    old = set(json.loads((OUT.parent / "tools/legacy_urls.json").read_text()).values())
    aliases = set()
    directory = (OUT / "llms.txt").read_text()
    titles, descriptions = set(), set()
    for file in OUT.rglob("index.html"):
        path = file.relative_to(OUT).as_posix().removesuffix("index.html")
        url = BASE + path
        if path.startswith("ders/") and file.parent.name in old:
            redirect = Page()
            text = file.read_text()
            redirect.feed(text)
            dest, = redirect.canonicals
            require(dest in listed and dest != url and f'content="0;url={dest}"' in text, url)
            aliases.add(file.parent.name)
            continue
        pages.add(url)
        page = Page()
        page.feed(file.read_text())
        require(page.canonicals == [url] and page.h1 == 1 and page.meta.get("description"), url)
        if path.startswith("ders/"):
            require(f"({url})" in directory, url)
            title = file.read_text().split("<title>")[1].split("</title>")[0]
            require(title not in titles and page.meta["description"] not in descriptions, url)
            titles.add(title)
            descriptions.add(page.meta["description"])
            videos = [n for n in page.graph if n["@type"] == "VideoObject"]
            require(len(videos) == 1 and videos[0].get("thumbnailUrl") and videos[0].get("uploadDate"), url)
            page.refs.extend([videos[0]["thumbnailUrl"], videos[0]["contentUrl"]])
        for link in page.refs:
            target = urljoin(url, link)
            if target.startswith(BASE):
                dest = OUT / unquote(urlparse(target[len(BASE):]).path)
                require(dest.is_file() or (dest / "index.html").is_file(), (url, link))
    require(aliases == old, "Missing legacy redirects")
    require(listed == pages, "Sitemap and generated pages differ")
    require(set((OUT / "pages.txt").read_text(encoding="utf-8").splitlines()) == pages, "Text sitemap and pages differ")
    require(len(sitemap.findall("s:url/v:video", ns)) == len(actual), "Video sitemap count")
    print(f"Verified {len(pages)} pages and their internal links.")

if __name__ == "__main__":
    verify()
