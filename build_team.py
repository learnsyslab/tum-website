#!/usr/bin/env python3
"""Build team.html (a page fragment for the TUM CurlContent plugin) from members.yaml.

    pip install pyyaml
    python build_team.py              # writes team.html
    python build_team.py --preview    # also writes preview.html (mock TUM page)
    python build_team.py --check      # also checks that every photo URL loads

The CMS cleaner strips <style>, <script>, style="" and <hr>, but keeps class
attributes with TUM theme / Bootstrap 5 classes and data-bs-toggle="collapse".
Everything here is built from those pieces only. See convert.yml (publications)
for how these rules were found.
"""
import argparse
import re
import sys
import urllib.request
from html import escape

import yaml

# ----------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------
INPUT_FILE = "members.yaml"
OUTPUT_FILE = "team.html"
PREVIEW_TEMPLATE = "preview_template.html"
PREVIEW_FILE = "preview.html"
SITE = "https://www.ce.cit.tum.de"          # prefix for /fileadmin/ paths in preview/check
PLACEHOLDER_PHOTO = "/fileadmin/w00cgn/lsy/images/team/placeholder.png"

PHOTO_SIZE = 120                  # member photos, px
PROF_PHOTO_SIZE = 200
# "icons": Tabler icons with visually-hidden labels. "text": "Scholar | Website",
# like the current page. Use "text" if the theme does not ship these icons.
LINK_STYLE = "icons"
# "text": "name [at] tum.de" as plain text (no mailto, harder to harvest).
# "mailto": clickable link. "none": leave emails out.
EMAIL_STYLE = "text"
ALUMNI_START_OPEN = False

