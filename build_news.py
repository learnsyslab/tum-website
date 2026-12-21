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
                                     # None: #id links go to the standalone page below instead
STANDALONE_DIR = "news"              # news/<id>.html, one page per item with papers, served by
STANDALONE_URL = "https://learnsyslab.github.io/tum-website/news/"   # GitHub Pages
LAB_HOME = "https://www.ce.cit.tum.de/lsy/home/"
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
            target = NEWS_PAGE + url if NEWS_PAGE else STANDALONE_URL + url[1:] + ".html"
            out.append(esc(m.group(1)) if on_page else link(target, esc(m.group(1))))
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


def lab_names(extra=()):
    """Names shown in bold: current members and alumni (members.yaml), plus `lab_authors`
    from news.yaml (e.g. the Toronto Dynamic Systems Lab students). Compared ignoring case."""
    with open("members.yaml", encoding="utf-8") as f:
        m = yaml.safe_load(f)
    names = {m["professor"]["name"]}
    for g in m.get("groups", []) + m.get("alumni", []):
        people = g.get("members", []) + g.get("entries", [])      # alumni groups use entries:
        names.update(x["name"] for x in people if isinstance(x, dict) and x.get("name"))
    names.update(extra)
    return {n.lower() for n in names}


def authors_html(authors, lab):
    """Lab members in bold; long lists shortened to the first 3, lab members, et al."""
    if isinstance(authors, str):
        authors = [a.strip() for a in authors.split(",")]
    def is_lab(a):
        return a.lower() in lab or a.replace(" P.", "").lower() in lab
    shown = authors
    if len(authors) > MAX_AUTHORS:
        shown = authors[:3] + [a for a in authors[3:] if is_lab(a)]
    out = ", ".join("<strong>%s</strong>" % esc(a) if is_lab(a) else esc(a) for a in shown)
    return out + (", et al." if len(shown) < len(authors) else "")


