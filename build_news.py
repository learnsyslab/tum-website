#!/usr/bin/env python3
"""Build news.html (sidebar fragment for the TUM CurlContent plugin) from news.yaml.

    python build_news.py              # writes news.html
    python build_news.py --preview    # also writes preview_news.html (mock sidebar)
                                      # and preview_news_page.html

Also writes news_page.html, the News page (Our Lab -> News): every item, newest first,
each with an anchor; items with `papers:` show a preview card per paper. In the sidebar,
a link to "#<id>" (e.g. [Two papers](#iclr-2027)) goes to that item on the News page.
"""
import argparse
import datetime
import base64
import io
import re

import yaml
from PIL import Image, ImageDraw, ImageOps

from build_team import esc, link, SITE
from build_robots import CARD_BG, CORNER, tile_corners

INPUT_FILE = "news.yaml"
OUTPUT_FILE = "news.html"
PREVIEW_TEMPLATE = "preview_template.html"
PREVIEW_FILE = "preview_news.html"
PAGE_FILE = "news_page.html"
PAGE_PREVIEW_FILE = "preview_news_page.html"
NEWS_PAGE = None                     # TYPO3 address of the News page, e.g. "/lsy/lab/news/";
                                     # None until the page exists: #id links show as plain text
PAPER_W, PAPER_H = 960, 400          # paper preview image, 12:5
MAX_AUTHORS = 8                      # longer author lists: first 3, lab members, et al.
MAX_ITEMS = 5
EMPTY_TEXT = "No news yet."


def rich_text(text, on_page=False):
    """Escape text; [label](https://...) becomes a link. [label](#id) links to item `id`
    on the News page (on the page itself the label stays plain text)."""
    out, pos = [], 0
    for m in re.finditer(r"\[([^\]]+)\]\(([^)\s]+)\)", text):
        out.append(esc(text[pos:m.start()]))
        url = m.group(2)
        if url.startswith("#"):
            out.append(esc(m.group(1)) if on_page or not NEWS_PAGE else link(NEWS_PAGE + url, esc(m.group(1))))
        else:
            out.append(link(url, esc(m.group(1))))
        pos = m.end()
    out.append(esc(text[pos:]))
    return "".join(out)


def fmt_date(d):
    if isinstance(d, str):
        d = datetime.date.fromisoformat(d)
    return d.strftime("%b %Y")


def build(data):
    items = sorted(data.get("items") or [], key=lambda i: str(i["date"]), reverse=True)
    items = items[:MAX_ITEMS]
    if not items:
        return "<p><small>%s</small></p>\n" % EMPTY_TEXT
    rows = []
    for n, it in enumerate(items):
        last = n == len(items) - 1
        rows.append('<li class="%s"><small class="d-block"><strong>%s</strong></small>%s</li>'
                    % ("mb-0" if last else "border-bottom pb-2 mb-2",
                       esc(fmt_date(it["date"])), link(it.get("url"), rich_text(it["text"])) if it.get("url") else rich_text(it["text"])))
    return '<ul class="list-unstyled mb-0">\n%s\n</ul>\n' % "\n".join(rows)


def lab_names():
    with open("members.yaml", encoding="utf-8") as f:
        m = yaml.safe_load(f)
    names = {m["professor"]["name"]}
    for g in m.get("groups", []):
        names.update(x["name"] for x in g.get("members", []))
    return names


def authors_html(authors, lab):
    """Lab members in bold; long lists shortened to the first 3, lab members, et al."""
    if isinstance(authors, str):
        authors = [a.strip() for a in authors.split(",")]
    def is_lab(a):
        return any(a.replace(" P.", "") == n or a == n for n in lab)
    shown = authors
    if len(authors) > MAX_AUTHORS:
        shown = authors[:3] + [a for a in authors[3:] if is_lab(a)]
    out = ", ".join("<strong>%s</strong>" % esc(a) if is_lab(a) else esc(a) for a in shown)
    return out + (", et al." if len(shown) < len(authors) else "")


