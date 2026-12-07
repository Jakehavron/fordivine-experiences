#!/usr/bin/env python3
"""Rebuild author article lists from each page's JSON-LD.

Michelle Mallett: Article nodes she authored.
Emily Ford: Article or WebPage nodes she authored or reviewed.

Rewrites the list between the AUTHOR_ARTICLES markers and the ItemList in
each ProfilePage graph so the visible rows and the schema stay the same.
Summaries come from each page's meta description. Thumbnails are the 16:9
frames of the desktop titled banners.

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
SITE = "https://www.fordivine.com"
SKIP_PARTS = {"_next", "node_modules", "byline-demo"}
PAGE_TYPES = {"Article", "WebPage", "Report", "NewsArticle", "BlogPosting"}
AUTHORS = (
    {
        "page": ROOT / "author" / "michelle-mallett" / "index.html",
        "id": "https://www.fordivine.com/author/michelle-mallett#person",
        "name": "Michelle Mallett",
        "list_id": "https://www.fordivine.com/author/michelle-mallett#articles",
        "list_name": "Articles by Michelle Mallett",
        "roles": ("author",),
    },
    {
        "page": ROOT / "author" / "emily-ford" / "index.html",
        "id": "https://www.fordivine.com/author/emily-ford#person",
        "name": "Emily Ford",
        "list_id": "https://www.fordivine.com/author/emily-ford#articles",
        "list_name": "Articles reviewed by Emily Ford",
        "roles": ("author", "reviewedBy"),
    },
)
THUMB_SLUGS = {
    "/personal-brand-statistics": "personal-brand-statistics",
    "/resources/brand-bible": "brand-bible",
    "/resources/how-often-to-post-on-social-media": "how-often-to-post-on-social-media",
    "/resources/personal-brand-statement": "personal-brand-statement",
    "/resources/how-to-find-your-brand-voice": "how-to-find-your-brand-voice",
    "/resources/personal-brand-system": "personal-brand-system",
}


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


def person_matches(node, person_id, person_name, roles):
    types = set(as_list(node.get("@type")))
    if not types & PAGE_TYPES:
        return False
    for role in roles:
        for person in as_list(node.get(role)):
            if not isinstance(person, dict):
                continue
            if person.get("@id") == person_id or person.get("name") == person_name:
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


def page_url(node, text):
    url = node.get("url") or node.get("mainEntityOfPage")
    if isinstance(url, dict):
        url = url.get("@id") or url.get("url")
    if not url:
        url = og_content(text, "og:url")
    return str(url or "")


def collect(person_id, person_name, roles):
    pages = []
    report_order = []
    for path in ROOT.rglob("index.html"):
        if any(part in SKIP_PARTS for part in path.parts):
            continue
        text = path.read_text(encoding="utf-8")
        matched = False
        article_node = None
        page_node = None
        for block in load_json_blocks(text):
            nodes = block.get("@graph", [block]) if isinstance(block, dict) else []
            for node in nodes:
                if not isinstance(node, dict):
                    continue
                node_id = str(node.get("@id") or "")
                if node_id.endswith("#report"):
                    for part in as_list(node.get("hasPart")):
                        if isinstance(part, dict) and part.get("@id"):
                            report_order.append(part["@id"])
                if person_matches(node, person_id, person_name, roles):
                    matched = True
                types = set(as_list(node.get("@type")))
                if types & {"Article", "Report"} or node_id.endswith(("#article", "#report")):
                    article_node = node
                elif "WebPage" in types:
                    page_node = node
        if not matched:
            continue
        node = article_node or page_node
        if node is None:
            continue
        url = page_url(page_node or node, text) or page_url(node, text)
        if not url:
            continue
        page_path = local_path(url)
        if page_path.startswith("/author/"):
            continue
        headline = first_h1(text) or str(node.get("headline") or node.get("name") or "").strip()
        description = meta_content(text, "description") or str(node.get("description") or "")
        pages.append({
            "path": page_path,
            "url": site_url(page_path),
            "name": headline,
            "description": description,
            "category": category_for(page_path, node),
            "id": str((article_node or node).get("@id") or ""),
        })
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


def thumb_markup(page):
    slug = THUMB_SLUGS.get(page["path"])
    href = html.escape(page["path"])
    if not slug:
        raise SystemExit(f"no thumbnail for {page['path']}")
    base = f"/author/media/thumbs/{slug}"
    return (
        f'<a class="profile-work__media" href="{href}" tabindex="-1" aria-hidden="true">'
        "<picture>"
        f'<source type="image/avif" srcset="{base}-640.avif 640w, {base}-1280.avif 1280w" sizes="(max-width: 640px) 100vw, 176px">'
        f'<source type="image/webp" srcset="{base}-640.webp 640w, {base}-1280.webp 1280w" sizes="(max-width: 640px) 100vw, 176px">'
        f'<img src="{base}-640.jpg" srcset="{base}-640.jpg 640w, {base}-1280.jpg 1280w" sizes="(max-width: 640px) 100vw, 176px" alt="" width="640" height="360" loading="lazy" decoding="async">'
        "</picture>"
        "</a>"
    )


def render_list(pages):
    rows = []
    for page in pages:
        name = html.escape(page["name"])
        summary = html.escape(page["description"])
        href = html.escape(page["path"])
        tag = html.escape(page["category"])
        rows.append(
            "<li class=\"profile-work\">"
            "<div>"
            f"<p class=\"profile-work__tag\">{tag}</p>"
            f"<h2><a href=\"{href}\">{name}</a></h2>"
            f"<p class=\"profile-work__summary\">{summary}</p>"
            "</div>"
            f"{thumb_markup(page)}"
            "</li>"
        )
    return "\n".join(rows)


def render_item_list(pages, list_id, list_name):
    return {
        "@type": "ItemList",
        "@id": list_id,
        "name": list_name,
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


def update_jsonld(text, pages, list_id, list_name):
    match = re.search(
        r'(<script type="application/ld\+json">\s*)(.*?)(\s*</script>)',
        text,
        flags=re.S,
    )
    if not match:
        raise SystemExit("author page has no JSON-LD")
    data = json.loads(match.group(2))
    graph = data.setdefault("@graph", [])
    item_list = render_item_list(pages, list_id, list_name)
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
            node["hasPart"] = {"@id": item_list["@id"]}
    rendered = json.dumps(data, indent=2, ensure_ascii=False)
    return text[:match.start()] + match.group(1) + "\n" + rendered + "\n" + match.group(3) + text[match.end():]


def main():
    for author in AUTHORS:
        pages = collect(author["id"], author["name"], author["roles"])
        if not pages:
            raise SystemExit(f"no articles found for {author['name']}")
        text = author["page"].read_text(encoding="utf-8")
        text = replace_marked(
            text,
            "<!-- AUTHOR_ARTICLES_START -->",
            "<!-- AUTHOR_ARTICLES_END -->",
            render_list(pages),
        )
        text = update_jsonld(text, pages, author["list_id"], author["list_name"])
        author["page"].write_text(text, encoding="utf-8")
        print(f"{author['name']}: {len(pages)} articles")
        for page in pages:
            print(f"  [{page['category']}] {page['name']}  {page['path']}")


if __name__ == "__main__":
    main()