def paper_image(path, contain=False):
    src = Image.open(path).convert("RGB")
    if contain:   # diagrams and plots: shown whole on white, not cropped
        img = Image.new("RGB", (PAPER_W, PAPER_H), "white")
        fg = ImageOps.contain(src, (PAPER_W - 40, PAPER_H - 30), Image.LANCZOS)
        img.paste(fg, ((PAPER_W - fg.width) // 2, (PAPER_H - fg.height) // 2))
    else:
        img = ImageOps.fit(src, (PAPER_W, PAPER_H), Image.LANCZOS)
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
               % (paper_image(p["image"], p.get("fit") == "contain"), esc(p["title"]), PAPER_W, PAPER_H))
        if links:
            img = link(links[0]["url"], img)
    body = ['<p class="mb-1"><small><strong>%s</strong></small></p>' % esc(p["note"].upper())] if p.get("note") else []
    body.append('<h3 class="h5 mt-0 mb-2">%s</h3>' % esc(p["title"]))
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
    lab = lab_names(data.get("lab_authors") or [])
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


STANDALONE_CSS = """
:root{--ink:#072140;--blue:#3070b3;--card:#f0f5fa}
*{box-sizing:border-box}
body{margin:0;font-family:Roboto,"Helvetica Neue",Arial,sans-serif;color:var(--ink);line-height:1.5;background:#fff}
a{color:var(--blue)}
header{background:var(--ink);color:#fff}
header .wrap{display:flex;justify-content:space-between;align-items:center;gap:1rem;padding:1.1rem 1.25rem}
header a{color:#fff;text-decoration:none}
.lab{font-weight:700;font-size:1.05rem;line-height:1.25}
.lab small{display:block;font-weight:400;font-size:.8rem;opacity:.8}
.back{font-size:.9rem;white-space:nowrap;opacity:.9}
.back:hover{opacity:1;text-decoration:underline}
.wrap{max-width:1040px;margin:0 auto}
main{padding:2.5rem 1.25rem 3rem}
.kicker{font-size:.8rem;font-weight:700;letter-spacing:.06em;text-transform:uppercase;margin:0 0 .35rem}
h1{font-size:2rem;line-height:1.2;margin:0 0 1.75rem}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:1.5rem}
.card{background:var(--card);border-radius:12px;padding:1.25rem;display:flex;flex-direction:column}
.card img{display:block;width:100%;aspect-ratio:12/5;object-fit:cover;border-radius:8px;margin-bottom:1rem}
.note{display:inline-block;align-self:flex-start;background:var(--blue);color:#fff;font-size:.72rem;font-weight:700;letter-spacing:.06em;text-transform:uppercase;border-radius:999px;padding:.2rem .7rem;margin:0 0 .6rem}
.tall .card img{aspect-ratio:4/3}
.card img.whole{object-fit:contain;background:#fff;padding:.6rem}
.card h2{font-size:1.2rem;line-height:1.3;margin:0 0 .5rem}
.authors{font-size:.88rem;margin:0 0 1rem}
.desc{margin:0 0 1rem}
.buttons{margin-top:auto;display:flex;flex-wrap:wrap;gap:.5rem}
.btn{display:inline-block;padding:.45rem 1rem;border:1px solid var(--blue);border-radius:6px;text-decoration:none;font-weight:500;color:var(--blue);transition:background .15s,color .15s}
.btn:hover{background:var(--blue);color:#fff}
.btn.primary{background:var(--blue);color:#fff}
.btn.primary:hover{background:#295f98}
footer{border-top:1px solid #e6e6e6;padding:1.25rem 0;font-size:.9rem}
footer .wrap{padding:0 1.25rem;display:flex;flex-wrap:wrap;justify-content:space-between;gap:.5rem 1.5rem}
footer nav a{margin-left:1rem}footer nav a:first-child{margin-left:0}
@media(max-width:600px){h1{font-size:1.5rem}.back{display:none}}
"""


def standalone_page(it, lab):
    """A self-contained page for one news item with papers (real CSS: not filtered by the CMS)."""
    title = rich_text(it["text"], on_page=True)
    plain = re.sub(r"<[^>]+>", "", title)
    cards = []
    for p in it["papers"]:
        links = p.get("links") or []
        img = ""
        if p.get("image"):
            img = '<img src="../%s" alt="" loading="lazy"%s>' % (
                esc(p["image"]), ' class="whole"' if p.get("fit") == "contain" else "")
            if links:
                img = '<a href="%s">%s</a>' % (esc(links[0]["url"]), img)
        parts = [img]
        if p.get("note"):
            parts.append('<p class="note">%s</p>' % esc(p["note"]))
        parts.append("<h2>%s</h2>" % esc(p["title"]))
        if p.get("authors"):
            parts.append('<p class="authors">%s</p>' % authors_html(p["authors"], lab))
        if p.get("text"):
            parts.append('<p class="desc">%s</p>' % rich_text(p["text"]))
        if links:
            parts.append('<div class="buttons">%s</div>' % "".join(
                '<a class="btn%s" href="%s">%s &#8594;</a>' % (" primary" if i == 0 else "", esc(l["url"]), esc(l["text"]))
                for i, l in enumerate(links)))
        cards.append('<article class="card">%s</article>' % "".join(parts))
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(plain)s | Learning Systems and Robotics Lab, TUM</title>
<style>%(css)s</style>
</head>
<body>
<header><div class="wrap">
 <a class="lab" href="%(home)s">Learning Systems and Robotics Lab<small>Technical University of Munich</small></a>
 <a class="back" href="%(home)s">&#8592; Back to the lab website</a>
</div></header>
<main class="wrap">
 <p class="kicker">%(date)s</p>
 <h1>%(title)s</h1>
 <div class="grid%(tall)s">
  %(cards)s
 </div>
</main>
<footer><div class="wrap"><span><a href="%(home)s">Learning Systems and Robotics Lab</a> &#183; Prof. Angela Schoellig &#183; Technical University of Munich</span>
 <nav><a href="https://www.ce.cit.tum.de/lsy/impressum/">Impressum</a><a href="https://www.ce.cit.tum.de/lsy/datenschutz/">Datenschutz</a></nav></div></footer>
</body>
</html>
""" % {"plain": esc(plain), "css": STANDALONE_CSS, "home": LAB_HOME, "date": esc(fmt_date(it["date"])),
       "title": title, "cards": "\n  ".join(cards),
       "tall": " tall" if it.get("images") == "tall" else ""}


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
    import os
    lab = lab_names(data.get("lab_authors") or [])
    for it in data.get("items") or []:
        if it.get("papers"):
            os.makedirs(STANDALONE_DIR, exist_ok=True)
            path = os.path.join(STANDALONE_DIR, "%s.html" % item_id(it))
            with open(path, "w", encoding="ascii", errors="xmlcharrefreplace") as f:
                f.write(standalone_page(it, lab))
            print("Wrote %s." % path)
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
