# Notes for AI coding agents working on Learn DECA

- The Python package is `learndeca/` (server, tutor, exam features in `learndeca/sat/`, routes in `learndeca/api/routers/sat.py`). The web app is `web/`
  (exam screens in `web/features/sat/`). The desktop shell is `apps/desktop/`.
- Run the tests before you finish: `python -m pytest tests/sat tests/api/test_sat_router.py tests/api/test_sat_e2e.py` and `cd web && npx vitest run`.
  Write the test first. Some unrelated upstream tests fail on a clean checkout; compare against `git stash` before blaming your change.
- Never commit exam content, secrets, real email addresses, or paths from a developer's computer. Run `scripts/prepublish-check.sh` before publishing.
- Students' words go to their own AI provider only. Do not add tracking or any call to a server we run.
- More background for developers is in `docs-for-dev/`.
