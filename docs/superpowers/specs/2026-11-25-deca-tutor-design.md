# DECA Tutor: design

## Intent
Archer competes in DECA **Financial Services Team Decision Making (FTDM)**. The event is scored on a 100-question
Finance Career Cluster exam plus a team case study. He does not know where to start studying. DECA Tutor is a
separate desktop app, built the same way as SAT Tutor (Claude Pro through the Claude Code CLI, no API billing), that
tells him what to study, drills it, and simulates the exam.

## Goals
- Import the DECA sample exam PDF (100 questions, key, rationale, performance-indicator code) with no model call.
- Practice by instructional area, with mastery per area that can always be skipped.
- Timed 100-question mock exam with a score report by area.
- Explain, follow-up chat, tutor styles and mistake reasons, carried over from SAT Tutor.

## Non-goals (this phase)
- The team case-study coach (phase 2, after the exam trainer works).
- Shipping DECA/MBA Research questions inside the installer or sharing them: the items are licensed only for use
  within the exam as a whole. Questions load from files on the student's own machine.
- Other clusters' exams. The pack seam allows them later.

## Anti-goals
- Unofficial questions passed off as official. Any Claude-written question is labeled "practice-style".
- Touching the installed SAT Tutor: separate repo, product name, app id, data folder and ports.

## Constraints
- Runs alongside SAT Tutor. The desktop shell already picks free ports (`availablePort`), and user data lives
  under the product name, so a different product name keeps the two apart.
- SAT Tutor must never be quit, replaced or reloaded while the student is using it.

## Approaches
1. **Fork the repo into `~/dev/deca-tutor`, rename the `sat` module to `exam`, add a DECA pack.** Separate app and
   data, shared history for ideas but not for code. Cost: bug fixes must be copied by hand. *Chosen.*
2. One repo producing two apps from one codebase. Cleaner long term, but a large refactor of a working app
   while the student is relying on it.
3. A DECA mode inside SAT Tutor. Rejected: Archer asked for a separate app.

## Design
- **Pack:** `ExamPack` gets a DECA Finance pack. Domains are the instructional areas (Financial Analysis, Professional
  Development, Financial Management, Emotional Intelligence, Business Law, Risk Management, Operations, Information
  Management, Economics, Customer Relations, Communication, plus the single-question areas). Skills are performance
  indicators, created from the codes found in imported exams (`FI:093`). The `section` field (math/rw) is replaced by
  an optional grouping.
- **Importer:** `deca_exam.py` parses the PDF text layer: numbered stems, lettered choices, the key section (letter,
  rationale, `SOURCE: XX:nnn` line). Deterministic, with a count check (100 questions, 400 choices, 100 keys) and
  a problems list instead of silent drops. Rationale is stored as the official explanation.
- **Practice and mastery:** unchanged logic. Mastery windows are per instructional area; the "needed" bar is
  reviewed because areas with 1 question per exam are not worth a mastery gate.
- **Mock exam:** a new screen. 100 questions drawn to match the exam's area weights, a countdown (length set in
  settings, default 90 minutes until confirmed against the current DECA guide), flag-for-review, no feedback until
  submit, then a report: score, by area, slowest questions, with every miss linked to its explanation.
- **Models:** same routing (Haiku explain, Sonnet chat, Opus only after confirmation).
- **Packaging:** product name "DECA Tutor", its own app id and icon, built with the same Electron recipe.

## Left to the builder
Exact exam length default, choice of the area-weighted draw, naming of the single-question areas, icon.

## Open risks
- The instructional-area prefix meanings come from memory and must be checked against DECA's list.
- One sample exam gives few questions per performance indicator; more PDFs or labeled generated questions are
  needed for real practice.
