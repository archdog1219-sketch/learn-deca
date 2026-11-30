# Learn DECA

**Practice for any DECA career-cluster exam with an AI tutor that runs on the account you already have.**
Finance, Marketing, Hospitality and Tourism, Business Management and Administration, Entrepreneurship, Personal Financial Literacy: you choose your cluster and import your own sample exam.
Free to use, private by design, and everything you do stays on your own computer.

> Learn DECA is an independent study tool made by a student. It is not made, endorsed or sponsored by DECA Inc.
> "DECA" is a trademark of DECA Inc. No DECA exam content is included in this app.

## What you can do

- **Practice with feedback.** Answer questions one at a time, see the right answer straight away, and ask the tutor *why* you were wrong. "I don't know"
  shows the answer and starts the explanation for you.
- **Never lose a miss.** Every question you get wrong, in practice, quizzes or a mock exam, goes into a review queue until you get it right.
- **Take timed mock exams.** The exam's own mix of areas, a 90-minute countdown, flag-for-review, and no peeking until you submit. Then see your score by area
  and go through what you got wrong.
- **Rehearse case studies.** The tutor writes a realistic business case. You write your answer and get scored on four judging criteria, with your own numbers
  checked against the case.
- **Build your own bank.** Import a sample exam PDF for your cluster that you are allowed to use (it is read on your computer, with no AI), or have the tutor write practice
  questions. AI-written questions are labelled and never appear in mock exams.
- **Keep going when your AI plan runs out.** Connect a free helper (a model on your own computer, or a free key) and hints, short explanations and the tutor
  keep working until your plan resets.

## Works for every cluster

Learn DECA is not tied to one exam. In **Settings** you pick your cluster, and the questions you import decide the rest: every DECA question carries a performance-indicator
code (such as `FI:093` or `MP:012`), and the first two letters name its instructional area. The app files each question under its area, and when it meets a code it
has not seen, it creates that area for you (you can rename it). Practice, review, mock exams, progress and the tutor then work for that exam, and the tutor and the
case studies it writes are aimed at your cluster. The Finance and business-core areas come built in; every other cluster's areas appear as you import.

## Get it

Open the **Releases** page and download the file for your computer:

| Your computer | File |
| --- | --- |
| Mac with an Apple chip (2020 or newer) | `Learn-DECA-MacOS-Apple-Silicon-v….dmg` |
| Mac with an Intel chip | `Learn-DECA-MacOS-Intel-v….dmg` |
| Windows | `Learn-DECA-Windows-v…-Setup.exe` (or the `-Portable.zip`) |

Open it and follow the steps. The first time, your computer may warn you that the app is from an unidentified developer, because it is not signed by Apple or
Microsoft. On a Mac, right-click the app, choose **Open**, then **Open** again. On Windows choose **More info**, then **Run anyway**.

The step-by-step setup, including connecting your AI and fixing common problems, is in the **[user guide](docs/USER_GUIDE.md)**.

## How the AI works

Learn DECA does not sell or include an AI. You connect one you already have:

- **Claude** through a Claude Pro or Max plan (via the Claude Code app),
- **ChatGPT** through a ChatGPT Plus or Pro plan (via the Codex app),
- **Grok** through a Grok plan,
- or an **API key** if you prefer to pay per use.

The tutor is told, on every turn, to help only with DECA preparation and never to reveal anything personal about you. Every reply is also scrubbed of email
addresses, folder names on your computer, keys and phone numbers before you see it.

## Privacy and safety

- Your answers, progress and chats are stored on your computer. Nothing is sent to the people who made this app, and there is no tracking.
- Your questions go to the AI provider you chose, and to your helper if you set one up. Do not type other people's personal information into the chat.
- The app's server only answers requests from your own computer, and the installed app has developer tools switched off. Details and how to report a
  problem privately are in [SECURITY.md](SECURITY.md).

## Build it yourself

You need Python 3.11 or newer and Node 22.

```
pip install -e .
python -m learndeca.api.run_server              # the app's server, on 127.0.0.1 only
cd web && npm ci --legacy-peer-deps && npm run dev   # the pages
```

Set `SAT_FAKE_LLM=1` on the server to try everything with canned AI replies and no account.

Tests: `python -m pytest tests/sat tests/api/test_sat_router.py tests/api/test_sat_e2e.py` and `cd web && npx vitest run`.

The desktop installers are built on GitHub's own machines from this source by `.github/workflows/desktop-release.yml`, so each download is exactly what this code
builds. To build one locally, see `apps/desktop`. Contributions are welcome: read [CONTRIBUTING.md](CONTRIBUTING.md) first.

## License

Licensed under the Apache License 2.0. See [LICENSE](LICENSE), [NOTICE](NOTICE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
