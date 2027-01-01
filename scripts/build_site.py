"""Validate and assemble the files intended for GitHub Pages."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
PAGES = ("index.html", "government.html", "resume.html")
FILES = (*PAGES, "resume.pdf", "assets/pyshield-dashboard.png")


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.references = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "a" and "href" in attrs:
            self.references.append(attrs["href"])
        if tag == "img":
            self.references.append(attrs.get("src", ""))
            if "alt" not in attrs:
                raise ValueError("Image is missing alt text")


def validate():
    pages = {}
    for name in FILES:
        if not (ROOT / name).is_file():
            raise ValueError(f"Missing file: {name}")
    for name in PAGES:
        content = (ROOT / name).read_text(encoding="utf-8-sig")
        if re.search(r"tel:|localhost:|jb-server-page", content, re.I):
            raise ValueError(f"Private or development link in {name}")
        page = Page()
        page.feed(content)
        pages[name] = page
    for name, page in pages.items():
        for reference in page.references:
            url = urlsplit(reference)
            if url.scheme in ("https", "http", "mailto"):
                continue
            if url.scheme or url.netloc or url.path.startswith("/"):
                raise ValueError(f"{name}: unsupported reference {reference}")
            target = str(Path(name).parent / unquote(url.path)).replace("\\", "/") if url.path else name
            if target not in FILES:
                raise ValueError(f"{name}: file not in public list: {target}")
            if url.fragment and (target not in pages or unquote(url.fragment) not in pages[target].ids):
                raise ValueError(f"{name}: missing anchor {reference}")


if __name__ == "__main__":
    try:
        validate()
        if "--build" in sys.argv:
            destination = ROOT / "_site"
            for name in FILES:
                output = destination / name
                output.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / name, output)
            # Fail if an old build contains unexpected files.
            unexpected = [str(p.relative_to(destination)) for p in destination.rglob("*")
                          if p.is_file() and p.relative_to(destination).as_posix() not in FILES]
            if unexpected:
                raise ValueError(f"Unexpected files in _site; remove the old build: {unexpected}")
        print("Portfolio links and public files validated.")
    except (ValueError, OSError) as error:
        sys.exit(str(error))
