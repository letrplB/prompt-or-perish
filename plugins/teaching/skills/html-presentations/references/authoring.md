# Slide and scene contract

Load sdk/fonts/fonts.css, sdk/lecture.css and sdk/player.css. Load sdk/lecture.js, then any add-on scripts (sync_engine.py links them right after it), then scene modules, then call Lecture.start with title, code, mode and theme. The runtime retains the Lecture name for existing scene compatibility.

    <main id="stage">
      <section class="slide" data-title="A useful title" data-notes="Speaker notes">
        <div class="frame">
          <div class="kicker">Topic</div>
          <h2 class="title">A useful title</h2>
          <p data-step="1">First build</p>
          <div data-scene="example"></div>
        </div>
      </section>
    </main>

Every slide carries a stable data-id: eight lowercase letters or digits, minted once by scripts/mint_ids.py (sync_engine.py runs it) and never changed by hand. It survives edits, reordering and moving a slide to another lecture of the same deck, so links, citations and add-ons can key on it. A copied slide repeats its original's ID until mint_ids.py --renew-duplicates gives the copy a new one.

data-title may mark sub- and superscripts as _X / ^X for one character or _{…} / ^{…} for several (since 1.6.1): "H_2O", "Ca^{2+}". The footer and the slide index render them as sub and sup; the presenter's text lines drop the markers. Write a title without such markup when an underscore or caret is meant literally.

A scene is registered with Lecture.scene(name, factory). The factory receives el, config and api and returns steps, render({step, from, k}), optional dur(from,to), activate() and deactivate(). Avoid untracked timeouts and randomness inside render. Use api.seeded for repeatable stochastic illustrations and label simulations as such.

The neutral theme uses a bottom footer and semantic question/result/data colours; its image credit (div.credit, inside the frame) sits in the band between the frame and the footer, never under the footer (since 1.3.1). The engine draws its running header/footer (chrome) from the theme's chrome profile: `line` is one footer line (course · code · section, slide number), `bands` a header band (course, code · title · section, number) and a footer band (slide title, optional marker). sync_engine.py writes it to data-deck-chrome on html from theme.json; Lecture.start({chrome}) overrides it. Mode controls presentation/lecture labels independently of the theme.

data-bridge on a slide is one presenter-only sentence on where the talk goes next ("next: why ions hold together → the lattice"); student exports strip it with the notes. In the presenter window a scene may be instantiated a second time inside a .deck-ghost element and rendered at step + 1; a scene that starts its own loops (requestAnimationFrame, timers) should skip them when host.closest('.deck-ghost') is set. An element whose data-addclass switches on at step + 1 gets a faint copy in that next state laid over it (since 1.3.2), so a solved@n reveal shows in the ghost like a data-step build.

Use data-nochrome for a preserved custom deck with its own running headers/footers. A script#speaker-notes JSON array can supply notes in slide order if data-notes is absent. Current scientific data and citations belong with the deck or its owning project, not inside shared runtime code.

A scene control inside .ctl, a button/input/select, an anchor, or .interactive does not advance the slide. Preserve this boundary when adding interactive exercises.

Fonts carry their original OFL files under sdk/fonts. Optional deck-specific licensed fonts can live there too. Export bundles CSS imports and local font files recursively.

## Hooks for add-ons and host pages (since 1.6.0)

The engine knows nothing about any host. Add-ons and host integrations build on three events and a small deck API:

    Lecture.on('move', ({ index, slideId, step }) => …)   // after every move
    Lecture.on('ready', ({ slides, ids }) => …)           // once, after the first move
    Lecture.on('scene-input', ({ slideId }) => …)         // a moment after the user changes a control inside a scene
    Lecture.deck.goto(slideId, step)                      // move by stable slide ID; unknown IDs are ignored
    Lecture.deck.state()                                  // { slideId, step, summary, values } for the slide in view

Lecture.on returns an unsubscribe function. Register listeners before Lecture.start runs (an add-on script loaded after lecture.js does). The presenter's silent preview copy (?preview) emits no events. The query ?embed hides the compact controls because a host draws its own; the keys and the ? help still work. A message bridge to a parent frame (postMessage) is an add-on on these hooks, not engine code (references/addons.md).

A scene may return summarize(): { summary, values? } (since 1.5.0). The summary is one sentence in the deck's language on the scene's current settings and readouts, written for a reader who cannot see the slide ("60 sugar particles dissolved, level difference at 103 % of the equilibrium height"); values are the named numbers, booleans or short strings behind it. Lecture.deck.state() collects them for the slide in view, bounded to 600 characters of summary and 20 values whose names start with a letter and hold letters, digits and underscores. Scenes without summarize() report an empty summary. Readouts usually matter more than slider positions, so include them.
