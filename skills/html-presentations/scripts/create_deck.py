#!/usr/bin/env python3
"""Create a portable HTML deck with a theme (neutral by default, or one from an add-ons folder) and optional add-ons."""
from pathlib import Path
import argparse
import html
import json
import re
from sync_engine import install

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--title", required=True)
    parser.add_argument("--code", default="TALK")
    parser.add_argument("--theme", default="neutral", help="theme name; see references/themes.md")
    parser.add_argument("--mode", choices=["talk", "course"], default="talk")
    parser.add_argument("--lang", choices=["de", "en"], default="en")
    parser.add_argument("--addon", action="append", default=[], help="add-on to install (repeatable)")
    parser.add_argument("--addons-dir", action="append", default=[], help="folder holding themes/ and add-ons (repeatable)")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.code):
        parser.error("--code accepts letters, digits, underscore and hyphen")
    if args.destination.exists():
        parser.error("destination already exists; use sync_engine.py to update a deck")
    deck = args.destination
    (deck / "lectures").mkdir(parents=True)
    (deck / "assets").mkdir()
    (deck / "sdk/scenes").mkdir(parents=True)
    title, code = html.escape(args.title), args.code
    metadata = json.dumps({"title": args.title, "code": code, "mode": args.mode, "theme": args.theme}, ensure_ascii=False).replace("</", "<\\/")
    document = f'''<!doctype html>
<html lang="{args.lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<link rel="stylesheet" href="../sdk/fonts/fonts.css">
<link rel="stylesheet" href="../sdk/lecture.css">
</head>
<body>
<main id="stage">
<section class="slide" data-title="{title}" data-notes="">
  <div class="frame"><div class="kicker">{code}</div><h1 class="title">{title}</h1></div>
</section>
</main>
<script src="../sdk/lecture.js"></script>
<script src="../sdk/plot.js"></script>
<script>Lecture.start({metadata});</script>
</body>
</html>
'''
    (deck / "lectures" / f"{code}.html").write_text(document)
    (deck / "index.html").write_text(f'<!doctype html><html lang="{args.lang}"><meta charset="utf-8"><title>{title}</title><meta http-equiv="refresh" content="0;url=lectures/{code}.html"><a href="lectures/{code}.html">{title}</a></html>\n')
    install(deck, args.theme, args.mode, args.addon, args.addons_dir)
    print((deck / "index.html").resolve())

if __name__ == "__main__":
    main()
