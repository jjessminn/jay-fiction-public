#!/usr/bin/env python3
"""Build the static J.A.Y. reading site from stories/, covers/, and data/catalog.json."""

from __future__ import annotations

import html
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORIES = ROOT / "stories"
COVERS = ROOT / "covers"
DATA = ROOT / "data" / "catalog.json"
MEDIA = ROOT / "media" / "covers"
BOOKS = ROOT / "books"

CHAPTER_RE = re.compile(r"^## Chapter\s+(\d+)\s*[:—-]\s*(.+)$")
ITALIC_RE = re.compile(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)")
BOLD_RE = re.compile(r"\*\*(.+?)\*\*")


def slugify_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def find_story_file(story_id: str) -> Path:
    matches = sorted(STORIES.glob(f"story-{story_id}-*.md"))
    if not matches:
        raise FileNotFoundError(f"No story file for {story_id}")
    return matches[0]


def find_cover_file(story_id: str) -> Path:
    matches = sorted(COVERS.glob(f"cover-{story_id}-*.png"))
    if not matches:
        raise FileNotFoundError(f"No cover file for {story_id}")
    return matches[0]


def convert_covers(story_id: str, src: Path) -> tuple[str, str]:
    MEDIA.mkdir(parents=True, exist_ok=True)
    thumb = MEDIA / f"{story_id}-thumb.webp"
    reader = MEDIA / f"{story_id}-reader.webp"
    try:
        from PIL import Image
    except ImportError as exc:
        raise SystemExit("Pillow is required to convert covers") from exc

    with Image.open(src) as im:
        im = im.convert("RGB")
        thumb_im = im.copy()
        thumb_im.thumbnail((480, 853))
        thumb_im.save(thumb, "WEBP", quality=78, method=6)
        reader_im = im.copy()
        reader_im.thumbnail((1440, 2560))
        reader_im.save(reader, "WEBP", quality=82, method=6)
    return (
        f"media/covers/{thumb.name}",
        f"media/covers/{reader.name}",
    )


def is_pov_label(para: str) -> bool:
    text = para.strip()
    if text.startswith("*") and text.endswith("*") and text.count("*") == 2:
        text = text.strip("*").strip()
    if not text or any(ch in text for ch in '.?!"“”'):
        return False
    words = text.split()
    if not (1 <= len(words) <= 3):
        return False
    return all(word[:1].isupper() for word in words)


def inline_md(text: str) -> str:
    text = html.escape(text)
    text = BOLD_RE.sub(r"<strong>\1</strong>", text)
    text = ITALIC_RE.sub(r"<em>\1</em>", text)
    return text


def parse_story(path: Path) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    title = ""
    chapters: list[dict] = []
    current = None
    buf: list[str] = []

    def flush_para():
        nonlocal buf
        if current is None:
            buf = []
            return
        para = " ".join(part.strip() for part in buf).strip()
        buf = []
        if not para:
            return
        if para in {"* * *", r"\* \* \*", "***"}:
            current["blocks"].append(("break", ""))
            return
        if para in {"THE END", "*THE END*"}:
            current["blocks"].append(("end", "THE END"))
            return
        if not current["blocks"] and not current["pov"] and is_pov_label(para):
            current["pov"] = para.strip("*").strip()
            return
        current["blocks"].append(("p", para))

    for raw in lines:
        line = raw.rstrip()
        if not title and line.startswith("# "):
            title = line[2:].strip()
            continue
        m = CHAPTER_RE.match(line)
        if m:
            flush_para()
            if current:
                chapters.append(current)
            current = {
                "num": int(m.group(1)),
                "title": m.group(2).strip(),
                "pov": "",
                "blocks": [],
            }
            continue
        if current is None:
            continue
        if not line.strip():
            flush_para()
            continue
        buf.append(line)
    flush_para()
    if current:
        chapters.append(current)
    return {"title": title, "chapters": chapters}


WARNING_ICON = (
    '<svg class="warning-icon" viewBox="0 0 24 24" width="28" height="28" aria-hidden="true" focusable="false">'
    '<path fill="currentColor" d="M12 3.2 22 20.5H2L12 3.2zm0 5.3c-.6 0-1 .4-1 1v5.2c0 .6.4 1 1 1s1-.4 1-1V9.5c0-.6-.4-1-1-1zm0 9.2a1.15 1.15 0 1 0 0 2.3 1.15 1.15 0 0 0 0-2.3z"/>'
    "</svg>"
)


