#!/usr/bin/env python3
"""
Import a cat story HTML file into the library.

What it does:
  1. Removes scripts injected by the Gemini canvas exporter (they carry an
     auth token and only work inside gemini.google.com).
  2. Pulls every embedded base64 image out into stories/<slug>/images/,
     so the story HTML becomes small and easy to edit by hand.
  3. Adds a "Library" button to the book's toolbar.
  4. Makes a shelf thumbnail and adds or updates the entry in stories/stories.json.

Usage:
  python tools/import_story.py path/to/Story.html [--slug my-story] [--book 4]
                                                   [--series "Whiskers"] [--blurb "..."]

Re-importing the same slug replaces the story but keeps the manifest
fields you edited by hand (series, book, blurb, cats, etc.).
"""
import argparse
import base64
import datetime
import hashlib
import html
import io
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STORIES = ROOT / "stories"
MANIFEST = STORIES / "stories.json"

INJECTED_RE = re.compile(
    r"<script\b[^>]*\bdata-bard-client-injected\b[^>]*>.*?</script>\s*", re.S | re.I
)
DATA_URI_RE = re.compile(r"data:image/(png|jpe?g|webp|gif|svg\+xml);base64,([A-Za-z0-9+/=]+)")
IMAGES_BLOCK_RE = re.compile(r"window\.IMAGES\s*=\s*(\{.*?\})\s*;", re.S)
LIBRARY_MARK = "data-library-link"


def slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[àáâãäå]", "a", text)
    text = re.sub(r"[èéêë]", "e", text)
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return re.sub(r"-+", "-", text)[:60] or "story"


def split_title(raw: str):
    raw = html.unescape(raw).strip()
    if ":" in raw:
        main, sub = raw.split(":", 1)
        return main.strip(), sub.strip()
    return raw, ""


def extract_images(doc: str, img_dir: Path):
    """Replace data URIs with relative image paths. Returns new doc and key order."""
    img_dir.mkdir(parents=True, exist_ok=True)
    key_for_uri = {}

    # Name images after their window.IMAGES key when possible (ch1.jpg, ch4_2.jpg...)
    m = IMAGES_BLOCK_RE.search(doc)
    ordered_keys = []
    if m:
        try:
            images = json.loads(m.group(1))
            for k, v in images.items():
                if isinstance(v, str) and v.startswith("data:image"):
                    key_for_uri[v] = re.sub(r"[^A-Za-z0-9_-]", "_", k)
                    ordered_keys.append(key_for_uri[v])
        except json.JSONDecodeError:
            pass

    written = {}

    def repl(match):
        ext = {"jpeg": "jpg", "jpg": "jpg", "png": "png", "webp": "webp",
               "gif": "gif", "svg+xml": "svg"}[match.group(1)]
        full = match.group(0)
        if full in written:
            return written[full]
        data = base64.b64decode(match.group(2))
        name = key_for_uri.get(full) or "img-" + hashlib.sha1(data).hexdigest()[:10]
        rel = f"images/{name}.{ext}"
        (img_dir.parent / rel).write_bytes(data)
        written[full] = rel
        return rel

    doc = DATA_URI_RE.sub(repl, doc)
    return doc, ordered_keys, sorted(set(written.values()))


def add_library_button(doc: str) -> str:
    if LIBRARY_MARK in doc:
        return doc
    button = (f'<a {LIBRARY_MARK} class="ui-btn" href="../../" title="Back to the story library" '
              'style="text-decoration:none">&#8592; Library</a>\n        ')
    new, n = re.subn(r'(<div class="top-left">\s*)', r"\1" + button.replace("\\", "\\\\"), doc, count=1)
    if n:
        return new
    floating = (f'<a {LIBRARY_MARK} href="../../" style="position:fixed;top:10px;left:10px;z-index:99999;'
                'padding:6px 12px;border-radius:8px;background:rgba(20,22,30,.9);color:#f7dfa0;'
                'font:600 13px system-ui,sans-serif;text-decoration:none;border:1px solid rgba(228,193,112,.4)">'
                '&#8592; Library</a>')
    return re.sub(r"(<body[^>]*>)", r"\1" + floating, doc, count=1)


