# Learn DECA

A study app for the **Finance career cluster exam** used in DECA competitive events (the one used for Financial Services Team Decision
Making, Financial Consulting, Business Finance and Accounting Applications). It tutors with the AI account you already have (Claude, ChatGPT or Grok), and keeps your
progress on your own computer. The app itself is free.

Built as a slimmed-down fork of [HKUDS/DeepTutor](https://github.com/HKUDS/DeepTutor) (Apache-2.0). See [Attribution](#attribution).

> **Not affiliated with DECA Inc.** Learn DECA is an independent, unofficial study tool made by a student. "DECA" is a
> trademark of DECA Inc. The logo is original. No DECA exam content is included: you bring your own sample exam.

## What it does

- **Practice that remembers.** Questions come from your own question bank, filed by exam area and performance indicator. After each answer you see
  the right answer, the official rationale if there is one, and can ask the tutor *why you were wrong*. "I don't know" shows the answer and
  starts the explanation for you.
- **Review misses.** Every question you miss, in practice, quizzes or a mock exam, comes back until you answer it right.
- **A mastery roadmap and area tests.** Work through each exam area, with checkpoints and a test at the end of a group.
- **Timed mock exam.** The exam's own area mix, a 90-minute countdown, flag-for-review, no feedback until you submit, then a score by area and
  a review of what you got wrong (with the skipped ones a click away). Mocks use only questions from sample exams, never AI-made ones.
- **Case study coach.** The tutor writes a realistic case, you write your answer, and it scores you on four judging criteria, checks your
  own numbers against the case, and shows what a strong team would have spotted. The rubric is our own reconstruction, not DECA's official one.
- **Make more questions.** The tutor writes new exam-style questions in an area you choose. Each is checked, labelled **AI-made**, and can be removed.
- **Browse your bank.** Search it, filter by area or by AI-made, and remove AI-made questions.
- **Why you missed it.** Tag each miss (misread, careless, concept, time, guess) and see the pattern.
- **A free helper model.** Hints and short explanations can run on a free or local model (Ollama on your computer, or a free Gemini, Groq or NVIDIA
  key), and when your AI plan runs out the helper keeps you studying until it resets.

## Your question bank starts empty

Learn DECA does **not** ship any DECA exam content. The questions in an official sample exam belong to their publishers. To fill your bank, open
**Question bank** and import a sample exam PDF you have the right to use (it is read on your own computer, with no AI), and/or use
**Make more questions** to have the tutor write practice questions. The tutor and case studies work without an imported exam.

## Install

**New here? Read the [user guide](docs/USER_GUIDE.md)** for step-by-step setup, connecting your AI and troubleshooting.

Go to the **Releases** page on the right of this repository and download the file for your computer:

| Your computer | Download |
| --- | --- |
| Mac with Apple chip (2020 or newer) | `Learn-DECA-MacOS-Apple-Silicon-v….dmg` |
| Mac with an Intel chip | `Learn-DECA-MacOS-Intel-v….dmg` |
| Windows | `Learn-DECA-Windows-v…-Setup.exe` (or the `-Portable.zip`) |

Open it and follow the steps. You do not need Python, Node or any developer tools. The first time you open the app, your computer may warn you that it
is from an unidentified developer, because the installers are not signed by Apple or Microsoft:
**Mac:** right-click the app, choose *Open*, then *Open* again. **Windows:** choose *More info*, then *Run anyway*.
The installers are built automatically on GitHub from this repository's source (see `.github/workflows/desktop-release.yml`), so what you download
is what the code here builds. Then pick your AI in the first-run setup.

## Build it yourself

You need Python 3.11 or newer and Node 22. From the repository folder:

```
pip install -e .
python -m deeptutor.api.run_server      # the app's server, on 127.0.0.1 only
cd web && npm ci --legacy-peer-deps && npm run dev      # the pages
```

To build the desktop installer, see `apps/desktop` (it needs your own signing key; none is included). Set `SAT_FAKE_LLM=1` on the server to try everything
with canned AI replies and no account. Tests: `python -m pytest tests/sat tests/api/test_sat_router.py tests/api/test_sat_e2e.py` and `cd web && npx vitest run`.

## Which AI it uses

Pick one in Settings (or the first-run setup). No API key is needed for the first three:

- **Claude**, through your Claude Pro or Max subscription (the Claude Code app, signed in with `claude` then `/login`).
- **ChatGPT**, through your ChatGPT subscription (install Codex with `npm i -g @openai/codex`, then `codex login`).
- **Grok**, through your Grok subscription (install xAI's Grok CLI, then `grok login`). It can't read picture questions.
- **API keys** for Anthropic, OpenAI and other providers, if you would rather pay per use. The chat window also supports
  many OpenAI-compatible providers in Settings, Language models.

Whichever model is connected is told, on every turn, that this app is for DECA preparation only, and never to reveal anything personal about you. Every reply is also
scrubbed of email addresses, home folder names, keys and phone numbers before you see it.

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

Area names (Financial Analysis, Professional Development, ...) are inferred from the two-letter codes in the exam's
performance indicators, because the exam does not print them. Check them against DECA's current blueprint.

## Attribution

Derived from DeepTutor by HKUDS, licensed under Apache-2.0 (see `LICENSE` and `THIRD_PARTY_NOTICES.md`). This fork keeps the chat
engine, model-provider layer (including the Claude Code provider) and settings, hides unrelated features by default
(`DEFAULT_DISABLED_MODULES` in `deeptutor/modules/catalog.py`; set `SAT_ENABLE_ALL_MODULES=1` to restore them), and adds the DECA modules above.
The original README is kept at `docs/DEEPTUTOR_README.md`.