def note_parts(note: str | dict) -> tuple[str, bool]:
    if isinstance(note, dict):
        return str(note.get("text", "")), bool(note.get("highlight"))
    return str(note), False


def warning_box(rating: str, notes: list) -> str:
    chips = []
    for note in notes:
        text, highlight = note_parts(note)
        css = ' class="highlight"' if highlight else ""
        chips.append(f"<li{css}><strong>{html.escape(text)}</strong></li>")
    chips = "".join(chips)
    return f"""<aside class="content-warning" role="note">
      <div class="warning-head">{WARNING_ICON}<h2>Content warning · Rated {html.escape(rating)}</h2></div>
      <ul class="warning-notes">{chips}</ul>
    </aside>"""


def page_shell(title: str, body: str, depth: int, reader: bool = False, rating: str | None = None) -> str:
    prefix = "../" * depth
    rating_attr = f' data-story-rating="{html.escape(rating)}"' if rating else ""
    theme_btn = '<button class="icon-btn" type="button" data-theme-toggle>Dark mode</button>'
    extra = ""
    body_class = "reader" if reader else ""
    if reader:
        extra = """
        <button class="icon-btn" type="button" data-font-smaller aria-label="Smaller text">A−</button>
        <button class="icon-btn" type="button" data-font-bigger aria-label="Bigger text">A+</button>
        """
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <link rel="stylesheet" href="{prefix}assets/site.css">
  <script>
    (function () {{
      try {{
        var theme = localStorage.getItem("jay-theme") || "light";
        document.documentElement.setAttribute("data-theme", theme);
        var raw = localStorage.getItem("jay-font");
        var font = raw === null ? 1 : Number(raw);
        var steps = [1, 1.15, 1.3, 1.5, 1.75];
        if (font >= 0 && font < steps.length) {{
          document.documentElement.style.setProperty("--read-size", steps[font] + "rem");
        }}
        var age = localStorage.getItem("jay-age-21");
        if (age !== "yes" && age !== "no") {{
          document.documentElement.classList.add("age-pending");
        }}
        var pageRating = {json.dumps(rating) if rating else "null"};
        if (age === "no" && pageRating && parseInt(pageRating, 10) > 16) {{
          window.location.replace("{prefix}index.html");
        }}
      }} catch (e) {{
        document.documentElement.classList.add("age-pending");
      }}
    }})();
  </script>
</head>
<body class="{body_class}" data-library-href="{prefix}index.html"{rating_attr}>
  <div class="age-gate" data-age-gate hidden>
    <div class="age-card">
      <p class="age-kicker">J.A.Y.</p>
      <h1>Are you 21 or older?</h1>
      <p>Some stories are for readers 21 and over.</p>
      <div class="age-actions">
        <button class="btn btn-primary" type="button" data-age-yes>Yes, I'm 21 or older</button>
        <button class="btn" type="button" data-age-no>No, I'm under 21</button>
      </div>
    </div>
  </div>
  <header class="{'reader-toolbar' if reader else 'site-header'}">
    <div class="wrap header-row">
      <a class="brand" href="{prefix}index.html">
        <strong>J.A.Y.</strong>
        <span>Stories to read</span>
      </a>
      <div class="{'reader-tools' if reader else 'header-actions'}">
        {extra}
        {theme_btn}
      </div>
    </div>
  </header>
  {body}
  <footer class="site-footer">
    <div class="wrap">
      <p>J.A.Y.</p>
      <p>Some stories are for readers 21 and over.</p>
      <p>All rights reserved.</p>
    </div>
  </footer>
  <script src="{prefix}assets/site.js"></script>
