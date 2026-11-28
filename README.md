# Learn DECA

A study app for the **Finance career cluster exam** used in DECA competitive events (the one used for Financial Services Team Decision
Making, Financial Consulting, Business Finance and Accounting Applications). It tutors with Claude, runs on your
**Claude Pro or Max subscription** (through your own signed-in Claude Code, no API billing) and keeps your
progress on your own computer.

Built as a slimmed-down fork of [HKUDS/DeepTutor](https://github.com/HKUDS/DeepTutor) (Apache-2.0). See [Attribution](#attribution).

> **Not affiliated with DECA Inc.** Learn DECA is an independent, unofficial study tool made by a student. "DECA" is a
> trademark of DECA Inc. The logo is original. No DECA exam content is included: you bring your own sample exam.

## What it does

- **Imports a DECA sample exam PDF in code, with no Claude usage.** Each question is filed by exam area, keeps its
  official rationale, and shows the performance indicator it tests. The PDF is read from your own computer; the
  exam's questions are licensed to you by MBA Research Center and are never shipped in the app.
- **Progress view.** Your accuracy by exam area and the pattern in the questions you miss.
- **A mastery roadmap.** Work through each exam area, take a checkpoint after every few areas, and finish a group
  with a test. Skip or jump to any area at any time.
- **Timed mock exam.** The exam's own area mix, a countdown, flag-for-review, no feedback until you submit, then a
  score by area with every miss listed.
- **Explanations and a tutor chat.** After each answer you see right or wrong, the official rationale, and can ask
  Claude for an explanation in four tutor styles and then keep asking follow-up questions about it. "I don't know"
  reveals the answer and opens the explanation for you.
- **Why you missed it.** Tag each miss (misread, careless, concept, time, guess) and see the pattern.

## Install

Download the installer for your computer from the project's Releases page, open it, and sign in to Claude Code once
(`claude`, then `/login`) if you have not already. The app needs a Claude Pro or Max subscription (or an API key in
Settings) for explanations and chat. Everything else works offline.

## Which AI it uses

Pick one in Settings (or the first-run setup). No API key is needed for the first three:

- **Claude**, through your Claude Pro or Max subscription (the Claude Code app, signed in with `claude` then `/login`).
- **ChatGPT**, through your ChatGPT subscription (install Codex with `npm i -g @openai/codex`, then `codex login`).
- **Grok**, through your Grok subscription (install xAI's Grok CLI, then `grok login`). It can't read picture questions.
- **API keys** for Anthropic, OpenAI and other providers, if you would rather pay per use. The chat window also supports
  many OpenAI-compatible providers in Settings, Language models.

Whichever model is connected is told, on every turn, that this app is for DECA preparation only.

## Token use

A chat message used to cost about 10,000 tokens of your plan before the model said a word, almost all of it menus for tools
a DECA tutor never uses. Learn DECA keeps the prompt small: one tool, a two-line loop instruction, the DECA scope, no
generated chat titles or "ideas for you" suggestions, and the Claude connection runs with its own environment notes and
command lists switched off. Set `DECA_ALL_TOOLS=1` (full tool set), `DECA_LLM_TITLES=1` or `NEXT_PUBLIC_DECA_IDEAS=1` to
turn any of those back on. The "answer first, no preamble" reply rule follows the spirit of
[ponytail](https://github.com/DietrichGebert/ponytail) (MIT), rewritten for tutoring and applied to every connected model.

## Privacy and security

- Your answers, progress and chats are stored on your computer only (in the app's data folder). Nothing is sent to us.
- Questions and answers you ask the tutor go to Claude (Anthropic) through your own Claude Code login or API key.
  Do not put anyone else's personal information into the chat.
- The app's local server only accepts requests from this computer and from the app itself. See [SECURITY.md](SECURITY.md)
  for how to report a problem.

## Run it from source

```
python -m deeptutor.api.run_server      # backend
cd web && npm run dev                   # UI
```

Set `SAT_FAKE_LLM=1` on the backend to try everything with canned replies (no Claude usage). Tests:
`python -m pytest tests/sat tests/api/test_sat_router.py tests/api/test_sat_e2e.py` and `cd web && npx vitest run`.

Area names (Financial Analysis, Professional Development, ...) are inferred from the two-letter codes in the exam's
performance indicators, because the exam does not print them. Check them against DECA's current blueprint.

## Attribution

Derived from DeepTutor by HKUDS, licensed under Apache-2.0 (see `LICENSE` and `THIRD_PARTY_NOTICES.md`). This fork keeps the chat
engine, model-provider layer (including the Claude Code provider) and settings, hides unrelated features by default
(`DEFAULT_DISABLED_MODULES` in `deeptutor/modules/catalog.py`; set `SAT_ENABLE_ALL_MODULES=1` to restore them), and adds the SAT modules above.
The original README is kept at `docs/DEEPTUTOR_README.md`.
