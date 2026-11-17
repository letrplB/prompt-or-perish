# Add-ons

An add-on extends decks without changing the engine: runtime scripts that build on the engine's hooks, and deck tools. Typical uses are an integration with a host platform (a tutor, an LMS, a live-polling page), an export format, or authoring tools for a course's own content types. Add-ons live in folders of your own and are found on the same search path as themes (references/themes.md).

    <addons-dir>/<name>/
      addon.json
      sdk/<script>.js     runtime scripts, copied to the deck's sdk/ and linked right after lecture.js
      tools/<tool>        deck tools, copied to the deck's tools/ next to qa.mjs and export.mjs
      references/…        the add-on's own docs (not installed)

## addon.json

    {
      "name": "my-host",
      "version": "1.0.0",
      "engine": "1.6.0",
      "description": "One line on what it adds",
      "sdk": ["my-host-bridge.js"],
      "tools": ["my-export.mjs"]
    }

`engine` is the oldest engine version the add-on works with; sync_engine.py refuses older engines. Install with `--addon NAME` on create_deck.py or sync_engine.py, remove with `sync_engine.py --drop-addon NAME`. deck.json lists the installed add-ons with their versions; their sdk scripts are managed files like the engine's, so change them in the add-on folder and sync, never in a deck.

## Runtime scripts

A runtime script runs after lecture.js and before `Lecture.start`, so it can register listeners (references/authoring.md, "Hooks"):

    (function () {
      if (!window.Lecture || typeof Lecture.on !== 'function') return;   // engine older than 1.6.0
      Lecture.on('ready', ({ ids }) => { /* announce yourself */ });
      Lecture.on('move', ({ slideId, step }) => { /* follow the deck */ });
      Lecture.on('scene-input', () => { /* read Lecture.deck.state() */ });
    })();

Rules that keep decks portable:
- Load nothing from the network; exports inline every local script and must work offline.
- Do nothing when the add-on's context is missing (e.g. a bridge outside a frame): the same deck also runs standalone, in the presenter view and as a student export.
- Validate every incoming message (its source window, a protocol name and every field) before acting on it.
- Key on stable slide IDs, never on slide positions.

## Tools

Tools are Node or Python scripts run from the deck folder (`node tools/<tool> CODE`). They may import the core tools beside them (for example export.mjs for a student copy) and read `window.__lecture` in headless Chrome as qa.mjs does.
