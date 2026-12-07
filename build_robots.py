#!/usr/bin/env python3
"""Build robots.html (page fragment for the TUM CurlContent plugin) from robots.yaml.

    python build_robots.py              # writes robots.html
    python build_robots.py --preview    # also writes preview_robots.html

Serve the preview over http, not file://:
    python -m http.server 8000   ->   http://localhost:8000/preview_robots.html

Photos are shown whole (never cropped) in a 4:3 frame; the space around them is
filled with a blurred copy of the same photo, so every card has the same size.
A robot with a `loop:` gets a short clip playing over its photo, as an animated
WebP image on the TUM server (/fileadmin/...): the TUM CMS deletes <video> tags from
CurlContent, but keeps <img>. The photo stays underneath and shows until it loads.
"""
import argparse
import base64
import io
import re

import yaml
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from build_team import esc, link, SITE

INPUT_FILE = "robots.yaml"
OUTPUT_FILE = "robots.html"
PREVIEW_TEMPLATE = "preview_template.html"
PREVIEW_FILE = "preview_robots.html"

FRAME_W, FRAME_H = 800, 600       # 4:3 card image
WEBP_QUALITY = 78
TUM_LOOP = re.compile(r"^/fileadmin/.+\.webp$", re.I)
CARD_BG = "#f0f5fa"               # background of the theme's .c-card--box
TUM_BLUE = "#3070b3"
CORNER = 18                       # rounded-corner radius, in frame pixels
SEAM = 8                          # bottom rows painted in the card colour (frame pixels); the
                                  # loops have the same 1.25 % strip (drawbox, see README)


def rich_text(text):
    out, pos = [], 0
    for m in re.finditer(r"\[([^\]]+)\]\(([^)\s]+)\)", text):
        out.append(esc(text[pos:m.start()]))
        out.append(link(m.group(2), esc(m.group(1))))
        pos = m.end()
    out.append(esc(text[pos:]))
    return "".join(out)


