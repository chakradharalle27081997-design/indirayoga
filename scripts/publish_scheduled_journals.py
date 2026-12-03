#!/usr/bin/env python3
"""Publish approved HTML journals whose publish_at date/time has arrived."""
from datetime import datetime, timezone
from pathlib import Path
import html
import json
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
QUEUE = ROOT / "blog" / "queue"
MANIFEST = QUEUE / "manifest.json"
BLOG_INDEX = ROOT / "blog" / "index.html"
SITEMAP = ROOT / "sitemap.xml"
BASE_URL = "https://www.navirayoga.in"

def fail(message):
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)

def write_preview_index(entries):
    """Create a browsable page for all journals still waiting in the queue."""
    cards = []
    for entry in sorted(entries, key=lambda x: x.get("publish_at", "")):
        slug = html.escape(entry.get("slug", ""), quote=True)
        title = html.escape(entry.get("title", "Untitled"))
        category = html.escape(entry.get("category", "Journal"))
        excerpt = html.escape(entry.get("excerpt", ""))
        publish_at = html.escape(entry.get("publish_at", ""))
        preview_url = f"/blog/queue/{slug}"
        cards.append(
            f'<article class="card"><p class="meta">{category} · Scheduled: {publish_at}</p>'
            f'<h2>{title}</h2><p>{excerpt}</p>'
            f'<a href="{preview_url}" target="_blank" rel="noopener">Preview journal ↗</a></article>'
        )
    cards_html = "\\n".join(cards) or '<p>No journals are currently queued.</p>'
    page = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>NaviraYoga | Journal Preview Queue</title>
<style>
:root{color-scheme:light}*{box-sizing:border-box}body{margin:0;background:#f5f3ec;color:#283b32;font:16px/1.6 system-ui,-apple-system,Segoe UI,sans-serif}
header{padding:42px 20px;background:#e6ebe2;text-align:center}header p{margin:8px 0;color:#64766b}
main{max-width:900px;margin:32px auto;padding:0 18px}.card{background:#fff;border:1px solid #e1e5dc;border-radius:14px;padding:22px;margin:0 0 16px}
.meta{font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:#718174}h1{font-size:30px;margin:0}h2{font-size:20px;margin:8px 0}a{color:#496b56;font-weight:650}
footer{text-align:center;padding:28px;color:#718174;font-size:13px}
</style></head><body><header><h1>NaviraYoga Journal Previews</h1><p>Review each draft before its scheduled publication.</p></header>
<main>__CARDS__</main><footer>Private working link · Drafts are not listed in the public journal index.</footer></body></html>"""
    (QUEUE / "index.html").write_text(page.replace("__CARDS__", cards_html), encoding="utf-8")

def main():
    if not MANIFEST.exists():
        print("No journal queue manifest found; nothing to publish.")
        return
    try:
        entries = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"Cannot parse {MANIFEST}: {exc}")
    if not isinstance(entries, list):
        fail("manifest.json must contain a JSON array.")

    now = datetime.now(timezone.utc)
    due, pending = [], []
    for entry in entries:
        try:
            publish_at = datetime.fromisoformat(entry["publish_at"].replace("Z", "+00:00"))
            if publish_at.tzinfo is None:
                fail(f"publish_at must include a timezone: {entry.get('slug')}")
            (due if publish_at.astimezone(timezone.utc) <= now else pending).append(entry)
        except (KeyError, ValueError, TypeError) as exc:
            fail(f"Invalid queue entry {entry!r}: {exc}")

    if not due:
        write_preview_index(entries)
        print("No approved journals are due. Queue unchanged.")
        return

    index = BLOG_INDEX.read_text(encoding="utf-8")
    sitemap = SITEMAP.read_text(encoding="utf-8")
    published = []
    for entry in sorted(due, key=lambda x: x["publish_at"]):
        required = ("slug", "file", "title", "category", "excerpt", "image", "alt", "publish_at")
        missing = [key for key in required if not entry.get(key)]
        if missing:
            fail(f"Queue entry {entry.get('slug', '(unknown)')} missing: {', '.join(missing)}")

        slug = entry["slug"]
        if "/" in slug or "\\" in slug or not slug.endswith(".html"):
            fail(f"slug must be a simple .html filename: {slug}")
        source = (ROOT / entry["file"]).resolve()
        destination = ROOT / "blog" / slug
        if ROOT not in source.parents or not source.is_file():
            fail(f"Queued HTML file not found or outside repository: {entry['file']}")
        if destination.exists():
            fail(f"Destination already exists; refusing to overwrite: blog/{slug}")
        url = f"{BASE_URL}/blog/{slug}"
        if url in sitemap or f'href="/blog/{slug}"' in index:
            fail(f"Journal already appears to be published: {slug}")

        category = html.escape(entry["category"], quote=True)
        title = html.escape(entry["title"])
        excerpt = html.escape(entry["excerpt"])
        image = html.escape(entry["image"], quote=True)
        alt = html.escape(entry["alt"], quote=True)
        card = (
            f'<article class="journal-card" data-category="{category}">'
            f'<div class="journal-art cover-compact"><img alt="{alt}" loading="lazy" src="{image}"/></div>'
            f'<div class="journal-copy"><p class="journal-meta">{category.upper()}</p>'
            f'<h2><a href="/blog/{slug}">{title}</a></h2><p>{excerpt}</p>'
            f'<a class="btn-outline" href="/blog/{slug}">Read article →</a></div></article>'
        )
        index_marker = "</div></main><footer>"
        if index_marker not in index:
            fail("Could not find journal-card insertion point in blog/index.html.")
        index = index.replace(index_marker, card + index_marker, 1)
        sitemap_marker = "</urlset>"
        if sitemap_marker not in sitemap:
            fail("Could not find </urlset> in sitemap.xml.")
        lastmod = now.date().isoformat()
        sitemap = sitemap.replace(
            sitemap_marker,
            f"<url><loc>{url}</loc><lastmod>{lastmod}</lastmod></url>\n{sitemap_marker}",
            1
        )
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), str(destination))
        published.append(slug)
        print(f"Published blog/{slug}")

    BLOG_INDEX.write_text(index, encoding="utf-8")
    SITEMAP.write_text(sitemap, encoding="utf-8")
    MANIFEST.write_text(json.dumps(pending, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_preview_index(pending)
    print(f"Published {len(published)} journal(s); {len(pending)} remain queued.")

if __name__ == "__main__":
    main()
