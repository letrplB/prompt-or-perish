# Verification

Check observable behavior at a normal audience viewport and at a presenter viewport. For an engine change, exercise a real deck in each theme and a scene with multiple steps.

When leaving a visible QA browser open for the user, clear fixed viewport/device emulation and verify resizing the native window. A successful 1920×1080 screenshot does not establish that the visible browser content fits its window. Restore normal window sizing before handing it back.

- Audience: first/last slide, forward/backward steps, overview, jump, compact controls, question-mark help and Escape. Controls must not obscure important content.
- Presenter: current and next notes, final next-slide state, animation playback through every build, stop/final-state control, no changes to the current audience index or step. Repeat after moving to a different slide and in the synchronized second window.
- Student export: no data-notes or speaker-notes JSON; P/Shift+P cannot open a presenter. CSS, scripts, fonts and images load without network access.
- Scientific scenes: preserve model parameters and output values. Compare existing regression values where available; do not change a scientific model just to satisfy a visual check.
- Check exports with custom CSS, fonts, figures, a code with a hyphen and an optional SCORM/site bundle. Test strict placeholder refusal before distributing an export.

The QA tool checks stage bounds, overlaps, dead/empty steps and scene transition discontinuities. Seminar recaps also have density/small-text checks. These are diagnostics; inspect the screenshots before deciding a warning is harmless. Never claim a deck is visually verified based only on a successful script exit.

After checking, remove transient qa-out directories or use a temporary QA output directory. Future runs recreate them. Leave sources, reusable tools and final outputs.