def frame_photo(path):
    """Whole photo, centred in a 4:3 frame; empty space = blurred, darkened copy."""
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    bg = ImageOps.fit(img, (FRAME_W, FRAME_H), Image.LANCZOS)
    bg = ImageEnhance.Brightness(bg.filter(ImageFilter.GaussianBlur(28))).enhance(0.7)
    fg = ImageOps.contain(img, (FRAME_W, FRAME_H), Image.LANCZOS)
    bg.paste(fg, ((FRAME_W - fg.width) // 2, (FRAME_H - fg.height) // 2))
    # Same rounded corners and bottom seam as the overlay, baked in: the overlay can
    # render a pixel short of the photo, and a sliver of the photo would show.
    mask = Image.new("L", bg.size, 0)
    d = ImageDraw.Draw(mask)
    d.rounded_rectangle((0, 0, FRAME_W - 1, FRAME_H - 1 - SEAM), radius=CORNER, fill=255)
    bg = Image.composite(bg, Image.new("RGB", bg.size, CARD_BG), mask)
    buf = io.BytesIO()
    bg.save(buf, "WEBP", quality=WEBP_QUALITY, method=6)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def frame_overlay(tag):
    """Transparent SVG laid over the photo/loop: rounded corners (painted in the card
    colour, as the TUM CMS strips CSS) and, with `tag`, a label in the top-left."""
    w, h, c = FRAME_W, FRAME_H, CORNER
    # One path per corner: square minus quarter circle.
    corners = (
        '<path d="M0 0H{c}A{c} {c} 0 0 0 0 {c}Z" fill="{bg}"/>'
        '<path d="M{w} 0V{c}A{c} {c} 0 0 0 {wc} 0Z" fill="{bg}"/>'
        '<path d="M0 {h}V{hc}A{c} {c} 0 0 0 {c} {h}Z" fill="{bg}"/>'
        '<path d="M{w} {h}H{wc}A{c} {c} 0 0 0 {w} {hc}Z" fill="{bg}"/>'
        # The clip can end a pixel above the photo's edge: cover that seam.
        '<rect y="{hs}" width="{w}" height="{s}" fill="{bg}"/>'
    ).format(c=c, w=w, h=h - SEAM, wc=w - c, hc=h - SEAM - c, hs=h - SEAM, s=SEAM, bg=CARD_BG)
    label = ""
    if tag:
        text = esc(tag.upper())
        tw = int(len(tag) * 15.5) + 40
        label = ('<rect x="24" y="24" width="%d" height="44" rx="22" fill="%s"/>'
                 '<text x="%d" y="54" text-anchor="middle" fill="#fff" font-family="Arial, Helvetica, '
                 'sans-serif" font-size="21" font-weight="700" letter-spacing="1.5">%s</text>'
                 % (tw, TUM_BLUE, 24 + tw // 2, text))
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d">%s%s</svg>'
           % (w, h, corners, label))
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode("ascii")


TILE_R = 12                       # rounded-corner radius of the tile, in CSS pixels
PAGE_BG = "#fff"


def tile_corners():
    """Four small images that round the tile's corners: each paints the page colour
    outside a quarter circle (the TUM CMS strips CSS, so no border-radius)."""
    r = TILE_R
    paths = {  # corner -> (classes, path of the area outside the arc)
        "tl": ("top-0 start-0", "M0 0H{r}A{r} {r} 0 0 0 0 {r}Z"),
        "tr": ("top-0 end-0", "M{r} 0V{r}A{r} {r} 0 0 0 0 0Z"),
        "bl": ("bottom-0 start-0", "M0 {r}V0A{r} {r} 0 0 0 {r} {r}Z"),
        "br": ("bottom-0 end-0", "M{r} {r}H0A{r} {r} 0 0 0 {r} 0Z"),
    }
    out = []
    for cls, d in paths.values():
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {r} {r}"><path d="%s" fill="%s"/></svg>'
               % (d, PAGE_BG)).format(r=r)
        uri = "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode("ascii")
        out.append('<img src="%s" alt="" width="%d" height="%d" class="position-absolute %s">'
                   % (uri, r, r, cls))
    return "".join(out)


CORNERS = None


def card(r):
    name = esc(r["name"])
    media = ('<img src="%s" alt="%s" width="%d" height="%d" class="d-block w-100">'
             % (frame_photo(r["photo"]), name, FRAME_W, FRAME_H) if r.get("photo") else "")
    if r.get("loop"):
        if not TUM_LOOP.match(r["loop"]):
            raise SystemExit("ERROR: loop must be a /fileadmin/... .webp on the TUM site: %s" % r["loop"])
        media = ('<div class="position-relative">%s<img src="%s" alt="" width="%d" height="%d" '
                 'loading="lazy" class="position-absolute top-0 start-0 w-100"></div>'
                 % (media, esc(r["loop"]), FRAME_W, FRAME_H))
    overlay = ('<img src="%s" alt="" width="%d" height="%d" class="position-absolute top-0 start-0 w-100">'
               % (frame_overlay(r.get("tag")), FRAME_W, FRAME_H))
    if not media.startswith('<div class="position-relative">'):
        media = '<div class="position-relative">%s</div>' % media
    media = media[:-len("</div>")] + overlay + "</div>"
    body = ['<h3 class="h5 mt-3 mb-1">%s</h3>' % name]
    if r.get("text"):
        body.append('<p class="mb-0"><small>%s</small></p>' % rich_text(r["text"]))
    # The column stretches to the row's height (flex); the box inside fills it, so
    # boxes in one row are equally tall.
    global CORNERS
    CORNERS = CORNERS or tile_corners()
    return ('  <div class="col-12 col-md-6 d-flex">\n   <div class="c-card c-card--box position-relative">\n'
            '    %s\n    %s\n    %s\n   </div>\n  </div>' % (media, "\n    ".join(body), CORNERS))


def build(data):
    # robots-loops-img: marker class, to see on the live page which build TUM fetched.
    return ('<div class="row g-4 mb-4 robots-loops-img">\n%s\n</div>\n'
            % "\n".join(card(r) for r in data.get("robots", [])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    args = ap.parse_args()
    with open(INPUT_FILE, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    html = build(data)
    with open(OUTPUT_FILE, "w", encoding="ascii") as f:
        f.write(html)
    robots = data.get("robots", [])
    print("Wrote %s: %d robots, %d loops, %d KB."
          % (OUTPUT_FILE, len(robots), sum(1 for r in robots if r.get("loop")), len(html) // 1024))
    if args.preview:
        with open(PREVIEW_TEMPLATE, encoding="utf-8") as f:
            tpl = f.read()
        # Mirror the TUM policy for images.
        tpl = re.sub(r'<meta http-equiv="Content-Security-Policy" content="[^"]*">',
                     '<meta http-equiv="Content-Security-Policy" content="img-src data: '
                     '\'self\' https://*.tum.de">', tpl)
        tpl = tpl.replace('<h1 class="mb-4">Team</h1>', '<h1 class="mb-4">Robots</h1>')
        with open(PREVIEW_FILE, "w", encoding="utf-8") as f:
            # Loops not uploaded yet play from the local robot_loops/ folder.
            f.write(tpl.replace("{{CONTENT}}", html.replace('href="/lsy/', 'href="%s/lsy/' % SITE)
                                .replace('src="/fileadmin/w00cgn/lsy/videos/loop_', 'src="robot_loops/loop_')))
        print("Wrote %s." % PREVIEW_FILE)


if __name__ == "__main__":
    main()
