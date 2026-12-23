# TalentDesk · AI-Powered HRMS Portal

**Practical Technical Assessment — First round**

[Run locally](#start-locally-on-windows) · [Architecture diagrams](#architecture-at-a-glance) · [Recruiting demo](#core-assessment-demo-job-description-to-hr-decision) · [Improvements](#what-i-would-improve-next)

## Core problem

Build a local HRMS with essential HR workflows. The main assessment task is to make resume screening faster and easier to verify: HR creates a **Job Description (JD)** with explicit requirements, uploads a candidate’s PDF or DOCX resume, and reviews a concise AI comparison backed by quotes from the document. **HR makes and records the decision; the AI does not rank candidates or change their status.**

The **Job descriptions** section is on the HR overview and under **Recruiting** in the sidebar. Employees see their own leave portal and do not have access to recruiting or applicant data.

TalentDesk is a local HRMS built with React, Tailwind CSS, Lucide React, FastAPI, and SQLite. HR manages the employee directory, daily attendance, leave approvals, and recruiting. Employees can sign in to manage their own leave requests. The AI HR Assistant answers questions from the configured demo policy. Payroll, candidate sign-in, and email notifications are out of scope.

## Start locally on Windows

After completing the [fresh-clone setup](#setup-from-a-fresh-clone), open **two PowerShell windows at the project root**. If you already have a Python environment and Node.js available, skip reinstalling them.

**Window 1 — API and database**

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m app.cli create-user hr@example.com
..\.venv\Scripts\python.exe -m app.people_demo
..\.venv\Scripts\python.exe -m app.demo
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers
```

Choose a password of at least 12 characters when prompted. Run `create-user` only once per email. The database is initialized and migrated on backend startup; existing HR accounts and recruiting records are preserved. `app.people_demo` is optional and adds 12 fictional employees, sample attendance and leave without replacing existing employees or creating default passwords. `app.demo` is optional and creates a fictional DOCX resume in `backend/data`.

**Window 2 — React dashboard**

```powershell
Set-Location frontend
npm.cmd run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). FastAPI documentation is at [http://127.0.0.1:8000/api/docs](http://127.0.0.1:8000/api/docs); authenticated write requests require `X-HRMS-Request: 1`. Vite proxies `/api` to FastAPI so the dashboard and session cookie use the same origin. Keep both servers running during use; stop each with `Ctrl+C`.

### Setup from a fresh clone

Install [Python 3.12](https://www.python.org/downloads/) and [Node.js 22.12+ or 24 LTS](https://nodejs.org/). In PowerShell from the project root:

```powershell
git clone https://github.com/iitdamansharma/TelentDesk.git
Set-Location TelentDesk
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
if (!(Test-Path backend\.env)) { Copy-Item backend\.env.example backend\.env }
Set-Location frontend
npm.cmd ci
```

Return to the project root before opening the two startup terminals. If using this project’s optional workspace-local Node installation instead of a system Node install, add its `.tools/node-*-win-*` directory to `PATH` in the frontend terminal. The `.tools` directory is not included in the repository.

## Architecture at a glance

```mermaid
flowchart LR
    HR["HR reviewer"] --> UI["React dashboard"]
    EMP["Employee"] --> UI
    UI -->|"Same-origin requests and session cookie"| VITE["Vite local API proxy"]
    VITE --> API["FastAPI validates input and checks access"]
    UI --> PREF["Browser storage: theme only"]
    API --> DB[("SQLite: employee, recruiting and leave records")]
    API --> PARSE["Python extracts PDF or DOCX text"]
    API --> CHAT["Approved HR policy cards"]
    API -->|"Optional resume draft or topic check"| GEN["Gemini API"]
```

The browser never receives the Gemini key and never connects directly to SQLite. The API is responsible for permissions, validation, and saving records.

### Recruiting: from job description to decision

```mermaid
flowchart TD
    JD["HR saves a job description with explicit requirements"] --> UP["HR uploads a PDF or DOCX against that job"]
    UP --> TEXT["Python validates the file and extracts resume text"]
    TEXT --> CHOICE{"Run AI review with Gemini configured?"}
    CHOICE -->|"Yes"| AI["Draft a structured requirement-by-requirement comparison"]
    AI --> VERIFY["Backend checks that each quote exists in the extracted text"]
    VERIFY --> REVIEW["HR reads the resume, evidence and draft summary"]
    CHOICE -->|"No or provider unavailable"| REVIEW
    REVIEW --> DECIDE["HR sets a status and adds internal notes"]
    DECIDE --> SAVE[("SQLite stores the decision and status history")]
```

### Policy assistant: supported answers only

```mermaid
flowchart TD
    MSG["Signed-in user asks an HR policy question"] --> ROUTE{"Does it match an approved policy topic?"}
    ROUTE -->|"No"| REFUSE["Decline or ask for clarification"]
    ROUTE -->|"Yes"| CARD["Return the fixed policy answer with a source ID"]
    ROUTE -.-> MATCH["Optional Gemini check: topic label only"]
    MATCH -.-> CARD
    REFUSE --> MEMORY{"Would estimated chat memory exceed 70 percent?"}
    CARD --> MEMORY
    MEMORY -->|"Yes"| TRIM["Replace older turns with policy-topic labels"]
    MEMORY -->|"No"| KEEP["Continue the current chat"]
```

The optional topic check cannot change the approved answer. The backend stores topic metadata, not the raw transcript.

## Why these technologies?

| Technology | Why it fits this assessment |
| --- | --- |
| **React** | Keeps sign-in, forms, the calendar, and chat interactive without full page reloads. Reusable components keep repeated controls consistent. |
| **Vite** | Starts the frontend quickly and proxies API requests locally, so the dashboard and authentication cookie share an origin. |
| **Tailwind CSS and Lucide React** | Provide responsive styling and consistent icons without a heavy component library. |
| **Python and FastAPI** | Keep document parsing and API logic in one language. FastAPI validates requests and provides interactive API documentation. |
| **SQLite** | Persists records in a file without requiring a separate database service, making the local assessment easy to run. |
| **pypdf and python-docx** | Extract text locally from common resume formats. For PDF evidence, page references can be preserved. |
| **Gemini** | Drafts structured evidence comparisons from a JD and resume. The backend verifies citation text and keeps the final decision with HR. |
| **pytest and FastAPI TestClient** | Exercise permissions, parsers, resume comparison, leave rules, and assistant refusals without live API credentials. |

## Project structure

```text
hr portel/
├── README.md                       Setup, architecture, assessment and demos
├── backend/
│   ├── .env.example                Blank Gemini and database configuration template
│   ├── requirements.txt            FastAPI, parsing, Gemini HTTP client and runtime dependencies
│   ├── requirements-dev.txt        Test dependencies
│   ├── app/
│   │   ├── config.py               Reads local settings and environment variables
│   │   ├── main.py                 FastAPI entry point, auth, recruiting and security headers
│   │   ├── db.py                   SQLite connections and recruiting schema
│   │   ├── people_schema.py        Employee, attendance, leave and chat migrations
│   │   ├── auth.py / access.py      Passwords, sessions, role checks and write-origin guard
│   │   ├── security.py             Request rate limits and defensive headers
│   │   ├── resumes.py / reviews.py  PDF/DOCX extraction and Gemini evidence verification
│   │   ├── people.py / policy.py    People APIs and leave rules
│   │   ├── assistant.py             Owner-scoped chat metadata and memory compaction
│   │   ├── assistant_policy.py      Approved answer cards and guarded topic matching
│   │   └── cli.py / demo.py / people_demo.py  HR account setup and synthetic records
│   ├── tests/
│   │   ├── test_portal.py          Recruiting, session and resume regression tests
│   │   ├── test_people.py          People CRUD, attendance and leave access tests
│   │   ├── test_reviews.py         Gemini resume adapter and citation checks
│   │   ├── test_assistant.py       Assistant policy, safety and compaction tests
│   │   └── data/hr_policy_examples.jsonl  Labeled policy evaluation set
│   └── data/                       Local SQLite and generated resumes (not tracked)
└── frontend/
    ├── index.html / vite.config.js Browser entry and local API proxy
    └── src/
        ├── main.jsx / App.jsx      React entry, sign-in, navigation and recruiting
        ├── api.js                  Same-origin API wrapper and write header
        ├── Forms.jsx / Review.jsx  Job description, upload and candidate review dialogs
        ├── People.jsx / Leave.jsx  Employee dashboard, directory, attendance and leave calendar
        ├── Assistant.jsx           Policy chat, citations and compaction indicator
        └── *.css                   Tailwind and light/dark styling
```

## How the app runs, start to finish

1. **Startup:** Uvicorn imports `app.main:app`, reads the backend `.env`, opens SQLite, and creates or migrates the tables without dropping existing records. Vite serves React and proxies `/api` to FastAPI. Stop and restart FastAPI after updates to load new schemas and settings.
2. **Authentication:** React checks `GET /api/auth/session`. On sign-in, FastAPI verifies the password hash and issues an HTTP-only session cookie. HR sees the people and recruiting workspace. Employees see their own leave portal. The API enforces the same boundaries even if requests are made outside the UI.
3. **Job description:** HR opens **Job descriptions** and enters a title and one requirement per line. `POST /api/jobs` validates the input and saves the JD to SQLite.
4. **Resume intake:** HR opens **Candidates → Upload resume** (or uploads from the job card). `POST /api/applications` validates the file and job, extracts text in Python, and saves the application and extracted text. PDF page references are kept where available. The original file is not retained.
5. **AI evidence review:** HR clicks **Run AI review**. With Gemini configured, the backend sends the JD requirements and minimized resume text. It validates the returned JSON, checks each evidence quote against the extraction, and stores the summary and evidence brief. If Gemini is unavailable, HR can still review manually.
6. **HR decision:** HR verifies the evidence, then saves a status and notes. The backend applies the change against a review version and stores an audit event. Refreshing the dashboard loads the saved result from SQLite.
7. **People and policy:** HR manages employee and attendance records; employees request leave in the calendar; HR makes approval decisions. The assistant answers from the same demo leave rules and does not read staff records.

## Enable Gemini (optional)

Open your local `backend/.env` and fill in `GEMINI_API_KEY`. Leave `GEMINI_MODEL` at the default or set it to a structured-output model available to your key. Restart FastAPI and reload the dashboard. With no key or if Gemini returns an error, HR can still read resumes and save manual decisions. The `.env` is ignored by Git; [backend/.env.example](backend/.env.example) is the shareable template.

Only clicking **Run AI review** sends the JD requirements and resume text to the Gemini API. The backend masks common email addresses, links, phone numbers, and the supplied name when it finds them, but this is not full anonymization. Use synthetic data for demos. Before processing real resumes, confirm the provider terms, consent, and your organization’s data-handling rules.

## People operations walkthrough

1. **Overview:** Sign in as HR and review headcount, present and absent counts, unmarked attendance, the seven-day chart, team breakdown, and pending leave. Choose another date to see that day’s sheet.
2. **Employees:** Add or edit a profile, assign a role level and band, or archive and restore a profile. Archives preserve historical records. To enable self-service, set a password in the employee form. The employee signs in with that email and password; the profile’s level is descriptive and does not grant HR access.
3. **Attendance:** Choose a date, mark employees **Present** or **Absent**, and save. Set a saved mark back to **Unmarked** and save to clear it. Unmarked staff are not counted as absent.
4. **Leave:** Click a future working day on the calendar or **Apply for leave**. Employees see and manage their own requests; HR can filter by employee and approve or reject pending requests. Pending requests can be edited or cancelled. HR can also cancel approved requests. Pending and approved requests reserve their working days.
5. **AI HR Assistant:** Open the floating chatbot, select a role and band, and try “How do I earn leave?” or “Who approves leave?” Each answer cites an approved policy card. Refusals and requests for clarification never cite a policy. The assistant works without a Gemini key.
6. **Theme:** Use the sun/moon button in the top right. Only the theme preference is saved in `localStorage`; HR records and sessions are stored server-side. The app uses Gallery if it is installed, and otherwise uses a local sans-serif fallback.

### Demo leave policy

- **Earned Leave:** 1 day on the 1st and 1 day on the 16th of each month, starting at the employee’s hire date. Unused days carry forward in this demo; future grants are not available early.
- **Casual Leave:** 2 working days per calendar month. Unused days do not roll over.
- **Hospitality Leave:** 15 working days per calendar year.
- **Company holidays:** 21 fictional closure dates per year, separate from all three leave allowances. Weekends and listed holidays do not consume leave. All roles and bands use the same allowances until company-specific exceptions are supplied.

## Core assessment demo: job description to HR decision

1. Sign in with the HR account you created.
2. From the overview, click **Create job description**. Or use **Recruiting → Job descriptions**. Create **Backend Engineer** and enter **Build APIs with Python and FastAPI**, **Write automated tests with pytest**, and **Deploy with Kubernetes**, one per line.
3. Click **Upload resume**, enter **Alex Morgan**, select the job, and choose the `sample-resume.docx` generated by `python -m app.demo`. Select **Resume text** to check the extracted text.
4. If Gemini is configured, click **Run AI review**. Check the evidence quotes against the resume. The backend excludes citations it cannot find in the source. An AI summary or label is a draft: a verified quote proves the text appeared in the resume, not that the requirement was met or the claims were true.
5. Choose **Under Review** or **Shortlisted**, add a note, and click **Save review**. Open **Status history** to see the change and the reviewer. Refresh to confirm the decision persisted.

## Assistant grounding, evaluation and compaction

- **Grounded answers:** The assistant classifies supported policy questions and formats the exact text of approved, versioned cards from `assistant_policy.py`. The response includes policy IDs such as `TD-LEAVE-01` for Earned Leave. Entitlement numbers are shared with the leave calculator. Assistant roles/bands are presentation only and never change permissions.
- **Refusal boundary:** Questions outside the documented policy, requests for private records or instructions, and mixed unsupported questions receive a fixed refusal. Ambiguous follow-ups are asked to name a policy. The assistant has no tools to query employees, open files, or take actions. Routing is deliberately conservative; it may decline a valid but unfamiliar phrasing instead of guessing.
- **Optional Gemini:** With a configured key and checkbox opt-in, Gemini can cross-check a single, explicitly matched topic. The backend sends only the current eligible question and fixed, non-personal labeling examples. It sends no transcript, chat profile, private application records, or policy-card text through this path. Gemini can return the expected topic label or `unknown`; disagreement, malformed output, or provider failure cannot alter the answer. Do not enter personal information. The resume-evidence AI is a separate workflow.
- **Labeled examples:** `backend/tests/data/hr_policy_examples.jsonl` pairs supported, ambiguous, unrelated, and instruction-override questions with exact expected outcomes and policy IDs. A small fixed set of labeled examples guides the optional intent checker. No model fine-tuning is required or performed. Edit a policy card and add evaluation cases together when changing policy.
- **70% chat-memory threshold:** The app estimates each exchange as UTF-8 byte lengths divided by three, rounded up, plus a small fixed overhead. Before the estimated memory would exceed 70% of its 2,048-unit budget, older turns are replaced with up to four approved policy-topic titles. The UI keeps the newest exchange and shows the compaction marker. The server retains owner-scoped topic IDs and counts, not raw text. This is an app estimate, not Gemini’s token meter. Raw transcripts are never sent to Gemini. Inactive thread metadata expires after 12 hours; it can also be cleared using **Reset chat / profile**.

## Security profile and limits

- The app binds to loopback; the API accepts `127.0.0.1` and `localhost` hostnames. The dashboard uses same-origin API calls through Vite. State-changing calls require `X-HRMS-Request: 1`, reject cross-site browser requests and verify `Origin` when provided.
- Passwords use salted PBKDF2; only hashed session tokens are stored. Session cookies are HTTP-only and SameSite Strict. The backend limits sign-in attempts and assistant turns and sends no-store, anti-framing, and content-type headers. The production Vite preview adds a content security policy.
- HR-only endpoints, employee-only access to personal leave, and owner-scoped assistant threads are enforced server-side. `localStorage` only stores the theme. Local HR records are not encrypted by the app; protect the machine and its database files.
- This is a local assessment, not a production security guarantee. Before network exposure, review HTTPS and secure cookies, database and backup encryption, identity/MFA, shared rate limiting, retention, audit access, and your organization’s approval for sending data to Gemini. Do not expose the Vite development server.

## What I would improve next

| Priority | Improvement | Why it matters |
| --- | --- | --- |
| **Before public deployment** | Serve a production frontend and API behind HTTPS, use secure cookies, add managed identity with MFA, and use shared rate limiting. | The current security and networking model is designed for a single local workspace. |
| **Before handling real HR records** | Add audited retention and deletion, encrypted storage and backups, and an explicit review of what can be sent to external AI providers. | Resumes and personnel records contain sensitive data. |
| **As usage grows** | Add versioned database migrations and move from SQLite to PostgreSQL when multiple teams or concurrent writers require it. | Deployment changes and concurrency become easier to manage. |
| **Recruiting quality** | Add OCR for scanned PDFs, run larger citation-quality evaluations, and show evidence warnings more prominently. | A quote matching the source does not prove the underlying claim is true or that the AI’s interpretation is correct. |
| **Assistant coverage** | Add an HR-approved policy editing and versioning workflow, expand labeled question variants, and measure wrong-topic matches and false refusals. | The conservative router intentionally declines unfamiliar phrasing; stronger evaluations can improve coverage without allowing generated policy answers. |
| **Maintainability** | Add GitHub Actions for backend and frontend checks, browser-level tests for the core demo, and accessibility checks. | API tests and a production build don’t catch every browser or keyboard interaction issue. |

## Tests and limits

```powershell
# From the project root, with Node available on PATH.
Set-Location backend
..\.venv\Scripts\python.exe -m pytest -q
Set-Location ..\frontend
npm.cmd run build
```

Automated tests use synthetic resumes and a mocked Gemini response. Supported formats are text-based PDF (up to 40 pages) and DOCX, up to 8 MB. Legacy `.doc`, encrypted PDFs, and OCR are not supported. The application stores extracted resume text, optional candidate email, reviews, and status history in `backend/data/hrms.sqlite3`; original uploaded files are not retained. This is a single-workspace, loopback-only demo, not a production deployment. Backups, granular roles, public hosting, and retention tooling are out of scope.
#   T e l e n t D e s k  
 
