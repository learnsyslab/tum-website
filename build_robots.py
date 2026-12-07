#!/usr/bin/env python3
"""Build robots.html (page fragment for the TUM CurlContent plugin) from robots.yaml.

    python build_robots.py              # writes robots.html
    python build_robots.py --preview    # also writes preview_robots.html

Serve the preview over http, not file:// (YouTube refuses to play without a referrer):
    python -m http.server 8000   ->   http://localhost:8000/preview_robots.html

Photos are shown whole (never cropped) in a 4:3 frame; the space around them is
filled with a blurred copy of the same photo, so every card has the same size.

Demo videos open in the TUM theme's own Fancybox lightbox: it is bound to every
[data-fancybox] link on the page, plays YouTube via youtube-nocookie and stops the
video on close. Each robot's demos form one gallery (arrows step through them);
the photo is a trigger for that gallery. Without Fancybox on the page, the links
simply open YouTube. TUM's CSP allows YouTube frames and images from data: URIs.
"""
import argparse
import base64
import io
import re
import sys

import yaml
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from build_team import esc, link, slug, SITE

INPUT_FILE = "robots.yaml"
OUTPUT_FILE = "robots.html"
PREVIEW_TEMPLATE = "preview_template.html"
PREVIEW_FILE = "preview_robots.html"

FRAME_W, FRAME_H = 800, 600       # 4:3 card image
WEBP_QUALITY = 78


def rich_text(text):
    out, pos = [], 0
    for m in re.finditer(r"\[([^\]]+)\]\(([^)\s]+)\)", text):
        out.append(esc(text[pos:m.start()]))
        out.append(link(m.group(2), esc(m.group(1))))
        pos = m.end()
    out.append(esc(text[pos:]))
    return "".join(out)


def youtube_url(url):
    m = re.search(r"(?:youtu\.be/|[?&]v=|/embed/|/shorts/)([0-9A-Za-z_-]{11})", url or "")
    if not m:
        sys.exit("ERROR: not a YouTube link: %s" % url)
    return "https://www.youtube.com/watch?v=%s" % m.group(1)


# Video files (e.g. on a project page) must be on a host the TUM CSP allows in
# frames (*.github.io, *.tum.de, ...): <video> from other hosts is blocked, so the
# lightbox opens them as an iframe, where the browser plays them natively.
FILE_VIDEO = re.compile(r"^https://[^/]+\.(github\.io|tum\.de)/.+\.(mp4|webm)$", re.I)
# Video files on the TUM server itself (/fileadmin/...) are same-origin, so the
# CSP lets the lightbox play them in its own <video> player (Fancybox "html5video").
TUM_VIDEO = re.compile(r"^/fileadmin/.+\.(mp4|webm)$", re.I)
# LinkedIn posts with a native video: the lightbox shows LinkedIn's official embed
# (www.linkedin.com is allowed in frames by the TUM CSP); the plain link opens the post.
LINKEDIN_POST = re.compile(r"^https://(?:[a-z]+\.)?linkedin\.com/posts/[^?#]*?(activity|ugcPost)-(\d+)", re.I)


def videos_of(r):
    """`videos:` list (each a link or {url, title}); a single `video:` also works."""
    raw = r.get("videos") or ([r["video"]] if r.get("video") else [])
    out = []
    for n, v in enumerate(raw, 1):
        if isinstance(v, str):
            v = {"url": v}
        url = v["url"].strip()
        li = LINKEDIN_POST.match(url)
        if li:
            kind, url = "linkedin", url.split("?")[0]
            embed = "https://www.linkedin.com/embed/feed/update/urn:li:%s:%s" % (li.group(1), li.group(2))
        elif TUM_VIDEO.match(url):
            kind = "tum"
        elif FILE_VIDEO.match(url):
            kind = "file"
        else:
            url, kind = youtube_url(url), "youtube"
        item = {"url": url, "kind": kind, "title": v.get("title") or "Demo %d" % n}
        if kind == "linkedin":
            item["embed"] = embed
        out.append(item)
    return out


# ----------------------------------------------------------------------
# Images
# ----------------------------------------------------------------------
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


