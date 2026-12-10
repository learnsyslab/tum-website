#!/usr/bin/env python3
"""Build home/highlights.html (Home page "Highlights" section) from home/highlights.yaml.

    python build_highlights.py              # writes home/highlights.html
    python build_highlights.py --preview    # also writes preview_highlights.html
"""
import argparse
import base64
import datetime
import io
import re

import yaml
from PIL import Image, ImageDraw, ImageOps

from build_team import esc, link, SITE
from build_robots import CARD_BG, CORNER, rich_text, tile_corners

INPUT_FILE = "home/highlights.yaml"
OUTPUT_FILE = "home/highlights.html"
PREVIEW_TEMPLATE = "preview_template.html"
PREVIEW_FILE = "preview_highlights.html"
SHOWN = 3
FRAME_W, FRAME_H = 960, 540       # 16:9


def frame_photo(path):
    """Photo cropped to 16:9, with rounded corners painted in the card colour
    (the TUM CMS strips CSS, so no border-radius)."""
    img = ImageOps.fit(ImageOps.exif_transpose(Image.open(path)).convert("RGB"),
                       (FRAME_W, FRAME_H), Image.LANCZOS)
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, FRAME_W - 1, FRAME_H - 1), radius=CORNER, fill=255)
    img = Image.composite(img, Image.new("RGB", img.size, CARD_BG), mask)
    buf = io.BytesIO()
    img.save(buf, "WEBP", quality=80, method=6)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def item(h):
    date = h["date"] if isinstance(h["date"], datetime.date) else datetime.date.fromisoformat(str(h["date"]))
    links = h.get("links") or []
    img = ('<img src="%s" alt="%s" width="%d" height="%d" class="d-block w-100">'
           % (frame_photo(h["photo"]), esc(h["title"]), FRAME_W, FRAME_H))
    if links:
        img = link(links[0]["url"], img)
    kicker = esc("%s · %s" % (h.get("kicker", "News"), date.strftime("%B %Y")))
    body = ['<p class="mb-1"><small><strong>%s</strong></small></p>' % kicker.upper(),
            '<h3 class="h4 mt-0 mb-2">%s</h3>' % esc(h["title"])]
    if h.get("text"):
        body.append('<p class="mb-2">%s</p>' % rich_text(h["text"]))
    if links:
        # Buttons: the theme squares off every .btn, but its nav pills keep rounded
        # corners. The first is filled (active), the rest outlined.
        body.append('<div class="nav nav-pills mt-3">%s</div>' % "".join(
            link(l["url"], "%s &#8594;" % esc(l["text"]),
                 ' class="nav-link border border-primary me-2 mb-2 %s"' % ("active" if i == 0 else "link-primary"))
            for i, l in enumerate(links)))
    return ('  <div class="c-card c-card--box position-relative mb-4">\n'
            '   <div class="row g-4 align-items-center">\n'
            '    <div class="col-12 col-md-5">%s</div>\n'
            '    <div class="col-12 col-md-7">\n     %s\n    </div>\n'
            '   </div>\n   %s\n  </div>' % (img, "\n     ".join(body), tile_corners()))


def build(data):
    items = sorted(data.get("highlights", []), key=lambda h: str(h["date"]), reverse=True)[:SHOWN]
    return ('<div class="lsy-highlights">\n<h2 class="h3 mb-3">Highlights</h2>\n%s\n</div>\n'
            % "\n".join(item(h) for h in items))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    args = ap.parse_args()
    with open(INPUT_FILE, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    html = build(data)
    with open(OUTPUT_FILE, "w", encoding="ascii", errors="xmlcharrefreplace") as f:
        f.write(html)
    print("Wrote %s: %d KB." % (OUTPUT_FILE, len(html) // 1024))
    if args.preview:
        with open(PREVIEW_TEMPLATE, encoding="utf-8") as f:
            tpl = f.read()
        tpl = tpl.replace('<h1 class="mb-4">Team</h1>', '')
        with open(PREVIEW_FILE, "w", encoding="utf-8") as f:
            f.write(tpl.replace("{{CONTENT}}", html.replace('href="/lsy/', 'href="%s/lsy/' % SITE)))
        print("Wrote %s." % PREVIEW_FILE)


if __name__ == "__main__":
    main()
