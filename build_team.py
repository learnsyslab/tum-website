#!/usr/bin/env python3
"""Build team.html (a page fragment for the TUM CurlContent plugin) from members.yaml.

    pip install pyyaml pillow
    python build_team.py              # writes team.html and img/*.png
    python build_team.py --preview    # also writes preview.html (mock TUM page)

Photos: each member's `photo:` is a file in photos/. The build crops it to a
circle (WebP with transparent corners), because the TUM theme has no CSS for
round or cropped images, and embeds it in team.html as a data: URI, because the
site's Content-Security-Policy only allows images from *.tum.de and data:.
People without a photo get an initials placeholder.

CMS constraints (learned on the publications page and the first team test):
- The cleaner strips <style>, <script>, style="" and <hr>; class attributes stay.
- The theme ships a reduced Bootstrap 5: no rounded-*, object-fit-*, gap-*.
- The theme's icon font (tum-icons) has 22 icons only: ti-link-ext, ti-link-mail,
  ti-plus-circle, ti-dash-circle, ... but no world / school / brand icons.
"""
import argparse
import base64
import io
import os
import re
import sys
import unicodedata
from html import escape

import yaml
from PIL import Image, ImageDraw, ImageFont

# ----------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------
INPUT_FILE = "members.yaml"
OUTPUT_FILE = "team.html"
PREVIEW_TEMPLATE = "preview_template.html"
PREVIEW_FILE = "preview.html"
WEBP_QUALITY = 82
SITE = "https://www.ce.cit.tum.de"          # for /lsy/... links in the local preview

PHOTO_SIZE = 120                  # member photos, CSS px
PROF_PHOTO_SIZE = 200
PLACEHOLDER_BG = (218, 227, 238)  # light TUM-ish blue
PLACEHOLDER_FG = (48, 112, 179)   # TUM link blue #3070b3

# "text": plain email as "name [at] tum.de". "mailto": clickable. "none": hidden.
EMAIL_STYLE = "text"
ALUMNI_START_OPEN = False

# "icons": small SVG icons (Tabler, MIT, in icons/), embedded as data: URIs because
# the theme's icon font has no website/scholar/brand icons. "text": "Website | Scholar".
LINK_STYLE = "icons"
ICON_SIZE = 20
ICON_COLOR = "#3070b3"            # TUM link blue
LINKS = [  # (yaml key, label, icon file in icons/)
    ("website", "Website", "world.svg"),
    ("scholar", "Google Scholar", "school.svg"),
    ("github", "GitHub", "brand-github.svg"),
    ("linkedin", "LinkedIn", "brand-linkedin.svg"),
]

# Same collapse pattern as the publications page.
CLS_COLLAPSE_WRAP = "accordion mb-3"
CLS_TOGGLE = "btn w-100 text-start link-primary"
CLS_INNER = "c-card--box"
CLS_ITEM = "border-start ps-3 mb-3"

ALLOWED_TAGS = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "ol", "ul", "li", "button",
                "div", "section", "br", "strong", "em", "small", "b", "i",
                "a", "span", "img"}


# ----------------------------------------------------------------------
def esc(text):
    """HTML-escape and emit every non-ASCII character as &#nnn;."""
    text = escape(str(text), quote=True)
    return "".join(c if ord(c) < 128 else "&#%d;" % ord(c) for c in text)


def slug(text):
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return re.sub(r"[^0-9a-z]+", "-", text.lower()).strip("-")


# ----------------------------------------------------------------------
# Round photos
# ----------------------------------------------------------------------
def circle_mask(side):
    """Anti-aliased circle: draw 4x larger, then downsample."""
    big = Image.new("L", (side * 4, side * 4), 0)
    ImageDraw.Draw(big).ellipse((0, 0, side * 4 - 1, side * 4 - 1), fill=255)
    return big.resize((side, side), Image.LANCZOS)


def load_font(px):
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                 "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(path):
            return ImageFont.truetype(path, px)
    return ImageFont.load_default()


def placeholder(name, side):
    img = Image.new("RGB", (side, side), PLACEHOLDER_BG)
    initials = "".join(w[0] for w in name.split()[:1] + name.split()[-1:]).upper()
    draw = ImageDraw.Draw(img)
    font = load_font(int(side * 0.36))
    box = draw.textbbox((0, 0), initials, font=font)
    draw.text(((side - (box[2] - box[0])) / 2 - box[0], (side - (box[3] - box[1])) / 2 - box[1]),
              initials, font=font, fill=PLACEHOLDER_FG)
    return img


