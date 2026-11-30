# Learn DECA: user guide

Learn DECA helps you prepare for DECA exams in any career cluster (Finance, Marketing, Hospitality and Tourism, Business Management and Administration, Entrepreneurship and more). It is free. It uses the AI account you already have, and keeps everything you do on your own computer.

## 1. Install

1. Open this project's **Releases** page and download the file for your computer:
   - **Mac with an Apple chip:** `Learn-DECA-MacOS-Apple-Silicon-v….dmg`
   - **Mac with an Intel chip:** `Learn-DECA-MacOS-Intel-v….dmg`
   - **Windows:** `Learn-DECA-Windows-v…-Setup.exe` (or the `-Portable.zip` if you can't install programs)
   Not sure which Mac you have? Apple menu, then *About This Mac*: "Apple M1/M2/M3…" means Apple chip; "Intel" means Intel.
2. **Mac:** open the `.dmg` and drag Learn DECA into *Applications*. The first time, right-click the app, choose **Open**, then **Open** again.
   **Windows:** run the Setup file. If Windows says it protected your PC, choose **More info**, then **Run anyway**.
   These warnings appear because the app is not signed by Apple or Microsoft. They are expected.
3. The first launch unpacks the app and takes a minute. Later launches are quicker.

**Check your download (optional, recommended).** Each release lists a checksum file next to the installers. On a Mac, open Terminal in your Downloads folder and run
`shasum -a 256 <the file you downloaded>`; on Windows run `Get-FileHash <the file>` in PowerShell. The long code must match the one in the release's
`SHA256SUMS` file. If you use GitHub's command-line tool you can also run
`gh attestation verify <the file> --repo archdog1219-sketch/learn-deca` to confirm the file was built by this project's own automated build.

To update, download the newest installer and install it over the old one. Your progress is kept.

## 2. Choose your AI (once)

Learn DECA does not include an AI. It borrows yours. Open **Your AI** at the top and choose one:

| If you have… | Choose | One-time setup |
| --- | --- | --- |
| A Claude Pro or Max plan | **Claude** | Install Claude Code, open a terminal, type `claude`, then `/login` |
| A ChatGPT Plus or Pro plan | **ChatGPT** | `npm i -g @openai/codex`, then `codex login` |
| A Grok plan | **Grok** | Install xAI's Grok app, then `grok login` (it cannot read picture questions) |
| An API key from Anthropic, OpenAI or similar | **An API key** | Paste the key in Settings |

Everything except the tutor, explanations and question-writing works with no AI at all.

**Keep studying when your plan runs out.** Under *Your AI*, open **Save your AI plan** and pick a free helper: Ollama (runs on your computer, free and private),
or a free Gemini, Groq or NVIDIA key. Click **Test it**, then **Save**. Hints and short explanations then use the helper, and if your plan runs out the helper
takes over until it resets. A hosted helper (Gemini and the others) receives the text of your questions, so use Ollama if that matters to you.

## 3. Choose your cluster

Open **Your AI** at the top, then **Your DECA cluster**, and pick the cluster you are preparing for (or type another event's name). The tutor, the practice questions it writes and the case
studies then aim at your exam.

## 4. Fill your question bank

The app starts with no exam questions, because the questions in DECA sample exams belong to their publishers. Two ways to get questions:

- **Import a sample exam you have the right to use.** Go to **Question bank**, choose the PDF for your cluster and add it. It is read on your own computer, with no AI.
  Every question's performance-indicator code (such as `MP:012`) names its exam area. Areas the app has not seen before are created for you and listed under **Name your exam areas**: rename them
  (for example MP to Market Planning) so you and the tutor can tell them apart.
- **Make more questions.** On **Question bank**, choose an exam area and how many, then **Make questions**. The tutor writes exam-style questions.
  They are labelled **AI-made** and are never used in mock exams. If one looks wrong, use **Remove** (in the bank list or after answering it).

**What is in your bank** lets you search and filter by area and by AI-made, and remove AI-made questions.

## 5. Study

- **Progress.** Your accuracy by exam area, and the reasons you give for missing questions. Start with *Study finance*, *Study foundations* or *Study everything*.
- **Practice.** One question at a time. After you answer you see the right answer and any official explanation. **Explain** asks the tutor why, in plain words,
  and you can keep asking follow-up questions. **I don't know** shows the answer and starts the explanation. Tag each miss (misread, careless, concept, time, guess).
- **Review misses.** Every question you missed in practice, quizzes or a mock exam waits here until you get it right.
- **Mock exam.** The exam's own mix of areas, a 90-minute countdown, flag-for-review and no feedback until you submit. Then you get a score by area and a
  review: wrong answers first, skipped ones one click away, and **Explain this one** on any of them. Mocks use only official-style questions.
- **Case study.** The tutor writes a realistic case. Write your answer and you are scored on four judging criteria, with your own numbers checked and a model outline.
  The scoring is our own reconstruction of how judges think, not DECA's official rubric.
- **Chat.** Ask the tutor anything about DECA prep. It stays on DECA topics, and it will not share personal information.

## 6. Your data and privacy

- Your answers, progress and chats are stored on your computer only:
  - **Mac:** `~/Library/Application Support/DECA Tutor/`
  - **Windows:** `%LOCALAPPDATA%\DECA Tutor\`
  Use **Core, Open Data Folder** in the app's menu to open it. To start over, close the app and delete the `workspace` folder inside.
- Questions you send to the tutor go to your own AI provider, and to your helper if you set one. Nothing is sent to the people who made Learn DECA.
- Don't type other people's personal details into the chat.

## 7. If something goes wrong

| Problem | What to try |
| --- | --- |
| The app won't open (Mac) | Right-click it, choose **Open**, then **Open** again |
| "Claude isn't signed in" or similar | In a terminal run `claude`, then `/login`, then try again |
| The tutor says you reached your limit | Wait for it to reset, or set up a free helper (section 2) |
| A question looks wrong | If it's AI-made, remove it. If it's from an exam, ignore it and tell us in an issue |
| The helper "could not be reached" | For Ollama, make sure it is running and you have run `ollama pull gemma3:4b` |
| Anything else | Use **Core, Show Runtime Logs** in the menu, then open an issue and attach the newest log (remove anything personal first) |

Report problems at the **Issues** tab. For a security problem, use the **Security** tab and choose **Report a vulnerability**, not a public issue.

## 8. Not affiliated

Learn DECA is an independent study tool made by a student. It is not made, endorsed or sponsored by DECA Inc. "DECA" is a trademark of DECA Inc.
