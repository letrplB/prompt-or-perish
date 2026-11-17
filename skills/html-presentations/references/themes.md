# Themes

A theme is a folder. The engine ships one, `assets/themes/neutral/`; any other theme lives in a folder of your own and is found on the add-ons search path, so a private or branded design never has to be published with the engine.

    <addons-dir>/themes/<name>/
      theme.json      name, description, chrome profile, fonts folder
      theme.css       the full stylesheet; installed as sdk/lecture.css
      fonts/          fonts.css (@font-face with relative URLs), the font files, their license (e.g. OFL.txt)

The search path is every `--addons-dir` given to create_deck.py / sync_engine.py, then the folders in `HTML_PRESENTATIONS_ADDONS` (separated like PATH), then the engine's own `assets/`. The first match wins, so a folder can also override `neutral`.

## theme.json

    {
      "name": "neutral",
      "description": "One line on the look",
      "chrome": "line",
      "fonts": "fonts"
    }

- **chrome** — how the engine draws its running header/footer on every slide (`data-nochrome` opts a slide out):
  - `line`: one footer line, `.chrome.bot` with course · code · section · optional marker, and the slide number in `.n`.
  - `bands`: a header band `.chrome.top` (course, `.c` with code · title · section, zero-padded number) and a footer band `.chrome.bot` (the slide title in lower case, `.opt` marker on optional slides).
- **fonts** — the folder copied to the deck's sdk/fonts. Lectures load `../sdk/fonts/fonts.css`; theme.css may `@import url("fonts/fonts.css")` as well. Ship only fonts you may redistribute, with their license file. No font may load from the network: exports must work offline.

## theme.css

The fastest start is a copy of `themes/neutral/` under a new name: change the tokens in `:root`, the type, then the components. Keep these parts, because the engine and its tools rely on them:

| Part | What the engine expects |
|---|---|
| Stage | `#stage` is 1920 × 1080 px, centred and scaled by `--s`; `.slide` is absolute, hidden until `.slide.active`; `.frame` holds the content |
| Chrome | `.chrome`, `.chrome.top`, `.chrome.bot` and their spans for the profile chosen in theme.json |
| Builds | `[data-step]` hidden until `.on`, with the theme's own transition (the presenter's ghost preview is styled by the engine's player.css) |
| Controls | live scene controls in `.ctl` (they do not advance the slide) |
| Overlays | overview, help and the presenter view (`body.presenter`, `#p-…` panels); copy these sections and recolour them |
| Print and static | `@media print` (every slide at its final step) and `body.static` (no transitions, for screenshots, QA and PDF) |

Everything else (kickers, cards, quiz items, dividers, summary slides, chart defaults) is the theme's own component vocabulary. Decks use those class names directly, so moving a deck to another theme can need content edits; document your components in a comment at the top of theme.css.

Colour should carry meaning, not decorate: give each token one meaning and use it the same way in scenes (scenes should read colours from CSS variables rather than hard-coding them). Check contrast at lecture-hall distance, and run `tools/qa.mjs` on a real deck in the new theme before using it.