def round_photo(person, size):
    """Return the person's photo cropped to a circle, as RGBA."""
    target = 2 * size                       # 2x for sharp photos on high-DPI screens
    src = person.get("photo")
    if src:
        if not os.path.exists(src):
            sys.exit("ERROR: photo for %s not found: %s" % (person["name"], src))
        img = Image.open(src).convert("RGB")
        w, h = img.size
        side = min(w, h)
        # centre crop, nudged up a little so faces are not cut off
        top = max(0, min(h - side, int((h - side) * 0.35)))
        img = img.crop(((w - side) // 2, top, (w - side) // 2 + side, top + side))
        img = img.resize((min(target, side),) * 2, Image.LANCZOS)
    else:
        img = placeholder(person["name"], target)
    out = img.convert("RGBA")
    out.putalpha(circle_mask(out.size[0]))
    return out


def photo_tag(person, size, extra_cls):
    buf = io.BytesIO()
    round_photo(person, size).save(buf, "WEBP", quality=WEBP_QUALITY, method=6)
    data = base64.b64encode(buf.getvalue()).decode("ascii")
    return ('<img src="data:image/webp;base64,%s" alt="%s" width="%d" height="%d" class="flex-shrink-0 %s">'
            % (data, esc(person["name"]), size, size, extra_cls))


# ----------------------------------------------------------------------
# HTML
# ----------------------------------------------------------------------
def link(url, text, attrs=""):
    """<a> to url, or plain text if the URL is not https (the CMS deletes http:// links)."""
    if not url:
        return text
    if not str(url).startswith(("https://", "/")):
        print("WARNING: not an https:// link, shown as plain text: %s" % url)
        return text
    return '<a href="%s"%s>%s</a>' % (esc(url), attrs, text)


def email_html(addr):
    if not addr or EMAIL_STYLE == "none":
        return ""
    if EMAIL_STYLE == "mailto":
        return '<a href="mailto:%s">%s</a>' % (esc(addr), esc(addr))
    user, _, domain = addr.partition("@")
    return "%s [at] %s" % (esc(user), esc(domain))


_ICON_CACHE = {}


def icon_uri(filename):
    if filename not in _ICON_CACHE:
        with open(os.path.join("icons", filename), encoding="utf-8") as f:
            svg = f.read()
        svg = re.sub(r'\s*class="[^"]*"', "", svg).replace("currentColor", ICON_COLOR)
        svg = re.sub(r"\s+", " ", svg).strip()
        _ICON_CACHE[filename] = ("data:image/svg+xml;base64,"
                                 + base64.b64encode(svg.encode()).decode("ascii"))
    return _ICON_CACHE[filename]


def links_html(m):
    found = [(m[k], label, icon) for k, label, icon in LINKS if m.get(k)]
    if LINK_STYLE == "text":
        return " | ".join(link(u, label.split()[-1]) for u, label, _ in found)
    return " ".join(icon_link(u, label, icon) for u, label, icon in found)


def icon_link(url, label, icon, size=ICON_SIZE):
    return link(url, '<img src="%s" alt="%s" width="%d" height="%d">'
                % (icon_uri(icon), label, size, size),
                ' title="%s" aria-label="%s" class="me-2"' % (label, label))


def member_card(m):
    # The TUM layout puts the left menu and the right sidebar beside the content
    # from md to xl (768-1399 px, e.g. tablets), leaving it only ~390-700 px wide.
    # There the photo sits above the text; on phones and on wide screens beside it.
    lines = ['<h3 class="h5 mb-1">%s</h3>' % esc(m["name"])]
    for key in ("role", "note"):
        if m.get(key):
            lines.append('<p class="mb-1"><small>%s</small></p>' % esc(m[key]))
    if email_html(m.get("email")):
        lines.append('<p class="mb-1"><small>%s</small></p>' % email_html(m.get("email")))
    if links_html(m):
        lines.append('<p class="mb-0"><small>%s</small></p>' % links_html(m))
    return ('  <div class="col-12 col-sm-6 col-lg-4">\n'
            '    <div class="d-flex flex-md-column flex-xxl-row align-items-start">\n'
            '      %s\n      <div>\n        %s\n      </div>\n'
            '    </div>\n  </div>'
            % (photo_tag(m, PHOTO_SIZE, "me-3 me-md-0 mb-md-2 me-xxl-3 mb-xxl-0"),
               "\n        ".join(lines)))


def professor_block(p):
    more = p.get("more")
    body = ['<h3 class="mb-1">%s</h3>' % link(more, esc(p["name"]))]
    if p.get("role"):
        body.append('<p class="mb-2">%s</p>' % esc(p["role"]))
    if p.get("quote"):
        body.append('<p class="mb-2"><em>&#8220;%s&#8221;</em></p>' % esc(p["quote"].strip()))
    # Name, photo and an arrow icon all link to the profile page (no "Read more" text).
    icons = links_html(p)
    if more:
        icons = (icons + " " if icons else "") + icon_link(
            more, "Full profile", "circle-arrow-right.svg", 28)
    if icons:
        body.append('<p class="mb-0">%s</p>' % icons)
    # Spacing/no-shrink classes go on the outer element (the flex item): on the
    # <a> when the photo is a link, otherwise on the <img> itself.
    spacing = "flex-shrink-0 mb-3 mb-sm-0 me-sm-4 mb-md-3 me-md-0 mb-lg-0 me-lg-4"
    if more:
        prof_photo = link(more, photo_tag(p, PROF_PHOTO_SIZE, "d-block"),
                          ' class="%s" title="Full profile"' % spacing)
    else:
        prof_photo = photo_tag(p, PROF_PHOTO_SIZE, spacing)
    return ('<h2>Professor</h2>\n'
            '<div class="d-flex flex-column flex-sm-row flex-md-column flex-lg-row '
            'align-items-sm-center align-items-md-start align-items-lg-center mb-5">\n'
            '  %s\n  <div>\n    %s\n  </div>\n</div>'
            % (prof_photo, "\n    ".join(body)))


def alumni_entry(e):
    name = link(e.get("url"), esc(e["name"]))
    text = name
    if e.get("year"):
        text += ", %s" % esc(e["year"])
    if e.get("topic"):
        text += ", &#8220;%s.&#8221;" % esc(str(e["topic"]).rstrip("."))
    co = e.get("coadvisor")
    if co:
        co_name = link(co.get("url"), esc(co["name"]))
        text += " Coadvised with %s." % co_name
    return '<li class="%s">%s</li>' % (CLS_ITEM, text)


def collapse_section(key, label, count, body, first):
    sid = "team-sec-" + key
    return ('  <h3 class="%s">\n'
            '    <button type="button" class="%s%s" data-bs-toggle="collapse" '
            'data-bs-target="#%s" aria-expanded="%s" aria-controls="%s"><strong>%s</strong> '
            '<small class="ms-1">(%d)</small>'
            '<span class="ti ti-plus-circle"></span><span class="ti ti-dash-circle"></span>'
            '</button>\n  </h3>\n'
            '  <div class="collapse%s" id="%s">\n%s\n  </div>'
            % ("h5" if first else "h5 mt-3", CLS_TOGGLE,
               "" if ALUMNI_START_OPEN else " collapsed", sid,
               "true" if ALUMNI_START_OPEN else "false", sid, esc(label), count,
               " show" if ALUMNI_START_OPEN else "", sid, body))


def build(data):
    out = []
    if data.get("professor"):
        out.append(professor_block(data["professor"]))
    for g in data.get("groups", []):
        out.append('<h2 class="mt-5">%s</h2>' % esc(g["title"]))
        out.append('<div class="row g-4 mb-4">\n%s\n</div>'
                   % "\n".join(member_card(m) for m in g.get("members", [])))
    if data.get("alumni"):
        out.append('<h2 class="mt-5">%s</h2>' % esc(data.get("alumni_title", "Alumni")))
        sections = []
        for i, g in enumerate(data["alumni"]):
            entries = g.get("entries", [])
            body = ('<div class="%s">\n<ul class="list-unstyled mb-0">\n%s\n</ul>\n</div>'
                    % (CLS_INNER, "\n".join(alumni_entry(e) for e in entries)))
            sections.append(collapse_section(slug(g["title"]), g["title"],
                                             len(entries), body, first=(i == 0)))
        out.append('<div class="%s">\n%s\n</div>' % (CLS_COLLAPSE_WRAP, "\n".join(sections)))
    return "\n\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true", help="also write preview.html")
    args = ap.parse_args()

    with open(INPUT_FILE, encoding="utf-8") as f:
        data = yaml.safe_load(f)

    html = build(data)
    with open(OUTPUT_FILE, "w", encoding="ascii") as f:
        f.write(html)

    stray = sorted(set(re.findall(r"<([a-z0-9]+)[ >]", html)) - ALLOWED_TAGS)
    if stray:
        print("WARNING: tags outside the CMS allowlist will be stripped: %s" % ", ".join(stray))
    people = ([data["professor"]] if data.get("professor") else []) + \
        [m for g in data.get("groups", []) for m in g.get("members", [])]
    for m in people:
        if not m.get("photo"):
            print("note: no photo for %s, using initials placeholder" % m["name"])
    n_alumni = sum(len(g.get("entries", [])) for g in data.get("alumni", []))
    print("Wrote %s: %d people, %d alumni entries, %d KB." % (OUTPUT_FILE, len(people), n_alumni, len(html) // 1024))

    if args.preview:
        with open(PREVIEW_TEMPLATE, encoding="utf-8") as f:
            tpl = f.read()
        frag = html.replace('href="/lsy/', 'href="%s/lsy/' % SITE)
        with open(PREVIEW_FILE, "w", encoding="utf-8") as f:
            f.write(tpl.replace("{{CONTENT}}", frag))
        print("Wrote %s." % PREVIEW_FILE)


if __name__ == "__main__":
    main()