def overlay_uri(count):
    label = "Demo video" if count == 1 else "%d demo videos" % count
    cx, cy = FRAME_W // 2, FRAME_H // 2
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d">'
        '<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#000" stop-opacity="0"/>'
        '<stop offset="1" stop-color="#000" stop-opacity=".65"/></linearGradient></defs>'
        '<rect y="%d" width="%d" height="140" fill="url(#g)"/>'
        '<circle cx="%d" cy="%d" r="50" fill="#000" fill-opacity=".45" stroke="#fff" stroke-width="4"/>'
        '<path d="M%d %d L%d %d L%d %d Z" fill="#fff"/>'
        '<text x="30" y="%d" fill="#fff" font-family="Arial, Helvetica, sans-serif" '
        'font-size="30" font-weight="700">&#9654; %s</text></svg>'
        % (FRAME_W, FRAME_H, FRAME_H - 140, FRAME_W, cx, cy,
           cx - 15, cy - 25, cx + 27, cy, cx - 15, cy + 25, FRAME_H - 30, label))
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode("ascii")


# ----------------------------------------------------------------------
# HTML
# ----------------------------------------------------------------------
def card(r):
    name = esc(r["name"])
    vids = videos_of(r)
    group = "demos-" + slug(r["name"])
    photo = ('<img src="%s" alt="%s" width="%d" height="%d" class="d-block">'
             % (frame_photo(r["photo"]), name, FRAME_W, FRAME_H) if r.get("photo") else "")
    if vids:
        overlay = ('<img src="%s" alt="" width="%d" height="%d" '
                   'class="position-absolute top-0 start-0 w-100">'
                   % (overlay_uri(len(vids)), FRAME_W, FRAME_H))
        # The photo opens the robot's gallery at the first demo; plain link otherwise.
        media = link(vids[0]["url"], photo + overlay,
                     ' data-fancybox-trigger="%s" data-fancybox-index="0" '
                     'title="Watch the demo video%s" class="d-block position-relative"'
                     % (group, "s" if len(vids) > 1 else ""))
    else:
        media = photo

    body = ['<h3 class="h5 mt-3 mb-1">%s</h3>' % name]
    if r.get("text"):
        body.append('<p class="mb-1"><small>%s</small></p>' % rich_text(r["text"]))
    if vids:
        items = "".join(
            '<li class="list-inline-item"><small>%s</small></li>'
            % link(v["url"], "&#9654; " + esc(v["title"]),
                   ' data-fancybox="%s"%s data-caption="%s &#8211; %s"'
                   % (group, {"file": ' data-type="iframe" data-preload="false"',
                              "tum": ' data-type="html5video"',
                              "linkedin": ' data-type="iframe" data-src="%s" data-width="560" '
                                          'data-height="720"' % v.get("embed", ""),
                              }.get(v["kind"], ""),
                      name, esc(v["title"])))
            for v in vids)
        body.append('<ul class="list-inline mb-0">%s</ul>' % items)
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
    print("Wrote %s: %d robots, %d demo videos, %d KB."
          % (OUTPUT_FILE, len(robots), sum(len(videos_of(r)) for r in robots), len(html) // 1024))
    if args.preview:
        with open(PREVIEW_TEMPLATE, encoding="utf-8") as f:
            tpl = f.read()
        # Mirror the TUM policy for images, frames and media.
        tpl = re.sub(r'<meta http-equiv="Content-Security-Policy" content="[^"]*">',
                     '<meta http-equiv="Content-Security-Policy" content="img-src data: '
                     'https://*.tum.de https://*.ytimg.com; frame-src https://*.youtube-nocookie.com '
                     'https://*.youtube.com https://*.github.io https://www.linkedin.com; media-src \'self\' https://*.tum.de">', tpl)
        tpl = tpl.replace('<h1 class="mb-4">Team</h1>', '<h1 class="mb-4">Robots</h1>')
        # The TUM page loads Fancybox 5.0.36 and binds it to [data-fancybox]; do the same.
        tpl = tpl.replace("</body>",
            '<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@fancyapps/ui@5.0.36/dist/fancybox/fancybox.css">\n'
            '<script src="https://cdn.jsdelivr.net/npm/@fancyapps/ui@5.0.36/dist/fancybox/fancybox.umd.js"></script>\n'
            '<script>Fancybox.bind("[data-fancybox]", {});</script>\n</body>')
        with open(PREVIEW_FILE, "w", encoding="utf-8") as f:
            f.write(tpl.replace("{{CONTENT}}", html.replace('href="/lsy/', 'href="%s/lsy/' % SITE)
                                .replace('href="/fileadmin/', 'href="%s/fileadmin/' % SITE)))
        print("Wrote %s." % PREVIEW_FILE)


if __name__ == "__main__":
    main()
