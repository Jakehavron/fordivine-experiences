#!/usr/bin/env python3
"""Rebuild Michelle Mallett's article list from each page's JSON-LD author.

Scans fordivine-upload-to-github for Article JSON-LD whose author @id is
https://www.fordivine.com/author/michelle-mallett#person or whose author name
is Michelle Mallett. Rewrites the list between the AUTHOR_ARTICLES markers
and the ItemList in her ProfilePage graph so the visible rows and the schema
stay the same.

Category tags:
- Report, when the page path is /personal-brand-statistics, the Article @id
  ends in #report, or @type is Report.
- Otherwise the Article's articleSection, when that field is a non-empty string.
- Guide, when the page lives under /resources/.
- Article, otherwise.

Order: the report first, then pieces named in that report's hasPart, then any
other matching pages by URL.
"""

import html
import json
import re
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1] / "fordivine-upload-to-github"
AUTHOR_PAGE = ROOT / "author" / "michelle-mallett" / "index.html"
AUTHOR_ID = "https://www.fordivine.com/author/michelle-mallett#person"
AUTHOR_NAME = "Michelle Mallett"
SITE = "https://www.fordivine.com"
SKIP_PARTS = {"_next", "node_modules", "byline-demo"}


def load_json_blocks(text):
    blocks = []
    for raw in re.findall(
        r'<script type="application/ld\+json">\s*(.*?)\s*</script>',
        text,
        flags=re.S,
    ):
        try:
            blocks.append(json.loads(raw))
        except json.JSONDecodeError:
            continue
    return blocks


def as_list(value):
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def authored_by_michelle(node):
    for author in as_list(node.get("author")):
        if not isinstance(author, dict):
            continue
        if author.get("@id") == AUTHOR_ID or author.get("name") == AUTHOR_NAME:
            return True
    return False


def local_path(url):
    path = urlparse(url).path or "/"
    if path != "/" and path.endswith("/"):
        path = path[:-1]
    return path


def site_url(path):
    if path.startswith("http"):
        return path
    return SITE + (path if path.startswith("/") else "/" + path)


def root_src(url):
    if not url:
        return ""
    if url.startswith(SITE):
        return url[len(SITE):] or "/"
    return url


def first_h1(text):
    match = re.search(r"<h1\b[^>]*>(.*?)</h1>", text, flags=re.S)
    if not match:
        return ""
    inner = re.sub(r"<[^>]+>", "", match.group(1))
    return html.unescape(re.sub(r"\s+", " ", inner)).strip()


def meta_content(text, name):
    match = re.search(
        rf'<meta[^>]+name="{re.escape(name)}"[^>]+content="([^"]*)"',
        text,
    ) or re.search(
        rf'<meta[^>]+content="([^"]*)"[^>]+name="{re.escape(name)}"',
        text,
    )
    return html.unescape(match.group(1)) if match else ""


def og_content(text, prop):
    match = re.search(
        rf'<meta[^>]+property="{re.escape(prop)}"[^>]+content="([^"]*)"',
        text,
    ) or re.search(
        rf'<meta[^>]+content="([^"]*)"[^>]+property="{re.escape(prop)}"',
        text,
    )
    return html.unescape(match.group(1)) if match else ""


def category_for(path, article):
    types = as_list(article.get("@type"))
    article_id = str(article.get("@id") or "")
    if (
        path == "/personal-brand-statistics"
        or article_id.endswith("#report")
        or "Report" in types
    ):
        return "Report"
    section = article.get("articleSection")
    if isinstance(section, str) and section.strip():
        return section.strip()
    if path.startswith("/resources/"):
        return "Guide"
    return "Article"