</body>
</html>
"""


def unique_sorted(values: list[str]) -> list[str]:
    return sorted(set(values), key=str.lower)


def build() -> None:
    catalog = json.loads(DATA.read_text(encoding="utf-8"))
    if BOOKS.exists():
        shutil.rmtree(BOOKS)
    BOOKS.mkdir(parents=True)

    stories = []
    for item in catalog["stories"]:
        story_id = item["id"]
        parsed = parse_story(find_story_file(story_id))
        thumb, reader = convert_covers(story_id, find_cover_file(story_id))
        story = {**item, **parsed, "thumb": thumb, "reader_cover": reader}
        if not story["title"]:
            story["title"] = item["title"]
        stories.append(story)

    genres = unique_sorted([g for s in stories for g in s["genres"]])
    tags = unique_sorted([t for s in stories for t in s["tags"]])
    ratings = unique_sorted([s["rating"] for s in stories])

    chips = []
    chips.append('<div class="filter-block"><h2>Genre</h2><div class="chip-row">')
    chips.append('<button class="chip" type="button" data-filter="genre" data-value="All" aria-pressed="true">All</button>')
    blocked = {"lgbtq+", "lgbtq", "gay", "same-sex", "same sex"}
    for g in genres:
        glow = g.strip().lower()
        if glow in blocked or any(bad in glow for bad in ("lgbtq", "yaoi", "yuri", "lesbian", "same-sex", "shounen-ai", "shoujo-ai")) or glow in {"bl", "gl", "gay"}:
            raise SystemExit(f"Blocked genre on the site: {g}")
        chips.append(f'<button class="chip" type="button" data-filter="genre" data-value="{html.escape(g)}" aria-pressed="false">{html.escape(g)}</button>')
    chips.append("</div></div>")
    chips.append('<div class="filter-block"><h2>Rating</h2><div class="chip-row">')
    chips.append('<button class="chip" type="button" data-filter="rating" data-value="All" aria-pressed="true">All</button>')
    for r in ratings:
        chips.append(f'<button class="chip" type="button" data-filter="rating" data-value="{html.escape(r)}" aria-pressed="false">{html.escape(r)}</button>')
    chips.append("</div></div>")
    tag_counts = {}
    for s in stories:
        for t in s["tags"]:
            tag_counts[t] = tag_counts.get(t, 0) + 1
    popular = [t for t in tags if tag_counts.get(t, 0) >= 3]
    extra = [t for t in tags if t not in popular]
    chips.append('<div class="filter-block"><h2>Popular tags</h2><div class="chip-row">')
    chips.append('<button class="chip" type="button" data-filter="tag" data-value="All" aria-pressed="true">All</button>')
    for t in popular + extra:
        low = t.strip().lower()
        if low in blocked or any(bad in low for bad in ("same-sex", "lgbtq", "yaoi", "yuri", "lesbian", "shounen-ai", "shoujo-ai")) or low in {"bl", "gl", "gay"}:
            raise SystemExit(f"Blocked tag on the site: {t}")
    for t in popular:
        chips.append(f'<button class="chip" type="button" data-filter="tag" data-value="{html.escape(t)}" aria-pressed="false">{html.escape(t)}</button>')
    chips.append("</div></div>")
    chips.append('<details class="filter-block tag-block"><summary>Choose a tag</summary><div class="chip-row">')
    for t in extra:
        chips.append(f'<button class="chip" type="button" data-filter="tag" data-value="{html.escape(t)}" aria-pressed="false">{html.escape(t)}</button>')
    chips.append("</div></details>")

    cards = []
    for s in stories:
        cards.append(
            f'''<a class="card" data-story-card href="books/{s["id"]}/index.html" data-genres="{html.escape("|".join(s["genres"]))}" data-tags="{html.escape("|".join(s["tags"]))}" data-rating="{html.escape(s["rating"])}">
              <img src="{s["thumb"]}" alt="Cover of {html.escape(s["title"])}" width="480" height="853">
              <div class="card-body">
                <h2>{html.escape(s["title"])}</h2>
                <div class="meta"><span class="badge rating-badge">Rated {html.escape(s["rating"])}</span><span>{html.escape(", ".join(s["genres"]))}</span></div>
              </div>
            </a>'''
        )

    index_body = f"""
  <main class="wrap">
    <section class="hero">
      <h1>Pick a story</h1>
      <p>Tap a cover to open the chapter list. Use the buttons below to find a story by genre, rating, or tag.</p>
      <p>Some stories are for readers 21 and over. Check the rating on each cover.</p>
    </section>
    <section class="filters" aria-label="Story filters">
      {''.join(chips)}
    </section>
    <div class="results-bar">
      <span data-result-count>{len(stories)} stories</span>
      <button class="btn" type="button" data-clear-filters>Show all stories</button>
    </div>
    <section class="grid" data-library-grid>
      {''.join(cards)}
    </section>
    <p class="empty" data-empty hidden>No stories match those choices. Tap Show all stories to start again.</p>
  </main>
