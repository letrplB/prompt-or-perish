# prompt-or-perish

[Claude Code](https://code.claude.com) plugins for the parts of academic life that survive in 2026: reviewing papers and abstracts, chairing sessions, quietly checking whether the document on your desk was written by a human, and building lecture courses that students actually click through.

Everything here was built and used in real research and teaching, then cleaned of platform-specific assumptions so it runs as plain Claude Code skills against your local files.

## Two plugins

### `research` — papers, data and conferences

| Skill | What it does |
|---|---|
| **`paper-review`** | Multi-agent paper review: claim extraction, vision analysis of every figure, an independent literature survey, datapoint-level claim/evidence alignment, and deep reference verification with a cache. Pauses for you at three checkpoints. |
| **`paper-miner`** | Mines a body of literature into a dataset: discovers papers for a quantitative question or triages a pile of PDFs, designs the mining schema with you from a shared vocabulary (measurands with units and quantity kinds, methods, steps) and reusable modules on an annotatable review page, extracts every number with its verbatim quote and location by parallel agents with vision on tables and figures, checks each record against the schema and the measurement rules, then analyses on gated, like-for-like subsets. |
| **`abstract-review`** | Reviews a `.docx` conference abstract like a senior co-author: Word comments and tracked changes attributed to a named reviewer, then a corrected version below the original. |
| **`session-host`** | Background research on every talk in a conference session: the group leader, recent publications, and 10 questions on a safe → high-risk spectrum for when the audience goes quiet. |
| **`docx-forensics`** | Forensic inspection of `.docx` files for AI generation: ZIP timestamps, revision-save IDs, sub/superscript rendering, citation integrity, image metadata, prompt leftovers. A structured markdown report. |

### `teaching` — building and checking courses

| Skill | What it does |
|---|---|
| **`lecture-ingest`** | The first step: turns slide PDFs (including hand-written annotations) and lecture scripts into a faithful slide-by-slide transcript — printed text verbatim, handwriting transcribed, every figure described — rendering overlapping high-resolution tiles so fine handwriting isn't silently misread, and checking it with adversarial verifier agents. Optionally composes one readable document per chapter, as a faithful archive or to ground an AI tutor. |
| **`lecture-analysis`** | Reads the transcript for what the lecture says and looks at every slide image for how it says it: topic plan, a presentation pass (text load and legibility, figures, hierarchy and consistency, pacing and builds, plus ⚠️ errors), a didactic review of the red line, and question banks per topic. |
| **`lecture-build`** | Builds or rebuilds a whole course as animated decks with an agent team, from existing slides or from scratch: course storyline, binding decisions and design system, slide-by-slide lecture plans, parallel builders, screenshot QA of every click, refinement with the lecturer, export, and 10-minute seminar recap decks. Worker briefs and templates included. |
| **`html-presentations`** | The deck engine: click builds, scenes whose picture is a function of the click, a presenter view with a faint preview of the next click, offline student exports (incl. SCORM) and screenshot QA of every slide and step. Ships a neutral theme; bring your own themes and add-ons as folders. |
| **`presentation-review`** | Four-pass deck review (audit → findings and plan → parallel drafts → integrate). The audit runs the deck's QA, recomputes every number and checks concept order, visible text and timing with two independent agents; findings carry stable IDs and nothing changes until you choose. Grounded in Doumont's three laws with additions from Duarte and Reynolds. Content, structure and correctness, not visual style. Works with any HTML deck. |
| **`exam-solutions`** | Solution keys for `.docx` exams: parses questions and points, one agent per question, model answers and grading rubrics in the exam's language, with your approval before anything is written. |

How the teaching skills fit together:

```mermaid
flowchart LR
  A["old slides"] --> I["lecture-ingest<br/>verified transcript"]
  I --> B["lecture-analysis<br/>presentation + didactic review"]
  I --> T["AI tutor<br/>grounding"]
  B --> C["lecture-build<br/>storyline · decisions · plans"]
  S["a syllabus<br/>(from scratch)"] --> C
  C --> D["html-presentations<br/>build · screenshot QA"]
  D --> E["presentation-review<br/>audit + red line, optional"]
  D --> F["lecture hall<br/>presenter view"]
  D --> G["students<br/>offline / SCORM export"]
```

## Install

As a plugin marketplace (recommended):

```
/plugin marketplace add letrplB/prompt-or-perish
/plugin install teaching@prompt-or-perish
/plugin install research@prompt-or-perish
```

Or copy single skills into `~/.claude/skills/` (user level) or a project's `.claude/skills/`:

```bash
git clone https://github.com/letrplB/prompt-or-perish.git
cp -R prompt-or-perish/plugins/teaching/skills/html-presentations ~/.claude/skills/
```

`lecture-build` expects `html-presentations`, `lecture-analysis` and `lecture-ingest` next to it, and `lecture-analysis` runs `lecture-ingest` first; installing the `teaching` plugin gives you all of them. Restart Claude Code after copying skills by hand.

Invoke a skill by slash command (`/paper-review path/to/paper.pdf`) or by describing the job ("review this abstract", "rebuild this lecture as an animated deck"). Each `SKILL.md` documents its arguments, phases and outputs.

## Requirements

- **Claude Code.**
- **Python 3.10+** in a project-local `.venv` for the skills that ship Python scripts (`paper-review`, `paper-miner`, `lecture-analysis`, `lecture-ingest`, `abstract-review`, `exam-solutions`, `docx-forensics`); dependencies are named in each `SKILL.md` or `scripts/requirements.txt`.
- **Node 22+ and Chrome/Chromium** for the `html-presentations` QA and export tools (`CHROME` overrides the browser path).
- **Pandoc + a Chromium-based browser** for the optional PDF export of `lecture-analysis`.

### Optional: paper-retrieval MCP

`paper-review`, `paper-miner` and `session-host` work with Claude Code's built-in web search. They get sharper with a paper-retrieval MCP that exposes `search_papers`, `get_paper_metadata`, `get_full_text` and ideally `get_citation_graph`. Any MCP with that surface works; one is [`@sura_ai/papers`](https://www.npmjs.com/package/@sura_ai/papers) (CrossRef, OpenAlex, Semantic Scholar, CORE):

```bash
claude mcp add papers -- npx -y @sura_ai/papers
```

All its keys are optional: `PAPERS_CONTACT_EMAIL` (polite-pool rate limits), `OPENALEX_API_KEY`, `SEMANTIC_SCHOLAR_API_KEY`, `CORE_API_KEY` (full text). Without such an MCP the skills fall back to web search and say so in their reports.

### Optional: chemistry MCP

For chemistry-heavy use of `paper-review`, `exam-solutions` or `lecture-analysis`, an MCP that resolves compounds, CAS numbers and InChIKeys lets the agents check nomenclature and structures, e.g. [`@sura_ai/chemistry`](https://www.npmjs.com/package/@sura_ai/chemistry) (PubChem):

```json
{
  "mcpServers": {
    "chemistry": {
      "command": "npx",
      "args": ["-y", "@sura_ai/chemistry"],
      "env": { "CHEMISTRY_USER_AGENT": "<your-app-name>/0.1" }
    }
  }
}
```

### Optional: local literature index

If you keep a local notes or literature folder behind a search MCP (anything exposing a `query` tool), the review skills use it for cross-referencing; otherwise that step is skipped.

## Design notes

- **Files you own.** The review skills write plain markdown next to their input; the teaching skills write HTML decks that run offline from a folder. No platform account needed.
- **Agents where it pays.** Per-figure, per-reference, per-question, per-talk, per-lecture work runs in parallel subagents; the orchestrator stays in the main conversation for synthesis and review. Agents are resumed with their full context for corrections rather than respawned.
- **You decide, agents draft.** The heavy skills pause for you between phases (after extraction, after the dispatch plan, before applying edits or writing files).
- **Resumable.** Skills with state write a manifest or review document next to the source, so a partial run picks up where it stopped.
- **Every number from a source or a model.** Mined values carry their verbatim quote and location; decks compute what they show; scientific values are never digitised from curves.
- **Private stays private.** `html-presentations` takes themes and add-ons from folders outside the plugin, so a house design or an integration with your own platform never has to be published with it.

## Related

- [second-brain](https://github.com/letrplB/second-brain) — a folder of atomic markdown claims as a graph the model walks directly.
- [elabftw-rdm](https://github.com/letrplB/elabftw-rdm) and [elabftw-mcp](https://github.com/letrplB/elabftw-mcp) — co-design and enforce a FAIR data schema in the eLabFTW notebook, and the MCP server behind it.
- [chemotion-mcp](https://github.com/letrplB/chemotion-mcp) — an MCP server for the Chemotion ELN.

## Contributing

Issues and PRs welcome. Each skill stands on its own, so a fix to one shouldn't ripple into the others. A new skill goes under the plugin it belongs to (`plugins/<plugin>/skills/<name>/SKILL.md` with `name`, `description`, optional `argument-hint`); keep it working against local files without platform-specific assumptions. Changes are listed in [CHANGELOG.md](./CHANGELOG.md).

## License

MIT, see [LICENSE](./LICENSE). The fonts bundled with the `html-presentations` neutral theme are under the SIL Open Font License (license file next to them).
