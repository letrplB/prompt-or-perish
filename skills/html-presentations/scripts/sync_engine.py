#!/usr/bin/env python3
"""Install the pinned engine, a theme and optional add-ons into a deck, preserving content, scenes and assets.

Themes and add-ons are folders found on a search path: every --addons-dir, then the directories in
HTML_PRESENTATIONS_ADDONS (separated like PATH), then this package's own assets/. A theme is
<dir>/themes/<name>/ with theme.json; an add-on is <dir>/<name>/ with addon.json (references/themes.md,
references/addons.md). deck.json remembers the theme, mode and add-ons, so a later sync needs no flags.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import shutil

from mint_ids import mint

PACKAGE = Path(__file__).resolve().parents[1]
VERSION = "1.6.0"
ENGINE_FILES = ["lecture.js", "player.css", "plot.js", "base.css"]
CORE_TOOLS = ["qa.mjs", "export.mjs", "serve.py", "mint_ids.py"]
LECTURE_JS = re.compile(r'<script src="\.\./sdk/lecture\.js[^"]*"></script>')


def search_dirs(extra=()):
    dirs = [Path(d).expanduser() for d in extra]
    dirs += [Path(d).expanduser() for d in os.environ.get("HTML_PRESENTATIONS_ADDONS", "").split(os.pathsep) if d]
    return dirs + [PACKAGE / "assets"]


def version_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def find_theme(name, dirs):
    for d in dirs:
        t = d / "themes" / name
        if (t / "theme.json").is_file():
            return t
    known = sorted({p.parent.name for d in dirs for p in (d / "themes").glob("*/theme.json")})
    raise SystemExit(f"theme '{name}' not found; known: {', '.join(known) or 'none'} (add a folder with --addons-dir or HTML_PRESENTATIONS_ADDONS)")


def find_addon(name, dirs):
    for d in dirs:
        a = d / name
        if (a / "addon.json").is_file():
            return a
    raise SystemExit(f"add-on '{name}' not found (add its parent folder with --addons-dir or HTML_PRESENTATIONS_ADDONS)")


def load_json(path):
    return json.loads(Path(path).read_text())


def install(deck, theme=None, mode=None, addons=None, addons_dirs=(), drop=()):
    deck = Path(deck).resolve()
    previous = load_json(deck / "deck.json") if (deck / "deck.json").exists() else {}
    theme = theme or previous.get("theme") or "neutral"
    mode = mode or previous.get("mode") or "talk"
    names = [a["name"] if isinstance(a, dict) else a for a in previous.get("addons", [])]
    for a in addons or []:
        if a not in names:
            names.append(a)
    names = [a for a in names if a not in drop]
    dirs = search_dirs(addons_dirs)

    sdk = deck / "sdk"
    sdk.mkdir(parents=True, exist_ok=True)
    tools = deck / "tools"
    tools.mkdir(exist_ok=True)

    # engine
    for name in ENGINE_FILES:
        shutil.copy2(PACKAGE / "assets/engine" / name, sdk / name)
    for name in CORE_TOOLS:
        shutil.copy2(PACKAGE / "scripts" / name, tools / name)

    # theme: theme.css becomes sdk/lecture.css, its fonts folder sdk/fonts
    tdir = find_theme(theme, dirs)
    tmeta = load_json(tdir / "theme.json")
    chrome = tmeta.get("chrome", "line")
    if chrome not in ("line", "bands"):
        raise SystemExit(f"theme '{theme}': chrome must be 'line' or 'bands', not '{chrome}'")
    shutil.copy2(tdir / "theme.css", sdk / "lecture.css")
    fonts = tdir / tmeta.get("fonts", "fonts")
    if fonts.is_dir():
        shutil.copytree(fonts, sdk / "fonts", dirs_exist_ok=True)

    # add-ons: sdk scripts load right after lecture.js; tools land next to the core tools
    installed, scripts = [], []
    for name in names:
        adir = find_addon(name, dirs)
        ameta = load_json(adir / "addon.json")
        need = ameta.get("engine", "0")
        if version_tuple(VERSION) < version_tuple(need):
            raise SystemExit(f"add-on '{name}' needs engine {need} or later; this is {VERSION}")
        for f in ameta.get("sdk", []):
            shutil.copy2(adir / "sdk" / f, sdk / f)
            scripts.append(f)
        for f in ameta.get("tools", []):
            shutil.copy2(adir / "tools" / f, tools / f)
        installed.append({"name": name, "version": ameta.get("version", "0"), "sdk": ameta.get("sdk", []), "tools": ameta.get("tools", [])})

    # dropped add-ons: remove their scripts from the lectures and their sdk files
    gone = [f for a in previous.get("addons", []) if isinstance(a, dict) and a["name"] in drop for f in a.get("sdk", [])]
    for f in gone:
        (sdk / f).unlink(missing_ok=True)

    for p in (deck / "lectures").glob("*.html"):
        text = p.read_text()
        text = re.sub(r"<html\b([^>]*)>", lambda m: "<html" + re.sub(r'\s+data-deck-(?:theme|mode|version|chrome)="[^"]*"', "", m[1])
                      + f' data-deck-theme="{theme}" data-deck-mode="{mode}" data-deck-chrome="{chrome}" data-deck-version="{VERSION}">', text, count=1)
        if "../sdk/player.css" not in text:
            text = text.replace("</head>", '<link rel="stylesheet" href="../sdk/player.css">\n</head>', 1)
        for f in gone:
            text = text.replace(f'<script src="../sdk/{f}"></script>\n', "").replace(f'<script src="../sdk/{f}"></script>', "")
        match = LECTURE_JS.search(text)
        if scripts and not match:
            print(f"{p.name}: no <script src=\"../sdk/lecture.js\"> found; add-on scripts not linked")
        anchor = match.end() if match else None
        for f in scripts:
            tag = f'<script src="../sdk/{f}"></script>'
            if tag not in text and anchor is not None:
                text = text[:anchor] + "\n" + tag + text[anchor:]
                anchor += len(tag) + 1
        p.write_text(text)

    # stable slide IDs (links, embedding, add-ons); existing IDs are kept
    for name, count in mint(deck).items():
        print(f"{name}: minted {count} slide IDs")

    managed = ["lecture.css", *ENGINE_FILES, *scripts]
    manifest = {
        **previous,
        "engine": "html-presentations", "version": VERSION, "theme": theme, "chrome": chrome, "mode": mode,
        "addons": [{k: v for k, v in a.items()} for a in installed],
        "managed": {f"sdk/{name}": hashlib.sha256((sdk / name).read_bytes()).hexdigest() for name in managed},
    }
    (deck / "deck.json").write_text(json.dumps(manifest, indent=2) + "\n")
    gitignore = deck / ".gitignore"
    current = gitignore.read_text() if gitignore.exists() else ""
    for pattern in ["qa-out/", ".qa-output/", "dist/"]:
        if pattern not in current.splitlines():
            current += "\n" + pattern + "\n"
    gitignore.write_text(current.lstrip("\n"))
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("deck", type=Path)
    parser.add_argument("--theme", help="theme name (default: the deck's current theme, else neutral)")
    parser.add_argument("--mode", choices=["talk", "course"], help="default: the deck's current mode, else talk")
    parser.add_argument("--addon", action="append", default=[], help="add-on to install (repeatable); installed add-ons stay")
    parser.add_argument("--drop-addon", action="append", default=[], help="add-on to remove (repeatable)")
    parser.add_argument("--addons-dir", action="append", default=[], help="folder holding themes/ and add-ons (repeatable)")
    args = parser.parse_args()
    result = install(args.deck, args.theme, args.mode, args.addon, args.addons_dir, args.drop_addon)
    extra = ", ".join(a["name"] for a in result["addons"]) or "no add-ons"
    print(f"{args.deck}: engine {result['version']}, {result['theme']}, {result['mode']}, {extra}")


if __name__ == "__main__":
    main()
