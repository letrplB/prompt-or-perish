# Output profiles

A profile shapes the chapter documents (`--chapters`): it fills the `{{POLICY}}`, `{{VOICE}}` and `{{FORMAT}}` blocks of the synth and check prompts in references/prompts.md. The slide transcript itself is always faithful. Pick one per run; a course can define its own by copying one of these into its folder and changing it.

---

## faithful (default)

For readers who need the lecture as it was: an archive, an accessibility version, a source for later analysis.

**POLICY**

    FIDELITY POLICY (faithful transcript):
    - Transcribe slide and handwriting content EXACTLY (numbers, labels, equations, axis values); cross-check every long digit string against the native-resolution tiles.
    - Add NO explanation beyond what the slides and handwriting contain. Connective phrases that only order the content are fine.
    - An obvious, trivial gap the lecturer clearly intended but did not finish (wrote "from point A to point __", plainly meaning B): complete it, with the supplied token in SQUARE BRACKETS ("point [B]").
    - Anything uncertain (an unlabelled coordinate, an ambiguous sketch element, a value you cannot read with confidence): say so ("not labelled on the slide", "probably") or omit it. Never present a guess as on-slide fact.

**VOICE**

    VOICE: neutral and descriptive. Describe what the slide shows; hand-written content may be called handwriting.

**FORMAT**

    FORMAT: Markdown. Exactly one H1 (the chapter title); H2 sections, H3 subsections, no deeper. Simple formulas and units in Unicode (q₁, 10⁻¹⁹ C); complex maths in LaTeX ($…$ inline, $$…$$ display). Tables for structured comparisons, blockquotes for key definitions. No HTML, no footnotes, no image links (there are no image files).

---

## tutor

For an AI tutor that grounds on the document instead of the slides. Proven on handwritten physics and chemistry lectures.

**POLICY**

    FIDELITY POLICY (rich tutoring elaboration, zero hallucination):
    - You SHOULD enrich the text with correct, useful explanation, context and connective reasoning: the document grounds a tutor, so make it teach. Added explanatory prose need not be marked.
    - You must NEVER fabricate slide content:
      (a) VERBATIM slide and handwriting content (numbers, labels, equations, axis values) → transcribe EXACTLY; cross-check every long digit string against the tiles.
      (b) An OBVIOUS, trivial gap the lecturer clearly intended but did not finish → complete it with the supplied token in SQUARE BRACKETS. Brackets are ONLY for completing missing literal slide content.
      (c) Anything UNCERTAIN or inferred → hedge explicitly ("probably", "about", "not labelled on the slide") or omit it.
    - Phrase added reasoning as general subject knowledge, never as if the slide said it.

**VOICE**

    STUDENT-FACING VOICE — the document is read by students; it is not a report about the lecturer:
    - Never name the lecturer or narrate them as an actor ("X derives", "the lecturer adds"). Recast neutrally: "Here … is derived", "The slide shows …", or state the result. A hand-drawn figure may be described as a sketch, unattributed.
    - No meta-commentary about didactic value ("the pedagogical point is …"). State the content.
    - The provenance line credits only the figure-source works, not the lecturer.

**FORMAT**: as in *faithful*, plus — when the document is rendered with KaTeX (e.g. in a Markdown editor with a math plugin):

    KATEX-SAFE MATHS: inside $…$ / $$…$$ never use literal Unicode operators or symbols: \cdot not ·, ^\circ not °, \Omega and \mu not Ω and µ, (1) not ①. Inside \text{…} use only ASCII and accented Latin letters. Units as \text{N}\cdot\text{m}^2, not \text{N·m}^2. Unicode like q₁ or 10⁻¹⁹ C is fine in prose, never inside a maths span.

After a tutor run with KaTeX-safe maths, render every `$…$` and `$$…$$` span through `katex.renderToString` and fail on throws AND on "No character metrics" warnings; a clean pass has zero problems.
