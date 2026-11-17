#!/usr/bin/env python3
"""Give every slide in a deck a stable data-id, once.

A slide keeps its ID when it is edited, reordered or moved to another lecture of
the same deck, so links, citations and add-ons can key on it. Run it
after adding slides (sync_engine.py runs it too). Existing IDs are never changed.
A copied slide repeats its original's ID: --renew-duplicates gives every later
copy a new one (the first occurrence in lecture order keeps it).
"""
from pathlib import Path
import argparse
import re
import secrets
import sys

# No 0/1/i/l/o, so an ID read aloud or off a screenshot is unambiguous.
ALPHABET = "23456789abcdefghjkmnpqrstuvwxyz"
ID = re.compile(r"^[a-z0-9]{8}$")
SLIDE_OPEN = re.compile(r"<section(?=\s)")
# As the browser reads it: a stray quote after a value (an ASCII " closing a German „…" in data-notes)
# ends the value there and becomes a junk attribute name.
ATTR = re.compile(r"""\s*([^\s=>/]+)(?:\s*=\s*("[^"]*"|'[^']*'|[^\s>"']+))?""")
TAG_END = re.compile(r"\s*/?>")


def new_id(taken):
    while True:
        candidate = "".join(secrets.choice(ALPHABET) for _ in range(8))
        if candidate not in taken:
            taken.add(candidate)
            return candidate


def slide_tags(text):
    """(start, end, attributes) of each <section class="slide …"> opening tag; quoted values may contain '>'."""
    for match in SLIDE_OPEN.finditer(text):
        pos, attrs = match.end(), []
        while True:
            end = TAG_END.match(text, pos)
            if end:
                break
            attr = ATTR.match(text, pos)
            if not attr:
                raise ValueError(f"unreadable <section> tag at offset {match.start()}")
            value = attr[2] or ""
            attrs.append((attr[1].lower(), value[1:-1] if value[:1] in "\"'" else value, attr.start(), attr.end()))
            pos = attr.end()
        classes = next((v.split() for k, v, *_ in attrs if k == "class"), [])
        if "slide" in classes:
            yield match.start(), end.end(), attrs


def mint(deck, renew_duplicates=False, dry_run=False):
    """Mint missing IDs in deck/lectures/*.html. Returns {file: minted count}; raises on bad or duplicate IDs."""
    files = sorted(Path(deck, "lectures").glob("*.html"))
    seen, taken, problems = {}, set(), []
    for path in files:
        for start, _, attrs in slide_tags(path.read_text()):
            value = next((v for k, v, *_ in attrs if k == "data-id"), None)
            if value is None:
                continue
            if not ID.match(value):
                problems.append(f"{path.name}: data-id {value!r} is not 8 lowercase letters or digits")
            elif value in seen and not renew_duplicates:
                problems.append(f"{path.name}: data-id {value} repeats {seen[value]} (a copied slide; --renew-duplicates)")
            seen.setdefault(value, path.name)
            taken.add(value)
    if problems:
        raise ValueError("\n".join(problems))
    minted, kept = {}, set()
    for path in files:
        text = path.read_text()
        edits = []
        for start, end, attrs in slide_tags(text):
            current = next(((v, s, e) for k, v, s, e in attrs if k == "data-id"), None)
            if current and current[0] not in kept:
                kept.add(current[0])
                continue
            fresh = new_id(taken)
            if current:  # a later copy of a duplicate
                edits.append((current[1], current[2], f' data-id="{fresh}"'))
            else:  # right after class="…", so the ID reads next to the slide type
                after = next((e for k, v, s, e in attrs if k == "class"), start + len("<section"))
                edits.append((after, after, f' data-id="{fresh}"'))
        if edits:
            for a, b, insert in sorted(edits, reverse=True):
                text = text[:a] + insert + text[b:]
            if not dry_run:
                path.write_text(text)
            minted[path.name] = len(edits)
    return minted


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("deck", type=Path)
    parser.add_argument("--renew-duplicates", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        minted = mint(args.deck, args.renew_duplicates, args.dry_run)
    except ValueError as error:
        print(error, file=sys.stderr)
        sys.exit(1)
    verb = "would mint" if args.dry_run else "minted"
    for name, count in minted.items():
        print(f"{name}: {verb} {count} slide IDs")
    if not minted:
        print("every slide has an ID")


if __name__ == "__main__":
    main()