def collect():
    pages = []
    report_order = []
    for path in ROOT.rglob("index.html"):
        if any(part in SKIP_PARTS for part in path.parts):
            continue
        text = path.read_text(encoding="utf-8")
        for block in load_json_blocks(text):
            nodes = block.get("@graph", [block]) if isinstance(block, dict) else []
            for node in nodes:
                if not isinstance(node, dict) or not authored_by_michelle(node):
                    continue
                url = node.get("url") or node.get("mainEntityOfPage")
                if isinstance(url, dict):
                    url = url.get("@id") or url.get("url")
                if not url:
                    url = og_content(text, "og:url")
                page_path = local_path(str(url))
                if page_path.startswith("/author/"):
                    continue
                headline = first_h1(text) or str(node.get("headline") or "").strip()
                description = meta_content(text, "description") or str(node.get("description") or "")
                image = og_content(text, "og:image")
                if not image:
                    image_node = node.get("image")
                    if isinstance(image_node, list) and image_node:
                        image_node = image_node[0]
                    if isinstance(image_node, dict):
                        image = image_node.get("url", "")
                    elif isinstance(image_node, str):
                        image = image_node
                pages.append({
                    "path": page_path,
                    "url": site_url(page_path),
                    "name": headline,
                    "description": description,
                    "image": root_src(image),
                    "category": category_for(page_path, node),
                    "id": str(node.get("@id") or ""),
                })
                for part in as_list(node.get("hasPart")):
                    if isinstance(part, dict) and part.get("@id"):
                        report_order.append(part["@id"])
    # One row per path. A page can match more than one JSON-LD node.
    unique = {}
    for page in pages:
        unique.setdefault(page["path"], page)
    order_index = {item_id: index for index, item_id in enumerate(report_order)}

    def sort_key(page):
        if page["path"] == "/personal-brand-statistics" or page["id"].endswith("#report"):
            return (0, 0, page["path"])
        if page["id"] in order_index:
            return (1, order_index[page["id"]], page["path"])
        return (2, 0, page["path"])

    return sorted(unique.values(), key=sort_key)


def render_list(pages):
    rows = []
    for page in pages:
        name = html.escape(page["name"])
        summary = html.escape(page["description"])
        href = html.escape(page["path"])
        image = html.escape(page["image"])
        tag = html.escape(page["category"])
        rows.append(
            "<li class=\"profile-work\">"
            "<div>"
            f"<p class=\"profile-work__tag\">{tag}</p>"
            f"<h2><a href=\"{href}\">{name}</a></h2>"
            f"<p class=\"profile-work__summary\">{summary}</p>"
            "</div>"
            f"<a class=\"profile-work__media\" href=\"{href}\" tabindex=\"-1\" aria-hidden=\"true\">"
            f"<img src=\"{image}\" alt=\"\" width=\"1200\" height=\"630\">"
            "</a>"
            "</li>"
        )
    return "\n".join(rows)


def render_item_list(pages):
    return {
        "@type": "ItemList",
        "@id": "https://www.fordivine.com/author/michelle-mallett#articles",
        "name": "Articles by Michelle Mallett",
        "itemListOrder": "https://schema.org/ItemListOrderAscending",
        "numberOfItems": len(pages),
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": index,
                "name": page["name"],
                "url": page["url"],
            }
            for index, page in enumerate(pages, start=1)
        ],
    }


def replace_marked(text, start, end, inner):
    pattern = re.compile(
        re.escape(start) + r".*?" + re.escape(end),
        flags=re.S,
    )
    replacement = f"{start}\n{inner}\n{end}"
    updated, count = pattern.subn(replacement, text, count=1)
    if count != 1:
        raise SystemExit(f"missing markers {start}")
    return updated


def update_jsonld(text, pages):
    match = re.search(
        r'(<script type="application/ld\+json">\s*)(.*?)(\s*</script>)',
        text,
        flags=re.S,
    )
    if not match:
        raise SystemExit("author page has no JSON-LD")
    data = json.loads(match.group(2))
    graph = data.setdefault("@graph", [])
    item_list = render_item_list(pages)
    replaced = False
    for index, node in enumerate(graph):
        if isinstance(node, dict) and node.get("@id") == item_list["@id"]:
            graph[index] = item_list
            replaced = True
            break
    if not replaced:
        graph.append(item_list)
    for node in graph:
        if isinstance(node, dict) and node.get("@type") == "ProfilePage":
            node.pop("dateCreated", None)
            node.pop("dateModified", None)
            node["hasPart"] = {"@id": item_list["@id"]}
    rendered = json.dumps(data, indent=2, ensure_ascii=False)
    return text[:match.start()] + match.group(1) + "\n" + rendered + "\n" + match.group(3) + text[match.end():]


def main():
    pages = collect()
    if not pages:
        raise SystemExit("no articles found for Michelle Mallett")
    text = AUTHOR_PAGE.read_text(encoding="utf-8")
    text = replace_marked(
        text,
        "<!-- AUTHOR_ARTICLES_START -->",
        "<!-- AUTHOR_ARTICLES_END -->",
        render_list(pages),
    )
    text = update_jsonld(text, pages)
    AUTHOR_PAGE.write_text(text, encoding="utf-8")
    print(f"{len(pages)} articles")
    for page in pages:
        print(f"  [{page['category']}] {page['name']}  {page['path']}")


if __name__ == "__main__":
    main()
