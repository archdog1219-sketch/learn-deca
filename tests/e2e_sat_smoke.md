# SAT Tutor: manual smoke checklist

Automated tests cover the whole flow with canned model replies (`tests/api/test_sat_e2e.py`, `web/tests/sat/*`).
These steps need your real accounts, so run them by hand and record the result.

Start the backend **without** `SAT_FAKE_LLM`, then the frontend (see README).

| # | Step | Expect | Result |
| - | ---- | ------ | ------ |
| 1 | Open the app for the first time | You land on **Set up your SAT tutor** | |
| 2 | Connect Claude step | "Signed in to Claude Code." and **Continue** enabled | |
| 3 | Sign out (`claude auth logout`), press **Check again** | A not-signed-in message; **Continue** disabled until you sign in or pick API key | |
| 4 | Choose **Compass Prep** | A prompt appears; **Copy prompt** works | |
| 5 | Paste the prompt into Claude in Chrome (logged in to Compass), starting from the Homework page | Claude returns one ```json block with `"schema": "sat-history/v1"` | |
| 6 | Paste it into **Paste the result here**, press **Check** | "N questions, M misses across K tests"; **Continue** enabled | |
| 7 | Paste something broken | The errors and a **fix prompt** you can send back to Claude in Chrome | |
| 8 | Open **Question bank**, upload a PDF of questions you own, **Preview** | An Opus confirmation first; then "N questions ready"; **Add** saves them | |
| 9 | Diagnostic | Questions appear; after each answer the correct answer shows; explanations only after you press **Explain** | |
| 10 | Press **Explain** on a question | A short explanation on Haiku with typeset math (no raw `^` or `*`) | |
| 11 | Press **Explain deeper** | An Opus confirmation dialog; **Cancel** calls nothing | |
| 12 | **Build my study plan** | An Opus confirmation; then a plan; reloading shows it without asking again | |
| 13 | Practice: **Draw this for me** | A diagram appears on the board next to your own strokes | |
| 14 | Draw on the board, **Ask Claude to look** | Feedback appears; it does not state the final answer | |
| 15 | **Models and usage** | Per-task models, "asks first" on Opus rows, token usage per model | |
| 16 | Set "Use one model for everything" to Haiku and explain a question | The usage meter counts it under haiku | |

Known limits: the Compass prompt is generic (no site-specific hints yet); scanned PDFs are read one page per model call.
