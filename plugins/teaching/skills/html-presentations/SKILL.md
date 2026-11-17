---
name: html-presentations
description: Create, maintain, migrate, inspect, and export animated HTML slide decks with a small scene engine (click builds, state-driven scenes, presenter view with ghost preview, offline student exports, screenshot QA). Ships a neutral theme; bring your own themes and add-ons as folders. Use for talks and course slides built with this engine; not for PowerPoint-only editing.
---

# HTML presentations

Use the bundled engine and local fonts. Preserve the deck's content, scientific models and approved design when updating it. The engine ships one theme, **neutral**; other themes and optional add-ons come from folders you point it at (references/themes.md, references/addons.md).

## Create a deck

From this skill directory:

    python3 scripts/create_deck.py DESTINATION --title "Talk title" --code TALK --mode talk

`--theme NAME` picks another theme, `--addon NAME` installs an add-on (repeatable), `--addons-dir DIR` adds a folder that holds `themes/` and add-ons (or set `HTML_PRESENTATIONS_ADDONS`, separated like PATH). Keep an existing deck's theme. Use course mode for lecture/course metadata and talk mode for standalone presentations. `--lang de` for a German deck (default en).

The destination has lectures/, sdk/, assets/, tools/, index.html and deck.json. Serve it with tools/serve.py or open its index locally. Everything required for the slide runtime and fonts is local.

## Author and edit

Read references/didactics.md before planning, restructuring or reviewing a deck's content: storyline order, concepts on the slide, images over words, visible text and the review loop. Read references/authoring.md for slide/scene contracts. Start from the selected theme's components. Keep deck-specific styles and scene modules outside managed runtime files.

- One slide is a section.slide with a stable data-id (minted by scripts/mint_ids.py, never edited by hand), data-title and optional data-notes/data-section.
- data-step/data-until and data-addclass define builds. Scene render functions receive step, from and k and must produce the same picture for the same state.
- Use Lecture.api.reveal for elements introduced at a particular step; otherwise later clicks can replay an earlier animation.
- Numbers in scientific scenes come from explicit models or retained source data. Do not digitize curves into invented measurement data. Keep units and methodology with reported values.
- Use optional assets/modules/chem.js only when an aqueous-equilibrium model is needed. Domain scenes are not required by the general engine.

## Presenter and viewer behavior

Viewer controls are compact: previous, position, next and a question mark. The question mark or ? reveals keyboard shortcuts; Escape closes them. Do not add a permanent bottom key legend.

P opens presenter mode and Shift+P a synchronized second window. The presenter sees the current live slide with the next click drawn faintly into it (G toggles this ghost; the audience never sees it), a bridge line to the next slide below it, collapsed notes, and the next slide in its final built state. The bridge line is the slide's data-bridge sentence (where the talk goes next) or, without one, the next slide's kicker and title. Lecturers rarely read notes during a talk: put what they need to anticipate into the slides' builds and data-bridge, not into long notes. The preview's animation button plays its builds independently; it must not advance or broadcast to the audience. End state stops playback and restores the complete preview.

## Verify and export

Read references/verification.md. Check real slides in a browser, especially both directions of animated builds and interactive controls. Inspect the audience and presenter views, not just console output. The QA and export tools need Node 22 or later and Chrome or Chromium (`CHROME` overrides the path).

    DECK_URL=http://localhost:8791 node tools/qa.mjs TALK --steps --sheet
    node tools/export.mjs TALK
    node tools/export.mjs TALK --scorm
    node tools/export.mjs TALK --presenter

Default export removes speaker notes and disables presenter mode. --presenter keeps notes and presenter features for the speaker's copy. Both exports inline local scripts, CSS, fonts and images; external resource dependencies cause export to fail. --scorm wraps the student copy for an LMS (some Moodle setups strip CSS and JS from plain file resources; a SCORM package keeps them). --site produces a selected-course bundle. The export prints visible placeholders (⚠, "placeholder", "TODO", …); --strict refuses to export them. Number formatting follows the deck language: `api.fmt` and plot.js tick labels use a decimal comma for languages that write one (de, fr, …) and a point otherwise; for German decks (`lang="de"`) QA also flags decimal points that should be commas.

QA reports and screenshots are transient. Keep them ignored and discard them once findings are resolved. Keep reusable tools, content sources and final deliverables.

## Themes and add-ons

A theme is a folder `themes/<name>/` with theme.css, theme.json and fonts/ (references/themes.md). An add-on is a folder `<name>/` with addon.json that contributes runtime scripts (loaded right after lecture.js, built on the engine's hooks) and deck tools (references/addons.md). Both live outside this skill, so private designs and integrations never have to be published with it. deck.json remembers a deck's theme, mode and add-ons; a later sync needs only the folder they live in.

## Update an existing engine copy

    python3 scripts/sync_engine.py DECK_DIRECTORY

This installs the pinned release, the deck's theme and add-ons, writes managed-file hashes to deck.json and preserves lecture content, scientific scenes and assets. `--theme`, `--mode`, `--addon` and `--drop-addon` change what the deck uses. It updates source decks, not historical published snapshots or old exported bundles. Regenerate current exports explicitly. Read references/verification.md before accepting an update.

Maintain the canonical source in this skill's assets/engine and assets/themes. Installed SDK files are release copies: change the canonical source, bump the version and sync; do not independently edit several copies. The skill directory is portable as a whole.
