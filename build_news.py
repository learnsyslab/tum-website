#!/usr/bin/env python3
"""Build news.html (sidebar fragment for the TUM CurlContent plugin) from news.yaml.

    python build_news.py              # writes news.html
    python build_news.py --preview    # also writes preview_news.html (mock sidebar)
"""
import argparse
import datetime
import re

import yaml

from build_team import esc, link, SITE

INPUT_FILE = "news.yaml"
OUTPUT_FILE = "news.html"
PREVIEW_TEMPLATE = "preview_template.html"
PREVIEW_FILE = "preview_news.html"
MAX_ITEMS = 5
EMPTY_TEXT = "No news yet."


def rich_text(text):
    """Escape text; [label](https://...) becomes a link."""
    out, pos = [], 0
    for m in re.finditer(r"\[([^\]]+)\]\(([^)\s]+)\)", text):
        out.append(esc(text[pos:m.start()]))
        out.append(link(m.group(2), esc(m.group(1))))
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
    if args.preview:
        with open(PREVIEW_TEMPLATE, encoding="utf-8") as f:
            tpl = f.read()
        frag = ('<div class="c-aside" style="max-width:240px"><h2>News</h2>\n%s</div>'
                % html.replace('href="/lsy/', 'href="%s/lsy/' % SITE))
        with open(PREVIEW_FILE, "w", encoding="utf-8") as f:
            f.write(tpl.replace("{{CONTENT}}", frag))
        print("Wrote %s." % PREVIEW_FILE)


if __name__ == "__main__":
    main()