def paper_image(path):
    img = ImageOps.fit(Image.open(path).convert("RGB"), (PAPER_W, PAPER_H), Image.LANCZOS)
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, PAPER_W - 1, PAPER_H - 1), radius=CORNER, fill=255)
    img = Image.composite(img, Image.new("RGB", img.size, CARD_BG), mask)
    buf = io.BytesIO()
    img.save(buf, "WEBP", quality=80, method=6)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def paper_card(p, lab):
    links = p.get("links") or []
    img = ""
    if p.get("image"):
        img = ('<img src="%s" alt="%s" width="%d" height="%d" class="d-block w-100 mb-3">'
               % (paper_image(p["image"]), esc(p["title"]), PAPER_W, PAPER_H))
        if links:
            img = link(links[0]["url"], img)
    body = ['<h3 class="h5 mt-0 mb-2">%s</h3>' % esc(p["title"])]
    if p.get("authors"):
        body.append('<p class="mb-2"><small>%s</small></p>' % authors_html(p["authors"], lab))
    if p.get("text"):
        body.append('<p class="mb-2">%s</p>' % rich_text(p["text"]))
    if links:
        # Rounded buttons: the theme squares off .btn, but keeps nav pills rounded.
        body.append('<div class="nav nav-pills mt-3">%s</div>' % "".join(
            link(l["url"], "%s &#8594;" % esc(l["text"]),
                 ' class="nav-link border border-primary me-2 mb-2 %s"' % ("active" if i == 0 else "link-primary"))
            for i, l in enumerate(links)))
    return ('   <div class="col-12 col-md-6 d-flex">\n    <div class="c-card c-card--box position-relative w-100">\n'
            '     %s%s\n     %s\n    </div>\n   </div>' % (img, "\n     ".join(body), tile_corners()))


def item_id(it):
    return it.get("id") or "news-%s" % str(it["date"])


def build_page(data):
    lab = lab_names()
    items = sorted(data.get("items") or [], key=lambda i: str(i["date"]), reverse=True)
    out = []
    for it in items:
        head = ('  <p class="mb-1"><small><strong>%s</strong></small></p>\n  <h2 class="h4 mt-0 mb-3">%s</h2>'
                % (esc(fmt_date(it["date"]).upper()), rich_text(it["text"], on_page=True)))
        if it.get("url"):
            head += '\n  <p class="mb-3">%s</p>' % link(it["url"], "More &#8594;")
        cards = ""
        if it.get("papers"):
            cards = ('\n  <div class="row g-4">\n%s\n  </div>'
                     % "\n".join(paper_card(p, lab) for p in it["papers"]))
        out.append(' <section id="%s" class="mb-5">\n%s%s\n </section>' % (esc(item_id(it)), head, cards))
    return '<div class="lsy-news-page">\n%s\n</div>\n' % "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    args = ap.parse_args()
    with open(INPUT_FILE, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    html = build(data)
    with open(OUTPUT_FILE, "w", encoding="ascii") as f:
        f.write(html)
    print("Wrote %s: %d items shown." % (OUTPUT_FILE, min(len(data.get("items") or []), MAX_ITEMS)))
    page = build_page(data)
    with open(PAGE_FILE, "w", encoding="ascii", errors="xmlcharrefreplace") as f:
        f.write(page)
    print("Wrote %s: %d KB." % (PAGE_FILE, len(page) // 1024))
    if args.preview:
        with open(PREVIEW_TEMPLATE, encoding="utf-8") as f:
            tpl = f.read()
        frag = ('<div class="c-aside" style="max-width:240px"><h2>News</h2>\n%s</div>'
                % html.replace('href="/lsy/', 'href="%s/lsy/' % SITE))
        with open(PREVIEW_FILE, "w", encoding="utf-8") as f:
            f.write(tpl.replace("{{CONTENT}}", frag))
        print("Wrote %s." % PREVIEW_FILE)
        with open(PAGE_PREVIEW_FILE, "w", encoding="utf-8") as f:
            f.write(tpl.replace('<h1 class="mb-4">Team</h1>', '<h1 class="mb-4">News</h1>')
                    .replace("{{CONTENT}}", page.replace('href="/lsy/', 'href="%s/lsy/' % SITE)))
        print("Wrote %s." % PAGE_PREVIEW_FILE)


if __name__ == "__main__":
    main()