"""
    (ROOT / "index.html").write_text(page_shell("J.A.Y. stories", index_body, 0), encoding="utf-8")
    (ROOT / "404.html").write_text(
        page_shell(
            "Page not found · J.A.Y.",
            '<main class="wrap"><h1>That page is not here</h1><p><a class="btn btn-primary" href="index.html">Back to all stories</a></p></main>',
            0,
        ),
        encoding="utf-8",
    )

    for s in stories:
        story_dir = BOOKS / s["id"]
        story_dir.mkdir(parents=True, exist_ok=True)
        chapter_links = []
        for ch in s["chapters"]:
            chapter_links.append(
                f'<a class="chapter-link" href="{ch["num"]:02d}/index.html">Chapter {ch["num"]}: {html.escape(ch["title"])}</a>'
            )
        tags = "".join(f'<span class="badge">{html.escape(t)}</span>' for t in s["tags"])
        notes = s.get("content_notes") or []
        story_note = (f'<p class="story-note"><strong>Story note:</strong> {html.escape(s["story_note"])}</p>' if s.get("story_note") else "")
        story_body = f"""
  <main class="wrap">
    <p><a class="btn" href="../../index.html">Back to all stories</a></p>
    <section class="story-hero">
      <img src="../../{s["reader_cover"]}" alt="Cover of {html.escape(s["title"])}" width="720" height="1280">
      <div class="story-copy">
        <h1>{html.escape(s["title"])}</h1>
        <p>by J.A.Y.</p>
        <p class="rating-line">Rating: {html.escape(s["rating"])}</p>
        <div class="meta">{''.join(f'<span class="badge">{html.escape(g)}</span>' for g in s["genres"])}{tags}</div>
      </div>
    </section>
    {warning_box(s["rating"], notes)}
    <p class="story-summary">{html.escape(s["summary"])}</p>{story_note}
    <p><a class="btn btn-primary" href="01/index.html">Start reading</a></p>
    <h2>Chapters</h2>
    <nav class="chapter-list" aria-label="Chapters">
      {''.join(chapter_links)}
    </nav>
  </main>
"""
        (story_dir / "index.html").write_text(
            page_shell(f'{s["title"]} · J.A.Y.', story_body, 2, rating=s["rating"]), encoding="utf-8"
        )

        for i, ch in enumerate(s["chapters"]):
            ch_dir = story_dir / f"{ch['num']:02d}"
            ch_dir.mkdir(parents=True, exist_ok=True)
            blocks = []
            if ch["pov"]:
                blocks.append(f'<p class="pov">{html.escape(ch["pov"])}</p>')
            for kind, text in ch["blocks"]:
                if kind == "break":
                    blocks.append('<p class="scene-break">* * *</p>')
                elif kind == "end":
                    blocks.append("<p><strong>THE END</strong></p>")
                else:
                    blocks.append(f"<p>{inline_md(text)}</p>")
            prev_link = (
                f'<a class="nav-link" href="../{s["chapters"][i-1]["num"]:02d}/index.html">Previous chapter</a>'
                if i > 0
                else '<span class="nav-link" aria-disabled="true">Previous chapter</span>'
            )
            next_link = (
                f'<a class="nav-link" href="../{s["chapters"][i+1]["num"]:02d}/index.html">Next chapter</a>'
                if i < len(s["chapters"]) - 1
                else '<span class="nav-link" aria-disabled="true">Next chapter</span>'
            )
            chapter_warning = warning_box(s["rating"], s.get("content_notes") or []) if ch["num"] == 1 else ""
            chapter_body = f"""
  <main class="chapter">
    <p><a class="btn" href="../index.html">Chapter list</a></p>
    {chapter_warning}
    <h1>Chapter {ch["num"]}: {html.escape(ch["title"])}</h1>
    {''.join(blocks)}
    <nav class="chapter-nav" aria-label="Chapter navigation">
      {prev_link}
      {next_link}
    </nav>
    <p><a class="btn" href="../../index.html">Back to library</a></p>
  </main>
"""
            (ch_dir / "index.html").write_text(
                page_shell(f'{s["title"]} · Chapter {ch["num"]}', chapter_body, 3, reader=True, rating=s["rating"]),
                encoding="utf-8",
            )

    print(f"Built {len(stories)} stories")


if __name__ == "__main__":
    build()
