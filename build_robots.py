#!/usr/bin/env python3
"""Build robots.html (page fragment for the TUM CurlContent plugin) from robots.yaml.

    python build_robots.py              # writes robots.html
    python build_robots.py --preview    # also writes preview_robots.html

Serve the preview over http, not file:// (YouTube refuses to play without a referrer):
    python -m http.server 8000   ->   http://localhost:8000/preview_robots.html

Photos are shown whole (never cropped) in a 4:3 frame; the space around them is
filled with a blurred copy of the same photo, so every card has the same size.

Demo videos play inside the page: clicking the photo or a demo title opens the
player in the photo's place (Bootstrap tabs, which the TUM theme always loads).
TUM's CSP allows YouTube/LinkedIn/*.github.io frames, <video> from the TUM server
itself, and images from data: URIs.
"""
import argparse
import base64
import io
import os
import re
import sys

import yaml
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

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
# page shows them in an iframe, where the browser plays them natively.
FILE_VIDEO = re.compile(r"^https://[^/]+\.(github\.io|tum\.de)/.+\.(mp4|webm)$", re.I)
# Video files on the TUM server itself (/fileadmin/...) are same-origin, so the
# CSP lets the page play them in a plain <video> player.
TUM_VIDEO = re.compile(r"^/fileadmin/.+\.(mp4|webm)$", re.I)
# LinkedIn posts with a native video: the player is LinkedIn's official embed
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
def frame_photo(path, play=False):
    """Whole photo, centred in a 4:3 frame; empty space = blurred, darkened copy.
    With `play`, a play button is drawn in the middle (video posters)."""
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    bg = ImageOps.fit(img, (FRAME_W, FRAME_H), Image.LANCZOS)
    bg = ImageEnhance.Brightness(bg.filter(ImageFilter.GaussianBlur(28))).enhance(0.7)
    fg = ImageOps.contain(img, (FRAME_W, FRAME_H), Image.LANCZOS)
    bg.paste(fg, ((FRAME_W - fg.width) // 2, (FRAME_H - fg.height) // 2))
    if play:
        ov = Image.new("RGBA", bg.size)
        d = ImageDraw.Draw(ov)
        cx, cy, r = FRAME_W // 2, FRAME_H // 2, 50
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(0, 0, 0, 115), outline="white", width=4)
        d.polygon([(cx - 15, cy - 25), (cx + 27, cy), (cx - 15, cy + 25)], fill="white")
        bg = Image.alpha_composite(bg.convert("RGBA"), ov).convert("RGB")
    buf = io.BytesIO()
    bg.save(buf, "WEBP", quality=WEBP_QUALITY, method=6)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def overlay_uri(count, button=True):
    """Bottom label ("N demo videos"); with `button`, also a play button in the middle
    (left out over a moving loop, where it would hide the action)."""
    label = "Demo video" if count == 1 else "%d demo videos" % count
    cx, cy = FRAME_W // 2, FRAME_H // 2
    play = ('<circle cx="%d" cy="%d" r="50" fill="#000" fill-opacity=".45" stroke="#fff" stroke-width="4"/>'
            '<path d="M%d %d L%d %d L%d %d Z" fill="#fff"/>'
            % (cx, cy, cx - 15, cy - 25, cx + 27, cy, cx - 15, cy + 25)) if button else ""
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d">'
           '<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
           '<stop offset="0" stop-color="#000" stop-opacity="0"/>'
           '<stop offset="1" stop-color="#000" stop-opacity=".65"/></linearGradient></defs>'
           '<rect y="%d" width="%d" height="140" fill="url(#g)"/>%s'
           '<text x="30" y="%d" fill="#fff" font-family="Arial, Helvetica, sans-serif" '
           'font-size="30" font-weight="700">&#9654; %s</text></svg>'
           % (FRAME_W, FRAME_H, FRAME_H - 140, FRAME_W, play, FRAME_H - 30, label))
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode("ascii")


# ----------------------------------------------------------------------
# HTML
# ----------------------------------------------------------------------
def facade(target, label, thumb=None):
    """srcdoc for a player frame: a poster with a play button that only loads the
    real player (`target`) when clicked. Without it, Chrome loads every hidden frame
    with the page. Only style="" attributes: the TUM CSP blocks <style> blocks."""
    img = ('<img src="%s" alt="" style="position:absolute;top:0;left:0;width:100%%;height:100%%;'
           'object-fit:cover">' % thumb) if thumb else ""
    doc = ('<body style="margin:0;background:#111">'
           '<a href="%s" style="position:fixed;top:0;left:0;right:0;bottom:0;display:flex;'
           'flex-direction:column;align-items:center;justify-content:center;gap:12px;'
           'color:#fff;font:700 16px Arial,sans-serif;text-decoration:none">%s'
           '<span style="position:relative;width:68px;height:68px;border-radius:50%%;'
           'background:rgba(0,0,0,.55);border:3px solid #fff;display:flex;align-items:center;'
           'justify-content:center;font-size:28px">&#9654;</span>%s</a></body>'
           % (target, img, "" if thumb else '<span style="position:relative">%s</span>' % label))
    return esc(doc)


POSTER_DIR = "video_posters"   # <video file name>.jpg: still frame shown before playing


def poster_of(url, play=True):
    """data: URI of video_posters/<name>.jpg for a video file, or None."""
    path = os.path.join(POSTER_DIR, os.path.splitext(os.path.basename(url))[0] + ".jpg")
    return frame_photo(path, play) if os.path.exists(path) else None


