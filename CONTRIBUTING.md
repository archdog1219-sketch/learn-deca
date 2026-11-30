# Contributing to Learn DECA

Thank you for helping. Learn DECA is a small project, so a short, clear report or a focused pull request is the best way to help.

## Report a problem or suggest something

Open an issue and choose the template that fits. Say what you did, what you expected and what happened. For a bug, include your app version (shown in
the app under Settings, About) and your computer (Mac or Windows). Remove anything personal from logs before you attach them.

**Security problems:** do not open a public issue. Use the **Security** tab, then **Report a vulnerability**. See [SECURITY.md](SECURITY.md).

## Change the code

1. Fork the repository and make a branch.
2. Set up as described under "Build it yourself" in the [README](README.md).
3. Make one focused change. Add or update a test for it.
4. Run the tests: `python -m pytest tests/sat tests/api/test_sat_router.py tests/api/test_sat_e2e.py` and, for changes in `web/`, `cd web && npx vitest run`.
5. Open a pull request that says what changed and why.

## Ground rules

- **No exam content.** Never add questions, answer keys or rationales from DECA or any publisher to the repository. Tests use made-up questions.
- **No secrets or personal details.** No keys, tokens, real email addresses or paths from your own computer, in code, tests or commit messages. Use
  made-up names such as `jane.doe`. The repository blocks pushes that contain secrets, and `scripts/prepublish-check.sh` checks for the rest.
- **Keep students' data private.** Nothing the app stores should leave the computer unless the student sends it to their own AI provider.
- **Keep the tutor on topic.** The tutor is for DECA preparation only.

By contributing you agree your work is licensed under the project's license (Apache License 2.0). Everyone taking part is expected to follow the
[Code of Conduct](CODE_OF_CONDUCT.md).
