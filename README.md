# Careerly

Careerly is a resume-based job matcher and interview practice app. The React client, Python API, database schema, built website, offline job snapshot and automated tests are included.

## Start on Windows

1. If you have the ZIP, extract it first. Open the Careerly folder.
2. Double-click **Start Careerly.cmd**. Keep its terminal open while using the app. On another computer, install Python 3.11 to 3.14 first and enable its PATH option. The launcher installs missing packages into a local virtual environment on first use.
3. Visit [Careerly](http://127.0.0.1:8421) if your browser does not open. The sample account uses fictional activity and real job listings.
4. Select **Create your free account** on the dashboard. Your personal workspace starts with no applications or interviews. Use the account menu to sign in again.
5. Double-click **Stop Careerly.cmd** or press **Ctrl+C** in the launcher window to stop the server. Restart with the same launcher. Your records stay in the database.

No Node installation is needed to run the compiled website. You can run the command below from the project directory on Windows, macOS or Linux. Use `python3` if needed.

```sh
python run.py
```

## Daily workflow

- **My resume** accepts an unlocked text PDF of up to 15 pages or a DOCX, up to 5 MB. For a scan, paste the text. Check the extracted skills, projects and education before practicing. Clear headings such as Skills, Experience, Projects and Education improve local parsing. Editing and resubmitting the text creates or reuses a resume version.
- **Job matches** lets you choose a country and then see available job categories and counts. Bookmark the filtered URL to return to that search. Multi-country openings appear in each relevant country. A remote job may still require residence in a specific country. Check work authorization and location requirements with the employer. The **My level** filter uses your profile. The dashboard counts matches scoring at least 60% and shows one top role per employer for variety.
- **Employer listings** are checked when you open the job. The application link is available after the public employer board confirms the job ID and the destination matches the expected employer or Greenhouse URL. The check expires after two minutes. A confirmed posting does not guarantee eligibility or acceptance. **Add a job** imports a private description and clearly labels any personal link unverified.
- **Tracker** supports Saved, Applied, Interview, Offer and Rejected. Opening an application link saves the role. Submit on the employer site, return to Careerly and click **I applied** to update your status. You can also update the stage and your notes directly from the tracker.
- **Account settings** lets you upload, replace or remove a JPEG, PNG or WebP profile photo up to 5 MB and 25 megapixels. The app stores a centered square thumbnail in the database. Photo changes save immediately. Demo photos are temporary.
- **Interviews** uses your resume, the selected role and your answers. Each submission leads directly to a new question, with feedback available below it. There is no question limit or minimum passing score. Close the window to pause and resume from Interviews. Unsubmitted drafts disappear on close. Select **End interview** or submit “quit” to finish. The report scores only completed answers. Leaving before the first answer creates no score or history entry. Browser dictation and speech playback depend on device permissions, language and browser support. You can type at any point.
- **Daily warm-up** has a two-minute practice timer and one saved submission each server day. The timer lets you finish late. The streak counts consecutive days you open your signed-in workspace. Progress charts use completed interview results.

## Ask Careerly

Select **Ask Careerly** in the bottom right of a signed-in screen or in **Job details** to discuss a specific role. An empty chat on the jobs page starts with the current country and category. Use **Clear filters** to search more widely.

1. Try “Find engineering jobs in India”, “Only remote”, “Compare the top two” or “Why the second one?” Select a job card to check the employer listing.
2. Ask for a cover letter, interview introduction, follow-up email or learning plan. Copy the draft, check every claim and replace any bracketed text before using it. Careerly never sends a draft or submits an application.
3. Tap the microphone to review, edit, retry or discard a transcript before sending. **Hands-free** sends automatically and listens again after each reply. On Windows x64 the bundled Whisper base.en model runs locally through whisper.cpp. Windows dictation is a backup if the engine fails. Connected Gemini sessions use Gemini transcription first. Try “Repeat that”, “Open the second job” or “Open my tracker”. Say “stop” while listening or tap **Stop** at any time. Closing the chat or hiding the tab stops voice mode.
4. Use the speaker beside a reply to read it aloud. The speaker in the header toggles automatic playback for typed questions. In **Voice settings**, choose **Female** or **Male**, preview the voice and set the speed. The device remembers your choice. The local Windows installation supports English dictation and speech playback even when the browser speech service cannot connect. Microphone permission is required. Pause after speaking or select **Done**.
5. For general questions and conversational follow-ups, select **Connect Gemini** under the assistant name. Get a key from [Google AI Studio](https://aistudio.google.com/apikey) for a project with billing disabled. Check its free-tier status, enter the key in the private field, review the data notice and select **Test and connect**. The test checks model access. Careerly cannot verify the project's billing status. Keep the key out of chat, screenshots and source files.

An assistant key works only for this sign-in, including a demo sign-in, and expires after eight hours or a server restart. **Disconnect Gemini** removes it. The server holds it in memory. This connection does not enable cloud resume parsing or cloud interview grading. A separately configured server key with the account's Gemini setting enabled also connects the assistant.

Chat stays in the current tab. Close and reopen it to continue. **New chat**, a page refresh, switching accounts or selecting a different resume clears the conversation. Local answers use a small career guide and templates. Some requests may need rephrasing.

## Cost and privacy

Local analysis is the default. It uses scikit-learn TF-IDF, cosine similarity, skill extraction and a structured question bank. It works offline after installation. The built-in snapshot has 663 roles from 11 employers. Online refreshes and application checks need internet access. Listings can expire, and the feed is a sample of available roles.

Gemini is optional. If the server already has `GEMINI_API_KEY`, open **Account settings**, enable **Use Gemini for AI coaching** and save. Re-upload a resume to parse it in the new mode. To configure a different installation, copy `backend/.env.example` to `backend/.env`, add a private server key, and restart. Existing process environment variables take priority. The default model is `gemini-3.1-flash-lite`.

Connected assistant requests can send Google your question, up to three prior exchanges, selected resume details, local draft and job matches. A spoken question can use two requests, one for the audio clip and one for the reply. Text contact filtering is best effort. Audio goes directly from the app server to Gemini when connected. The app does not save voice recordings. Disconnect Gemini and leave account coaching off to keep Windows assistant processing local. Other browser speech features may use the browser's voice provider. Free-tier projects have limits and Google may use content to improve its products. A billing-enabled project can incur charges. See [Google's pricing and data-use information](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.1-flash-lite).

The app stores resume text and extracted information, application notes, job imports and interview answers in SQLite. It discards original upload bytes after parsing. The database contains personal information in readable form. Keep the project in a private folder and do not distribute your working data directory. Account deletion removes the user's saved records. The prepared source ZIP excludes runtime data and secrets.

## Project map

| Path | Purpose |
| --- | --- |
| `frontend/src` | React screens, shared controls, charts and responsive styling |
| `frontend/dist` | Production website served by FastAPI |
| `backend/app/main.py` | HTTP routes, static files and refresh scheduler |
| `backend/app/models.py` | SQLAlchemy tables and relationships, including private profile photos |
| `backend/app/routers` | Authentication, resumes, jobs, applications, interviews and warm-ups |
| `backend/app/services` | Resume extraction, matching, feed sync, Gemini and local coaching |
| `backend/openings.json` | Initial cache of public job descriptions and application URLs |
| `backend/data` | Automatically created local database and session signing key |
| `backend/tests` | Integration tests using a temporary SQLite database |
| `PROJECT.md` | Architecture, model explanation, evaluation plan and demo steps |

## Development and testing

Run these commands in the project directory.

```sh
python run.py --test
python run.py --no-browser
```

The tests never use your live database or a real Gemini key. Timeout messages during fallback testing are intentional. With the server running, open [interactive API documentation](http://127.0.0.1:8421/api/docs).

For frontend changes use a recent Node.js release such as Node 24. Run the following in a second terminal. The Vite development server proxies API calls to port 8421. Restart the Python server after a new production build if it was started before the first build.

```sh
cd frontend
npm ci
npm run dev
```

To update the compiled website, stop Vite and run `npm run build` inside `frontend`.

## Deployment and backup

The primary installation runs on one laptop. An optional Dockerfile builds the frontend and serves it from a single Python process. Docker support is provided as a configuration and was not exercised during local testing.

```sh
docker build -t careerly .
docker run --rm -p 127.0.0.1:8421:8421 -v careerly-data:/data careerly
```

For hosting, keep storage persistent, run one scheduler, use HTTPS, set `HTTPS_ONLY=1`, set a long random `JWT_SECRET` as a private server secret, disable demo creation with `DEMO=off` if appropriate and restrict access. An internet-facing installation needs its own access controls, upload isolation, monitoring, quota controls and backups. To use PostgreSQL, install psycopg 3 and supply `DB_URL` as shown in the example environment file. The default database is SQLite. Switching URLs creates new tables and does not migrate prior records.

To back up a local workspace, stop the server and copy the entire `backend/data` directory to private storage. Keep the session key out of version control.

## Troubleshooting

- If port 8421 is occupied by another service, set `$env:CAREERLY_PORT="8422"` in PowerShell and run `python run.py`.
- If the launcher finds incompatible packages, create an isolated environment with `python -m venv .venv`, then run `.venv\Scripts\python.exe -m pip install -r backend\requirements.txt` on Windows.
- If the feed is unavailable, continue with cached listings or add a job manually. The scheduler checks for overdue data on startup and refreshes every six hours while running. Set `JOB_SYNC=off` to disable network refreshes and live checks. Application links for employer listings require a successful live check.
- If a score says **Local** after you enabled Gemini, the request may have timed out, exceeded a quota or returned invalid content. Local results remain usable.


New interviews speak questions automatically. Stop speaking silences a question. Auto-read controls future playback for the current session. Dictate fills the editable answer field. Use Done to finish recording and Submit answer to advance.

## Neural speech

Select Female or Male in Ask Careerly → Voice settings to use Piper locally. The same choice is used for interviews. Browser voices remain available through the dropdown. Voice models come from rhasspy/piper-voices on Hugging Face (en_US-ljspeech-medium and en_US-ryan-medium). See licenses/ljspeech.md and licenses/ryan.md for credits. RyanSpeech has a CC BY-NC-SA 4.0 dataset license. Use the male model for noncommercial work. Piper TTS is a GPL-3.0-or-later dependency.

## Hosting from GitHub

The source checkout excludes private data, generated builds and large desktop speech assets. For a new local checkout, run npm ci and npm run build in frontend before using the launcher. Keep the original Windows installation for offline speech.

For a free pilot, create a Free PostgreSQL project at https://console.neon.tech and copy the TLS-enabled connection URL into the Render secret field only. In https://dashboard.render.com create a Blueprint from this repository using render.yaml. Supply DB_URL at setup. Confirm the Free plan before applying. No payment or paid upgrade is required by the app.

Render builds the frontend and serves it with FastAPI. Open /api/health on the assigned URL, then register a test account with fictional data. Verify sign-in, resume matching and interview persistence across a restart. The cloud database starts empty of users. Never commit .env files, database credentials, recordings or real resumes.

The service can sleep when idle. Background refresh runs only when awake. Voice support depends on browser capabilities or a separately configured Gemini connection. Keep the instance for testing until you have reviewed privacy, resource limits, backups and access controls for public use.