def player(v, name, pid):
    """One demo's player: a tab pane directly inside the card's 4:3 frame (.ratio),
    so when shown it fills the frame and covers the photo; nothing below moves.
    Bootstrap tabs switch instantly (collapse would slide, and the theme pads it)."""
    title = "%s &#8211; %s" % (name, esc(v["title"]))
    attrs = 'id="%s" class="tab-pane bg-dark" title="%s"' % (pid, title)
    if v["kind"] == "tum":         # same-origin MP4: allowed in <video> by the CSP
        poster = poster_of(v["url"])
        return ('<video src="%s" %s%s controls preload="none" playsinline muted></video>'
                % (esc(v["url"]), attrs, ' poster="%s"' % poster if poster else ""))
    if v["kind"] == "youtube":
        vid = v["url"].rsplit("=", 1)[1]
        src = "https://www.youtube-nocookie.com/embed/%s?rel=0" % vid
        doc = facade(src + "&amp;autoplay=1", "", "https://i.ytimg.com/vi/%s/hqdefault.jpg" % vid)
    elif v["kind"] == "file":      # MP4 on *.github.io: only allowed inside a frame
        src = esc(v["url"])
        doc = facade(src, "Play video", poster_of(v["url"], play=False))   # facade adds its own button
    else:                          # LinkedIn post: LinkedIn's official embed
        src = esc(v["embed"])
        doc = facade(src, "Show the LinkedIn post")
    return ('<iframe src="%s" srcdoc="%s" %s allow="autoplay; encrypted-media; picture-in-picture; '
            'fullscreen" allowfullscreen></iframe>' % (src, doc, attrs))


def card(r):
    """4:3 frame with the photo (or its silent loop). With demos, the photo and the
    demo titles open a player that replaces the photo inside the same frame
    (Bootstrap tabs, which the TUM theme always loads; one demo at a time).
    The titles link to the video itself, in case the CMS ever drops the players."""
    name = esc(r["name"])
    vids = videos_of(r)
    key = slug(r["name"])
    photo = ('<img src="%s" alt="%s" width="%d" height="%d" class="d-block w-100">'
             % (frame_photo(r["photo"]), name, FRAME_W, FRAME_H) if r.get("photo") else "")
    # A loop plays silently over the photo (which stays underneath: it shows until
    # the clip starts, and if the CMS ever drops the <video>).
    loop = ('<video src="%s" autoplay muted loop playsinline disablepictureinpicture '
            'aria-hidden="true" class="position-absolute top-0 start-0 w-100"></video>'
            % esc(r["loop"]) if r.get("loop") else "")

    def toggle(target, href, inner, extra=""):
        return ('<a href="%s" data-bs-toggle="tab" data-bs-target="#%s" aria-controls="%s"%s>%s</a>'
                % (href, target, target, extra, inner))

    def pane(i):
        return "demo-%s-%s" % (key, i)

    if vids:
        overlay = ('<img src="%s" alt="" width="%d" height="%d" '
                   'class="position-absolute top-0 start-0 w-100">'
                   % (overlay_uri(len(vids), button=not loop), FRAME_W, FRAME_H))
        players = "".join(player(v, name, pane(i)) for i, v in enumerate(vids))
        # The photo is no pane, so it always shows underneath; "Close" shows the
        # empty pane, which hides the open player.
        media = ('<div class="ratio ratio-4x3 tab-content">%s<div class="tab-pane" id="%s"></div>%s</div>'
                 % (toggle(pane(0), esc(vids[0]["url"]), photo + loop + overlay,
                           ' title="Play the demo video" class="d-block"'), pane("x"), players))
    elif loop:
        media = '<div class="position-relative">%s%s</div>' % (photo, loop)
    else:
        media = photo

    body = ['<h3 class="h5 mt-3 mb-1">%s</h3>' % name]
    if r.get("text"):
        body.append('<p class="mb-1"><small>%s</small></p>' % rich_text(r["text"]))
    if vids:
        items = "".join('<li class="list-inline-item"><small>%s</small></li>'
                        % toggle(pane(i), esc(v["url"]), "&#9654; " + esc(v["title"]))
                        for i, v in enumerate(vids))
        items += ('<li class="list-inline-item"><small>%s</small></li>'
                  % toggle(pane("x"), "#", "&#10005; Close", ' title="Back to the photo"'))
        body.append('<ul class="list-inline mb-0">%s</ul>' % items)
    # role="tablist" lets Bootstrap's tab plugin treat the whole card as one group.
    return ('  <div class="col-12 col-md-6"%s>\n    %s\n    %s\n  </div>'
            % (' role="tablist"' if vids else "", media, "\n    ".join(body)))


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
        with open(PREVIEW_FILE, "w", encoding="utf-8") as f:
            f.write(tpl.replace("{{CONTENT}}", html.replace('href="/lsy/', 'href="%s/lsy/' % SITE)
                                .replace('href="/fileadmin/', 'href="%s/fileadmin/' % SITE)
                                .replace('src="/fileadmin/w00cgn/lsy/videos/loop_', 'src="robot_loops/loop_')
                                .replace('src="/fileadmin/', 'src="%s/fileadmin/' % SITE)))
        print("Wrote %s." % PREVIEW_FILE)


if __name__ == "__main__":
    main()
