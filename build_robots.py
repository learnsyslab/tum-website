#!/usr/bin/env python3
"""Build robots.html (page fragment for the TUM CurlContent plugin) from robots.yaml.

    python build_robots.py              # writes robots.html
    python build_robots.py --preview    # also writes preview_robots.html

Serve the preview over http, not file://:
    python -m http.server 8000   ->   http://localhost:8000/preview_robots.html

Photos are shown whole (never cropped) in a 4:3 frame; the space around them is
filled with a blurred copy of the same photo, so every card has the same size.
A robot with a `loop:` gets a silent clip playing over its photo. The clip comes
from the TUM server itself (/fileadmin/...), which the TUM CSP allows in <video>.
The photo stays underneath: it shows until the clip starts, and if it never does.
"""
import argparse
import base64
import io
import re

import yaml
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from build_team import esc, link, SITE

INPUT_FILE = "robots.yaml"
OUTPUT_FILE = "robots.html"
PREVIEW_TEMPLATE = "preview_template.html"
PREVIEW_FILE = "preview_robots.html"

FRAME_W, FRAME_H = 800, 600       # 4:3 card image
WEBP_QUALITY = 78
TUM_VIDEO = re.compile(r"^/fileadmin/.+\.(mp4|webm)$", re.I)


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
    buf = io.BytesIO()
    bg.save(buf, "WEBP", quality=WEBP_QUALITY, method=6)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def card(r):
    name = esc(r["name"])
    media = ('<img src="%s" alt="%s" width="%d" height="%d" class="d-block w-100">'
             % (frame_photo(r["photo"]), name, FRAME_W, FRAME_H) if r.get("photo") else "")
    if r.get("loop"):
        if not TUM_VIDEO.match(r["loop"]):
            raise SystemExit("ERROR: loop must be a /fileadmin/... .mp4 on the TUM site: %s" % r["loop"])
        media = ('<div class="position-relative">%s<video src="%s" autoplay muted loop playsinline '
                 'disablepictureinpicture aria-hidden="true" class="position-absolute top-0 start-0 w-100">'
                 '</video></div>' % (media, esc(r["loop"])))
    body = ['<h3 class="h5 mt-3 mb-1">%s</h3>' % name]
    if r.get("text"):
        body.append('<p class="mb-0"><small>%s</small></p>' % rich_text(r["text"]))
    return ('  <div class="col-12 col-md-6">\n    %s\n    %s\n  </div>'
            % (media, "\n    ".join(body)))


def build(data):
    return ('<div class="row g-4 mb-4">\n%s\n</div>\n'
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
        # Mirror the TUM policy for images and media.
        tpl = re.sub(r'<meta http-equiv="Content-Security-Policy" content="[^"]*">',
                     '<meta http-equiv="Content-Security-Policy" content="img-src data: '
                     'https://*.tum.de; media-src \'self\' https://*.tum.de">', tpl)
        tpl = tpl.replace('<h1 class="mb-4">Team</h1>', '<h1 class="mb-4">Robots</h1>')
        with open(PREVIEW_FILE, "w", encoding="utf-8") as f:
            # Loops not uploaded yet play from the local robot_loops/ folder.
            f.write(tpl.replace("{{CONTENT}}", html.replace('href="/lsy/', 'href="%s/lsy/' % SITE)
                                .replace('src="/fileadmin/w00cgn/lsy/videos/loop_', 'src="robot_loops/loop_')))
        print("Wrote %s." % PREVIEW_FILE)


if __name__ == "__main__":
    main()
