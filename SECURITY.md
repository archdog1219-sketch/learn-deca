# Security

Learn DECA is a desktop app that runs a small server on your own computer and talks to Claude through your own login.

## Reporting a problem

Please report security issues privately: open the repository's **Security** tab and choose **Report a vulnerability**.
Do not open a public issue for a vulnerability. You should hear back within a week.

## What the app does to stay safe

- **The server stays on your computer.** It listens on `127.0.0.1` only.
- **Websites cannot reach it.** Every request, including WebSocket connections, is refused if its `Host` is not a local
  name (this stops DNS rebinding) or if it carries an `Origin` that is not this computer (this stops a website you have
  open from sending requests or opening a chat connection). Tools like `curl` send no `Origin` and still work.
- **No developer tools in the installed app.** The shortcuts and the right-click "Inspect" are switched off, and the window refuses to embed pages, open
  other windows or go anywhere but its own pages. The server adds security headers to every page.
- **The window is locked down.** Electron runs with `contextIsolation` and `sandbox` on and `nodeIntegration` off. It only
  navigates to its own pages; other links open in your normal browser. Only the app's own window may use the few
  desktop commands it exposes. The Electron features that let a local attacker run code as the app (`RunAsNode`,
  `NODE_OPTIONS`, `--inspect`) are switched off in release builds.
- **No telemetry.** The app does not send usage data anywhere. Chat goes to Claude (Anthropic) through your own Claude
  Code login or API key and nowhere else.
- **The tutor cannot run commands.** The Claude connection runs with no tools, no plugins and no settings files, and the
  shell-execution tool needs a sandbox that is not configured here.
- **Uploads are handled safely.** Uploaded PDFs go to a private temporary folder under a sanitised file name.
- **Your AI keys are kept private.** A helper-model key is saved in a file only your user account can read, is never sent
  back to the web page, never written to logs, and is only ever sent over https (or to a server on your own computer).
- **A helper model sees your prompts.** If you set up a free hosted helper (Gemini, Groq, NVIDIA, OpenRouter), the hints
  and explanations it answers are sent to that company, and some free tiers let them use prompts to improve their
  products. Use Ollama on your own computer if that matters to you.
- **You can check a download.** Installers are built by this repository's automated build on GitHub's machines, with a published checksum and a build
  attestation for each file, so you can confirm a file is what the code here produces (see the user guide).
- **Releases are clean.** No exam content, personal data, API keys or signing keys are in the repository, and installers
  are built from it. Secret scanning and CodeQL run on the repository, and Dependabot watches the dependencies.

## What this does not protect against

Be honest with yourself about these:

- **Other programs running as you.** Anything already running on your computer under your account can talk to the local
  server (there is no password), just as it could read your files. The app protects you from websites, not from malware
  that is already on the machine.
- **Your data is not encrypted at rest.** Progress, chats and imported questions are stored as ordinary files in the app's
  data folder. Use full-disk encryption (FileVault) if the computer could be lost.
- **The installer is not signed by Apple.** macOS will warn on first open. Check the download came from this repository's
  Releases page and compare its checksum with the one published there.
- **Prompt injection.** A hostile document you import could try to steer the tutor's text. It cannot run commands or read
  your files, but treat answers with the same care you would any AI output, and do not paste secrets into the chat.

## Known issues we are tracking

- Some bundled front-end libraries for features that are switched off in this build (diagrams, whiteboard) have unresolved
  advisories that need a major-version upgrade. They are not used by the exam features.
- `python-jose` and `ecdsa` (used only if you turn on multi-user sign-in, which is off by default) have no fixed release
  yet, and `PyPDF2` is end-of-life. They are not reachable in the default single-student setup.

## Maintainers: before each release

1. Run the tests and `pip-audit` / `npm audit`.
2. Scan the tree for secrets (`detect-secrets`, or GitHub secret scanning) and confirm `git ls-files` contains no `.pem`
   private key, `.env`, database, exam PDF or personal seed.
3. Publish from a repository without personal commit history, and turn on GitHub's secret scanning, push protection,
   private vulnerability reporting and branch protection for `main`.