LINKS = [  # (yaml key, label, Tabler icon)
    ("website", "Website", "ti-world"),
    ("scholar", "Google Scholar", "ti-school"),
    ("github", "GitHub", "ti-brand-github"),
    ("linkedin", "LinkedIn", "ti-brand-linkedin"),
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
    return re.sub(r"[^0-9a-z]+", "-", str(text).lower()).strip("-")


def photo_tag(path, name, size):
    return ('<img src="%s" alt="%s" width="%d" height="%d" loading="lazy" '
            'class="rounded-circle object-fit-cover flex-shrink-0">'
            % (esc(path or PLACEHOLDER_PHOTO), esc(name), size, size))


def email_html(addr):
    if not addr or EMAIL_STYLE == "none":
        return ""
    if EMAIL_STYLE == "mailto":
        return '<a href="mailto:%s">%s</a>' % (esc(addr), esc(addr))
    user, _, domain = addr.partition("@")
    return "%s [at] %s" % (esc(user), esc(domain))


def links_html(m):
    found = [(m[k], label, icon) for k, label, icon in LINKS if m.get(k)]
    if not found:
        return ""
    if LINK_STYLE == "text":
        return " | ".join('<a href="%s">%s</a>' % (esc(u), esc(label.split()[-1]))
                          for u, label, _ in found)
    return " ".join(
        '<a href="%s" title="%s" aria-label="%s" class="me-2">'
        '<span class="ti %s"></span><span class="visually-hidden">%s</span></a>'
        % (esc(u), esc(label), esc(label), icon, esc(label))
        for u, label, icon in found)


def member_card(m):
    lines = ['<h3 class="h5 mb-1">%s</h3>' % esc(m["name"])]
    for key in ("role", "note"):
        if m.get(key):
            lines.append('<p class="mb-1"><small>%s</small></p>' % esc(m[key]))
    if email_html(m.get("email")):
        lines.append('<p class="mb-1"><small>%s</small></p>' % email_html(m.get("email")))
    if links_html(m):
        lines.append('<p class="mb-0">%s</p>' % links_html(m))
    return ('  <div class="col-12 col-sm-6 col-lg-4">\n'
            '    <div class="d-flex gap-3 align-items-center">\n'
            '      %s\n      <div>\n        %s\n      </div>\n'
            '    </div>\n  </div>'
            % (photo_tag(m.get("photo"), m["name"], PHOTO_SIZE),
               "\n        ".join(lines)))


def professor_block(p):
    body = ['<h3 class="mb-1">%s</h3>' % esc(p["name"])]
    if p.get("role"):
        body.append('<p class="mb-2">%s</p>' % esc(p["role"]))
    if p.get("quote"):
        body.append('<p class="mb-2"><em>&#8220;%s&#8221;</em></p>' % esc(p["quote"].strip()))
    if links_html(p):
        body.append('<p class="mb-2">%s</p>' % links_html(p))
    if p.get("more"):
        body.append('<p class="mb-0"><a href="%s">Read more &#8594;</a></p>' % esc(p["more"]))
    return ('<h2>Professor</h2>\n'
            '<div class="d-flex flex-column flex-sm-row gap-4 align-items-sm-center mb-5">\n'
            '  %s\n  <div>\n    %s\n  </div>\n</div>'
            % (photo_tag(p.get("photo"), p["name"], PROF_PHOTO_SIZE), "\n    ".join(body)))


def alumni_entry(e):
    name = ('<a href="%s">%s</a>' % (esc(e["url"]), esc(e["name"]))
            if e.get("url") else esc(e["name"]))
    text = name
    if e.get("year"):
        text += ", %s" % esc(e["year"])
    if e.get("topic"):
        text += ", &#8220;%s.&#8221;" % esc(str(e["topic"]).rstrip("."))
    co = e.get("coadvisor")
    if co:
        co_name = ('<a href="%s">%s</a>' % (esc(co["url"]), esc(co["name"]))
                   if co.get("url") else esc(co["name"]))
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


def all_people(data):
    people = [data["professor"]] if data.get("professor") else []
    for g in data.get("groups", []):
        people += g.get("members", [])
    return people


def check_photos(data):
    bad = 0
    for m in all_people(data):
        url = SITE + (m.get("photo") or PLACEHOLDER_PHOTO)
        try:
            req = urllib.request.Request(url, method="HEAD",
                                         headers={"User-Agent": "Mozilla/5.0"})
            code = urllib.request.urlopen(req, timeout=15).status
        except Exception as exc:  # HTTPError, timeouts, ...
            code = getattr(exc, "code", exc)
        if code != 200:
            bad += 1
            print("PHOTO BROKEN  %s  %s  (%s)" % (m["name"], url, code))
    print("Photo check: %d broken." % bad)
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true", help="also write preview.html")
    ap.add_argument("--check", action="store_true", help="check that photo URLs load")
    args = ap.parse_args()

    with open(INPUT_FILE, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    html = build(data)
    with open(OUTPUT_FILE, "w", encoding="ascii") as f:
        f.write(html)

    stray = sorted(set(re.findall(r"<([a-z0-9]+)[ >]", html)) - ALLOWED_TAGS)
    if stray:
        print("WARNING: tags outside the CMS allowlist will be stripped: %s" % ", ".join(stray))
    for m in all_people(data):
        if not m.get("photo"):
            print("note: no photo for %s, using placeholder" % m["name"])
    n_members = sum(len(g.get("members", [])) for g in data.get("groups", []))
    n_alumni = sum(len(g.get("entries", [])) for g in data.get("alumni", []))
    print("Wrote %s: %d members, %d alumni entries." % (OUTPUT_FILE, n_members, n_alumni))

    if args.preview:
        with open(PREVIEW_TEMPLATE, encoding="utf-8") as f:
            tpl = f.read()
        frag = html.replace('src="/fileadmin/', 'src="%s/fileadmin/' % SITE)
        frag = frag.replace('href="/lsy/', 'href="%s/lsy/' % SITE)
        with open(PREVIEW_FILE, "w", encoding="utf-8") as f:
            f.write(tpl.replace("{{CONTENT}}", frag))
        print("Wrote %s." % PREVIEW_FILE)

    if args.check and check_photos(data):
        sys.exit(1)


if __name__ == "__main__":
    main()
