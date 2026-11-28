# SAT Tutor — Design

Status: draft for approval. Date: 2026-11-23.

## Intent and why

A study app for the digital SAT, built as a slimmed fork of HKUDS/DeepTutor
(Apache 2.0). It tutors with Claude models, runs on a student's Claude Pro
subscription (not only API billing), and personalizes study from the
student's own past practice results. The author (Archer) is the first user, but
the app is for **any student**: nothing is hard-coded to one person or one prep
company. A DECA-cluster-exam version follows later, so SAT-specific content
must live in a swappable "exam pack", not scattered through the engine.

## Goals

1. **First-run setup wizard**: connect Claude, choose history source
   (Compass Prep / Bluebook / none), import it, run a diagnostic.
2. **History import** that turns past practice into structured data
   (see Import). Universal, not tied to one site.
3. **Diagnostic + skill map**: per-domain/skill mastery estimate from the
   import and a short diagnostic; the study plan is derived from it.
4. **Practice loop**: one question at a time, immediate correct answer and
   an explanation after each answer.
5. **Correct math formatting everywhere**: all math is typeset (LaTeX/KaTeX),
   never raw text like `(x*2x)^2 = y`.
6. **Collaborative whiteboard**: Claude draws diagrams/graphs for hard
   problems; the student draws on the same canvas; Claude sees the
   student's strokes.
7. **Question bank**: SAT questions the student can load from uploaded PDFs
   (and later, other sources), organized by section/domain/skill/difficulty.
8. **Model interchangeability**: Haiku / Sonnet / Opus (and API-key
   providers) selectable per task type.
9. **Low token usage** while keeping every feature viable.

## Non-goals

- DECA content (later; only keep the exam-pack seam clean).
- Multi-user admin, IM channels, books, video lessons, Partners, deep
  research and other DeepTutor surfaces unrelated to SAT study.
- Tracking upstream DeepTutor releases (slim fork, see Approaches).
- Fetching College Board / Bluebook questions ourselves. Content comes
  from what the student uploads.
- Storing prep-site passwords. The app never sees them.

## Anti-goals (failures even if it "works")

- Raw/ASCII math shown to the student.
- A tutor that dumps the answer before the student attempts.
- Burning Pro-plan usage on work code can do (grading, formatting checks).
- Import that silently drops or guesses data without showing a preview.

## Constraints

