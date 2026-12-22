# Careerly project notes

## Objective

Help a job seeker compare a resume with an opening, understand gaps, practice a relevant interview and record the application outcome in one place. The application supports students, new graduates and experienced candidates.

## Architecture

The browser renders React, Tailwind CSS and Recharts. It communicates with FastAPI under the same origin through JSON requests and multipart uploads. FastAPI uses SQLAlchemy for persistence, scikit-learn for retrieval and optional Gemini calls for structured language tasks. A single APScheduler process refreshes a bounded collection of public openings from the [Greenhouse Job Board API](https://developers.greenhouse.io/job-board.html). Each employer is refreshed independently. An unavailable board keeps its previous records.

The default database is SQLite with foreign keys and write-ahead logging. The eight tables are users, profile_photos, resumes, jobs, applications, interview_sessions, interview_turns and daily_challenges. Each account can store one private 320 × 320 JPEG thumbnail. A user has multiple resume versions, applications and interviews. A session references a resume and a job. Turns have a unique position per session. A unique user and job pair prevents duplicate tracker cards. Daily submissions are unique per user and date.

The discovery service infers countries from the employer location field and job categories from title patterns. These classifications can be imperfect. Remote listings without a country remain unassigned. The six-hour feed refresh prioritizes distinct countries and job families. Opening an employer listing triggers a separate lookup of the posting ID and an allowlist check on the application destination. Withdrawn postings are removed from active results. An unavailable board disables its application links until rechecked. Imported roles stay private and unverified.

The API issues signed JWTs in HttpOnly cookies, checks ownership on private data, stores Argon2 password hashes and rejects stale interview answers. Login, upload and interview endpoints have per-process rate limits. Local mode binds to the loopback interface. The database and generated secrets are excluded from the submission archive.

## Model and scoring

1. Extract text with pypdf or python-docx. A local parser recognizes headings, technology aliases, experience periods and project names. Gemini can instead return structured data validated by Pydantic.
2. Build a TF-IDF matrix over job titles, skill terms and descriptions using unigrams and bigrams. Transform the resume in the same vocabulary and compute cosine similarity to each job. Cache the results against the resume and job snapshot.
3. For a listing with detected skills, let C be the fraction of those skills present in the resume, N the number of skills, S cosine similarity, and T a binary title-word overlap. All factors are between zero and one except N.

```text
score = round(100 × (
    0.65 × C × (0.55 + 0.45 × min(1, N / 5))
  + 0.20 × min(1, S / 0.30)
  + 0.15 × T
))
```

Listings without skill tags use 80% cosine similarity and 20% title overlap. The sparse-listing adjustment limits high scores based on a single generic term. These weights are design choices. The score measures textual fit and should not be interpreted as a probability of receiving an offer.

4. Ask one opening question using the resume and selected job. After each answer, extract a project, skill or measurable result to explore, check prior questions for duplicates and vary topics as the session grows. When enabled, Gemini receives the candidate profile, role description, current question and answer, a short recent history and covered topics. It produces the grade and next question in one response. Local questions continue during service failures.
5. Evaluate correctness, clarity and relevance without requiring a passing score. Local feedback uses reference vocabulary, action and evidence markers, answer structure and TF-IDF relevance. It cannot reliably verify factual accuracy. The candidate decides when to finish. The report averages completed turns and recommends practice for up to two weaker answers. Closing without ending leaves the question available to resume.

## Careerly voice assistant

The assistant sends text to the authenticated `POST /api/assistant/chat` endpoint. React holds the active filters, three recent result IDs and the focused job in memory. The server resolves each referenced job against the current account’s visible openings. Searches use active employer listings. An owner can discuss a private import from the details screen.

The local assistant recognizes job and account requests, combines filters with resume ranking and uses a second TF-IDF index to retrieve short answers from a career guide. Draft templates draw from matched skills and a relevant parsed project. Gemini can optionally answer broader questions and generate drafts. All job cards come from database records. Selecting a card uses the normal employer verification flow.

The browser captures a single utterance using an AudioWorklet, detects a pause, converts it to mono PCM at 16 kHz and releases the microphone. The server can transcribe that clip with Gemini or a Windows English dictation engine. When connected, Gemini 3.1 Flash-Lite answers general questions and uses recent exchanges and the local career search to ground replies. Job cards and links remain under application control. English playback uses installed browser or Windows voices. Windows speech output is generated in memory and delivered as WAV audio. Voice mode alternates listening and playback until stopped. Hiding the tab or closing the chat cancels voice work.

Assistant connections are tested before activation. Temporary keys are scoped to a sign-in and expire after eight hours. Chat remains usable with the local guide during quota or network failures. Monitoring the API project's free tier remains the account owner's responsibility.

## Demonstration

1. Show the sample dashboard and explain which records are fictional.
2. Create a new account. Upload a resume or paste the example below. Inspect the parsed project and skills.
3. Import the test role below. Open the match explanation and point out the Docker gap.
4. Bookmark the role. Move it to Interview and save a reminder.
5. Start a text interview. Mention a specific technology or measured result and inspect the next question. Continue for as many questions as you like, pause and resume, then select **End interview** to view and print the report.
6. Submit the daily question, reload, and show the saved result and interview chart. The local fallback can be demonstrated without a network connection after setup.
7. Open **Ask Careerly**, search for engineering jobs in India and ask why the second listing fits. Request a cover letter. Try **Voice mode** with “Repeat that” and end by saying “stop” when the microphone is listening.

### Example resume

```text
Jordan Lee
Frontend developer with 2 years of experience
Skills: React, TypeScript, JavaScript, HTML, CSS, SQL, Git
Projects
ShopCart: Built a React checkout and measured load times before and after code splitting.
Education
Example University, Bachelor of Computer Science
```

### Example role

Use **Frontend developer** at **Example Studio**, choose **Remote**, and leave the application link blank.

```text
Build an accessible checkout with React, TypeScript, HTML and CSS.
Use Git for reviews and Docker for repeatable deployments.
Work with the team to measure checkout speed and reduce failed payments.
```

## Verification and evaluation

The automated suite exercises signup, cookie sessions, ownership, resume handling, role matching, five tracker stages, duplicate answers, incomplete-answer follow-ups, report aggregation, warm-ups, streaks, account deletion, assistant search constraints, follow-up context, draft generation, simulated Gemini responses and timeout fallback.

To evaluate with classmates, invite 10 to 15 volunteers to use the app for five days. Ask each participant to practice comparable roles with the same scoring mode on day one and day five. Record participant codes, baseline and final scores, completed sessions, and participant ratings for top-five job relevance. Calculate each paired score change and summarize the distribution. Keep identities and raw resumes private. No participant results are claimed. Sample activity is for demonstration only.

## Boundaries

The app does not submit job applications for candidates. Employer coverage is selective and descriptions may change. Scanned files need text extraction outside the application. Browser speech support varies. Local scoring is a coaching aid and requires independent technical review.

## Credits

Country icons come from [flag-icons](https://github.com/lipis/flag-icons). English territory names come from the Babel locale data.

Employer marks are from [Simple Icons](https://simpleicons.org/) and identify their respective companies. Interface icons are from [Lucide](https://lucide.dev/). Inter and Manrope are bundled through Fontsource. See the licenses directory for notices. Gemini is accessed through the [Gemini API](https://ai.google.dev/gemini-api/docs/structured-output).