def reader_mode(doc: str) -> str:
    """Hide the photo-manager/editor buttons for readers (body.exported-book)."""
    def fix(m):
        tag = m.group(0)
        if "exported-book" in tag:
            return tag
        if 'class="' in tag:
            return tag.replace('class="', 'class="exported-book ', 1)
        return tag[:-1] + ' class="exported-book">'
    return re.sub(r"<body\b[^>]*>", fix, doc, count=1)


def make_thumb(story_dir: Path, image_files, preferred_keys):
    from PIL import Image  # pillow
    candidates = []
    for k in ["cover"] + preferred_keys:
        candidates += [f for f in image_files if Path(f).stem == k]
    candidates += image_files
    for rel in candidates:
        if rel.endswith(".svg"):
            continue
        try:
            im = Image.open(story_dir / rel).convert("RGB")
        except Exception:
            continue
        im.thumbnail((640, 640))
        out = story_dir / "thumb.jpg"
        im.save(out, "JPEG", quality=82)
        return "thumb.jpg"
    return None


def first_caption(doc: str):
    m = re.search(r"\w*[cC]aption:\s*(['\"])(.*?)(?<!\\)\1", doc)
    return m.group(2).replace("\\'", "'") if m else ""


def load_manifest():
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {"library": "The Cat Story Library", "stories": []}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("html", type=Path)
    ap.add_argument("--slug")
    ap.add_argument("--book", type=int, help="order on the shelf (1, 2, 3...)")
    ap.add_argument("--series")
    ap.add_argument("--blurb")
    args = ap.parse_args(argv)

    raw = args.html.read_text(encoding="utf-8", errors="replace")
    doc = INJECTED_RE.sub("", raw)

    t = re.search(r"<title>(.*?)</title>", doc, re.S | re.I)
    title_raw = t.group(1).strip() if t else args.html.stem.replace("_", " ")
    title, subtitle = split_title(title_raw)

    manifest = load_manifest()
    slug = args.slug or slugify(f"{title} {subtitle}" if subtitle else title)
    existing = next((s for s in manifest["stories"] if s["slug"] == slug), None)

    story_dir = STORIES / slug
    if story_dir.exists():
        shutil.rmtree(story_dir)
    story_dir.mkdir(parents=True)

    doc, keys, image_files = extract_images(doc, story_dir / "images")
    doc = reader_mode(doc)
    doc = add_library_button(doc)
    (story_dir / "index.html").write_text(doc, encoding="utf-8")

    thumb = make_thumb(story_dir, image_files, keys)

    entry = existing or {}
    entry.update({
        "slug": slug,
        "title": entry.get("title") or title,
        "subtitle": entry.get("subtitle", subtitle),
        "path": f"stories/{slug}/",
        "thumb": f"stories/{slug}/{thumb}" if thumb else None,
        "illustrations": len([f for f in image_files if not f.endswith(".svg")]),
        "updated": datetime.date.today().isoformat(),
    })
    entry.setdefault("added", entry["updated"])
    entry.setdefault("series", args.series or re.sub(r"\s+(?:[IVX]+|\d+)$", "", title))
    entry.setdefault("blurb", args.blurb or first_caption(doc))
    if args.series:
        entry["series"] = args.series
    if args.blurb:
        entry["blurb"] = args.blurb
    if args.book is not None:
        entry["book"] = args.book
    entry.setdefault("book", max([s.get("book", 0) for s in manifest["stories"]] + [0]) + 1)
    entry.setdefault("print", {"status": "planned"})

    if not existing:
        manifest["stories"].append(entry)
    manifest["stories"].sort(key=lambda s: s.get("book", 999))
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    kb = (story_dir / "index.html").stat().st_size // 1024
    print(f"Imported '{title}' -> stories/{slug}/ ({kb} KB html, {len(image_files)} images)")
    return slug


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
