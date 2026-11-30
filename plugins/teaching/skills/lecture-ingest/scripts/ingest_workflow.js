export const meta = {
  name: 'lecture-ingest',
  description: 'Turn lecture chapters (rendered slides + high-resolution tiles) into a verified slide transcript, and optionally a chapter document: extract, verify, repair, synthesize, check.',
  phases: [
    { title: 'Extract', detail: 'parallel slide-batch vision extraction (full page + tiles)' },
    { title: 'Verify', detail: 'adversarial fidelity check of the transcript on dense and handwritten slides' },
    { title: 'Repair', detail: 'apply verifier findings to the slide transcript' },
    { title: 'Chapter', detail: 'optional: compose the chapter document from the verified transcript and check it' },
  ],
}

// Optional fast path for the lecture-ingest skill; the default path runs the same stages with Agent calls.
// args = {
//   chapters: [ { chapter, title, pagesDir, transcriptDir, outMd?, nPages, denseSlides: [] } ],   // no outMd = transcript only
//   batchSize?: 6,
//   vars: { COURSE, LANGUAGE, SLIDE_WORD, SUBJECT_TERMS, POLICY, VOICE, FORMAT },   // from the chosen profile
//   prompts: { extract, verify, repair, synth?, check? },                           // the templates of references/prompts.md
// }
const A = (typeof args === 'string') ? JSON.parse(args) : (args || {})
for (const k of ['chapters', 'vars', 'prompts']) if (!A[k]) throw new Error(`ingest_workflow: args.${k} required`)
if (!A.chapters.length) throw new Error('ingest_workflow: args.chapters[] is empty')
for (const k of ['extract', 'verify', 'repair']) if (!A.prompts[k]) throw new Error(`ingest_workflow: args.prompts.${k} required`)
if (A.chapters.some((c) => c.outMd) && !(A.prompts.synth && A.prompts.check)) throw new Error('ingest_workflow: chapters with outMd need prompts.synth and prompts.check')
const BATCH = A.batchSize || 6
const pad = (n) => String(n).padStart(3, '0')

function fill(template, ch, extra = {}) {
  const v = {
    ...A.vars, CHAPTER: ch.chapter, TITLE: ch.title, PAGES_DIR: ch.pagesDir, TRANSCRIPT_DIR: ch.transcriptDir, OUT_MD: ch.outMd || '', ...extra,
  }
  return template.replace(/\{\{([A-Z0-9_]+)\}\}/g, (m, k) => (k in v ? String(v[k]) : m))
}

const SLIDE_SCHEMA = {
  type: 'object',
  required: ['batch', 'slides_done', 'confidence'],
  properties: {
    batch: { type: 'string' }, slides_done: { type: 'integer' }, file_written: { type: 'string' },
    handwriting_slides: { type: 'array', items: { type: 'integer' } },
    unreadable: { type: 'array', items: { type: 'string' } },
    confidence: { type: 'string', enum: ['high', 'medium', 'low'] },
  },
}
const VERIFY_SCHEMA = {
  type: 'object',
  required: ['slide', 'faithful', 'issues'],
  properties: {
    slide: { type: 'integer' }, faithful: { type: 'boolean' },
    issues: { type: 'array', items: { type: 'string' } },
    severity: { type: 'string', enum: ['none', 'minor', 'major'] },
  },
}
const CHECK_SCHEMA = {
  type: 'object',
  required: ['complete', 'issues'],
  properties: {
    complete: { type: 'boolean' },
    issues: { type: 'array', items: { type: 'object', properties: { slide: { type: 'integer' }, kind: { type: 'string' }, detail: { type: 'string' } } } },
  },
}

const results = await pipeline(
  A.chapters,

  // 1 · extract: parallel batches within the chapter
  async (ch) => {
    const batches = []
    for (let s = 1; s <= ch.nPages; s += BATCH) batches.push([s, Math.min(s + BATCH - 1, ch.nPages)])
    const ex = await parallel(batches.map(([lo, hi]) => () =>
      agent(fill(A.prompts.extract, ch, { LO: lo, HI: hi, LO3: pad(lo) }), { label: `extract ${ch.chapter} ${lo}-${hi}`, phase: 'Extract', schema: SLIDE_SCHEMA })))
    const ok = ex.filter(Boolean)
    const handwriting = [...new Set(ok.flatMap((r) => r.handwriting_slides || []))].sort((a, b) => a - b)
    log(`${ch.chapter}: ${ok.length}/${batches.length} batches · handwriting [${handwriting.join(', ')}]`)
    return { ch, batches_ok: ok.length, batches_total: batches.length, handwriting }
  },

  // 2 · verify the transcript: dense and handwritten slides in parallel
  async (prev) => {
    const { ch, handwriting } = prev
    const targets = [...new Set([...(ch.denseSlides || []), ...handwriting])].sort((a, b) => a - b)
    const verdicts = (await parallel(targets.map((n) => () =>
      agent(fill(A.prompts.verify, ch, { N: n, N3: pad(n) }), { label: `verify ${ch.chapter} p${n}`, phase: 'Verify', schema: VERIFY_SCHEMA })))).filter(Boolean)
    return { ...prev, verdicts }
  },

  // 3 · repair the transcript, only when something is actionable
  async (prev) => {
    const { ch, verdicts } = prev
    const actionable = verdicts.filter((v) => !v.faithful || v.severity === 'major' || v.severity === 'minor')
    const repair = actionable.length
      ? await agent(fill(A.prompts.repair, ch, { FINDINGS: JSON.stringify(actionable, null, 1) }), { label: `repair ${ch.chapter}`, phase: 'Repair' })
      : 'skipped (no actionable findings)'
    return { ...prev, actionable, repair }
  },

  // 4 · optional chapter document from the verified transcript, then a text-against-text check
  async (prev) => {
    const { ch } = prev
    let chapterDoc = 'not requested'
    if (ch.outMd) {
      await agent(fill(A.prompts.synth, ch), { label: `synth ${ch.chapter}`, phase: 'Chapter' })
      const check = await agent(fill(A.prompts.check, ch), { label: `check ${ch.chapter}`, phase: 'Chapter', schema: CHECK_SCHEMA })
      const issues = (check && check.issues) || []
      if (issues.length) {
        await agent(
          `Apply these findings to ${ch.outMd} in place. The slide transcript ${ch.transcriptDir}/batch-*.md is ground truth: restore dropped content, copy numbers and claims exactly from it, mark or remove additions the profile does not allow. Do not rewrite anything else.\n\nFINDINGS:\n${JSON.stringify(issues, null, 1)}\n\nReturn a short list of the edits.`,
          { label: `fix ${ch.chapter}`, phase: 'Chapter' })
      }
      chapterDoc = issues.length ? `written, ${issues.length} check finding(s) applied` : 'written, check clean'
    }
    return {
      chapter: ch.chapter, transcript: ch.transcriptDir, batches: `${prev.batches_ok}/${prev.batches_total}`,
      handwriting_slides: prev.handwriting, verified: prev.verdicts.length,
      major_findings: prev.verdicts.filter((v) => v.severity === 'major' || v.faithful === false),
      repair_summary: prev.repair, chapter_doc: chapterDoc, outMd: ch.outMd || null,
    }
  },
)

return { chapters_done: results.filter(Boolean).length, results: results.filter(Boolean) }
