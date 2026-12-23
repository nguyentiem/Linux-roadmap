"""Render the Markdown curriculum for local use and GitHub Pages."""
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote
import os
import shutil
import xml.etree.ElementTree as ET

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "html"
MD = MarkdownIt("commonmark").enable(["table", "strikethrough"])


def output(path):
    if path == ROOT / "README.md":
        return SITE / "index.html"
    if path.is_relative_to(SITE):
        return path
    result = SITE / "course" / path.relative_to(ROOT)
    return result.with_suffix(".html") if path.suffix == ".md" else result


def relative(source, target):
    return Path(os.path.relpath(output(target), output(source).parent)).as_posix()


def check_svg(path):
    svg = ET.parse(path).getroot()
    model = ET.fromstring(svg.attrib["content"])
    cells = model.findall(".//mxCell")
    if not all(any(c.get(attr) == "1" for c in cells) for attr in ("edge", "vertex")):
        raise ValueError(f"Missing editable shapes or edges in {path}")


def rewrite(tokens, path, assets, documents):
    for token in tokens:
        if token.children:
            rewrite(token.children, path, assets, documents)
        for key in ("href", "src"):
            value = token.attrGet(key)
            if not value:
                continue
            url = urlsplit(value)
            if url.scheme or url.netloc or not url.path:
                continue
            target = (path.parent / unquote(url.path)).resolve()
            if not target.is_relative_to(ROOT) or not target.is_file():
                raise ValueError(f"{path}: broken link {value}")
            if target.suffix == ".md":
                if target not in documents:
                    raise ValueError(f"Page outside curriculum: {target}")
            else:
                assets.add(target)
            token.attrSet(key, relative(path, target) + ("#" + url.fragment if url.fragment else ""))


def render(path, assets, documents):
    text = path.read_text(encoding="utf-8-sig")
    tokens = MD.parse(text)
    rewrite(tokens, path, assets, documents)
    body = MD.renderer.render(tokens, MD.options, {})
    title = escape(text.splitlines()[0].lstrip("# "))
    menu = [("README.md", "Trang chính"), ("ROADMAP.md", "59 bài học"),
            ("GLOSSARY.md", "Thuật ngữ"), ("DOI-CHIEU.md", "Mã cũ"),
            ("html/interactive.html", "Bản tương tác cũ")]
    links = " ".join(f'<a href="{relative(path, ROOT / file)}">{label}</a>' for file, label in menu)
    return f"""<!doctype html>
<html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><link rel="stylesheet" href="{relative(path, SITE / 'assets/course.css')}">
</head><body><nav>{links}</nav><main>{body}</main>
<footer><a href="#">↑ Đầu trang</a></footer></body></html>
"""


class PageLinks(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.ids = set()
        self.urls = []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if attributes.get("id"):
            self.ids.add(attributes["id"])
        for key in ("src", "href"):
            if attributes.get(key):
                self.urls.append(urlsplit(attributes[key]))


def validate(pages):
    docs = {output(p): PageLinks(html) for p, html in pages.items()}
    for path, doc in docs.items():
        for url in doc.urls:
            if url.scheme or url.netloc:
                continue
            target = (path.parent / unquote(url.path)).resolve() if url.path else path
            if target not in docs and not target.is_file():
                raise ValueError(f"{path}: missing {url.geturl()}")
            if url.fragment and target in docs and unquote(url.fragment) not in docs[target].ids:
                raise ValueError(f"{path}: missing anchor {url.geturl()}")
    print(f"Checked {sum(len(doc.urls) for doc in docs.values())} links and asset references")


def build():
    chapters = sorted(ROOT.glob("[0-9][0-9]-*/README.md"))
    lessons = sorted(ROOT.glob("[0-9][0-9]-*/*/README.md"))
    roadmap = (ROOT / "ROADMAP.md").read_text(encoding="utf-8-sig")
    for page in chapters + lessons:
        name = page.relative_to(ROOT).as_posix()
        if f"]({name})" not in roadmap:
            raise ValueError(f"Missing roadmap entry for {name}")
        if page in lessons:
            code = page.parents[1].name[:2] + "." + page.parent.name[:2]
            if not page.read_text(encoding="utf-8-sig").startswith("# " + code + " "):
                raise ValueError(f"Incorrect lesson code in {name}")
            if not list(page.parent.glob("diagrams/*.drawio.svg")):
                raise ValueError(f"No diagram for {name}")
    documents = set(ROOT.glob("*.md"))
    for folder in [c.parent for c in chapters] + [ROOT / n for n in ("references", "tools")]:
        documents.update(folder.rglob("*.md"))
    documents.add(ROOT / "Basic_core/embedded_linux_roadmap.md")
    assets = set()
    pages = {p: render(p, assets, documents) for p in sorted(documents)}
    for asset in assets:
        if asset.name.endswith(".drawio.svg"):
            check_svg(asset)
        dest = output(asset)
        if dest != asset:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(asset, dest)
    validate(pages)
    for p, html in pages.items():
        dest = output(p)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(html, encoding="utf-8", newline="\n")
    print(f"Built {len(chapters)} sections, {len(lessons)} lessons, {len(pages)} pages, {len(assets)} assets")


if __name__ == "__main__":
    build()