- **Pro subscription** is used only by driving the student's own logged-in
  Claude Code CLI (DeepTutor's existing `claude_code_provider`). We do not
  extract or reuse OAuth tokens in our own client (against Anthropic's
  terms). Subscription usage limits and CLI latency apply. API-key
  providers remain available as an alternative.
- Local-first: runs on the student's machine; data stays local.
- Question content is user-supplied PDFs; copyright stays with the student's
  own materials, nothing is redistributed.

## Approaches considered

**Compass history import**
1. Claude browses the student's account in an app-launched browser. Closest to
   the original ask, but fragile and needs the real site to build.
2. **Chosen:** student-assisted import (uploads) plus a copy/paste handoff
   through Claude in Chrome (below). Works for any prep company and survives
   site changes. A direct Compass connector can be added later (needs the
   real link); a browser extension is deferred.

**Codebase strategy**
1. **Chosen: slim fork.** Keep the engine (chat loop, providers,
   question bank, math rendering, settings); delete or hide everything else.
   Smaller, comprehensible, testable. Cost: no upstream merges.
2. Thin SAT layer on full DeepTutor: less upfront work, but a huge
   unfamiliar surface and upstream-change risk.
3. Fresh app: cleanest, but rebuilds streaming chat/bank/providers.

## Design

### Repo and structure
Fork to `~/Documents/sat-tutor`. Remove unrelated features in stages
(each stage leaves the app running and tests green). SAT logic goes in a new
module `sat/` (backend) and `web/.../sat/` (frontend) behind an `ExamPack`
interface (sections, domains, skills, question schema, diagnostic blueprint,
prompt pack). SAT is the first pack; DECA later is a second pack.

### First-run wizard
Steps: (1) connect Claude: detect Claude Code CLI login, else offer API key;
(2) pick source: Compass Prep / Bluebook / other / none; (3) import
(below); (4) diagnostic; (5) show skill map and starter plan.

### Import (universal pipeline)
Single schema, `sat-history/v1`, JSON:
`source`, `exported_at`, and a list of attempts, each with `test_or_set`,
`date`, `section` (RW/Math), `domain`, `skill`, `difficulty` (if known),
`question_text` (if captured), `student_answer`, `correct_answer`,
`correct` (bool), `time_seconds` (if known).
Two producers, one consumer:
- **Copy/paste handoff.** The app shows a copyable prompt per source
  (Compass, Bluebook, generic). The student pastes it into Claude in Chrome
  while logged in; Claude walks the pages and returns one `sat-history/v1`
  JSON block; the student pastes it back. The prompt pins the schema, says
  to mark unknown fields `null` rather than guess, and to work in batches
  if long.
- **Uploads** (PDF/screenshots) parsed with a vision-capable model into the
  same schema (the only import path that costs model tokens).
The consumer validates deterministically (schema + sanity checks), shows a
preview ("142 questions, 6 tests, 38 misses"), and on malformed input shows
a short fix-it prompt for the student to send back to Claude in Chrome.
Partial data is accepted with a clear "what's missing" note.
Prompt wording for Compass is generic until the real link arrives; refine then.

### Diagnostic and skill map
Skill map is **computed in code** from import + diagnostic results
(per-skill accuracy, recency-weighted, with a confidence value from
attempt count). Diagnostic is a short adaptive set drawn from the bank
(fixed blueprint covering all domains; extra items in weak/low-confidence
skills). The study plan is produced by one Opus call from the compact skill
map (not raw history), then cached and only regenerated on request or after
enough new data.

### Practice loop
Question from bank -> student answers -> **graded in code** (the bank holds
the key) -> correct answer shown -> explanation. The explanation is generated
lazily after the answer, by Haiku/Sonnet by default, and **cached per
question** (plus a note on the student's chosen wrong answer when relevant)
so repeat views cost nothing. "Explain deeper" escalates model and can open
the whiteboard. Each answer updates the skill map.

### Math formatting
- Tutor/system prompts require LaTeX for all math; question schema stores
  math as LaTeX.
- A deterministic **math linter** runs on every model output before display:
  detects raw math patterns (`*` between operands, `^` outside LaTeX,
  `sqrt(`, `/` fractions inline, bare `x^2`) and either auto-wraps simple
  cases or triggers one cheap Haiku rewrite.
- Frontend renders with KaTeX (already in DeepTutor); bank PDFs imported
  with math converted to LaTeX at import time and spot-checked in preview.

### Whiteboard
- Embedded Excalidraw canvas (MIT, easy to embed) in a side panel next to
  the question.
- Claude -> board: Claude emits a compact diagram spec (shapes, labeled
  points, function plots, number lines, geometry figures) through a tool; a
  deterministic renderer turns it into Excalidraw elements. Claude does not
  author raw Excalidraw JSON (token-heavy and error-prone).
- Student -> Claude: on request ("check my work" or on send), the board is
  exported as a downscaled PNG plus a short text summary of element
  changes and attached to the next message. Snapshots are never sent
  automatically each turn.
- Board state persists per question session.

### Question bank
Reuse DeepTutor's question bank, re-schema'd for the SAT: section, domain,
skill, difficulty, stem (LaTeX), choices or grid-in, key, source tag. PDF
upload -> parse to schema (vision model, batched, results cached and
previewed for correction before saving). Student can tag/fix a mis-parsed
item. Bank can also hold Claude-generated practice items (flagged
"generated", lower trust) for skills where the bank is thin.

### Model routing and token budget
Routing table (editable in Settings, per task type), default:

| Task | Default model |
|---|---|
| Grading, math lint rewrite, formatting, import validation | none (code) / Haiku |
| Standard explanations, short hints | Haiku or Sonnet |
| Tutor chat, whiteboard diagrams | Sonnet |
| Study-plan build, hard-problem deep explanation, import-from-PDF parsing of messy pages | Opus (user-confirmable) |

Interchangeability: model selected per task through the existing provider
layer (Claude Code CLI model alias or API model id); the student can pick one
model for everything or override per task. Settings show a plain
usage-cost hint per tier.

Token-saving rules: grade/analyze/skill-map in code; cache explanations and the
plan; send the compact skill map not raw history; keep conversation memory as
a rolling summary with a hard context budget; trim system prompts to the
active exam pack and mode; send whiteboard images only on demand and
downscaled; batch bank-parsing calls; show a running token/usage counter in
the UI.

## Left to the builder (my calls, adjustable)

- Exact removal order of DeepTutor features; keep list = chat loop, provider
  layer + Claude Code provider, settings, question bank, KaTeX rendering,
  session store. Verify each dependency before deleting.
- Whether the Claude Code provider currently exposes per-call model choice
  (alias flag); if not, add it. **Verify first.**
- Diagnostic length and adaptivity rule; skill-map scoring formula
  (start simple: recency-weighted accuracy with Bayesian shrinkage).
- SAT domain/skill taxonomy: use College Board's published digital-SAT
  domains and skills as the pack's list.
- Test strategy: unit tests for schema validation, linter, skill map, grading;
  import fixtures from sample JSON; no live-model calls in CI.
- Frontend stack stays Next.js + Tailwind as in DeepTutor.

## Open items needing the user later

- Real Compass Prep link, to tune its prompt and optionally add a direct
  connector.
- The actual question-bank PDFs (the existing `~/Documents/Bluebook.pdf` is
  32 KB, so it appears to be a stub, not a bank).
