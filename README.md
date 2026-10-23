# Text to Skill Tree

Transform what you read into what you know.

Text to Skill Tree is the foundation of a gamified AI learning platform: a long-term vision for turning educational text into connected concepts, personalized teaching, and demonstrable understanding. The current application implements **Phase 1: the Core Validation Loop** only.

Paste educational text or Markdown, generate one focused multiple-choice question, select an answer, and get immediate feedback. The question comes from Groq through Instructor; Pydantic validates its structure before it can reach the browser. Answer verification happens entirely on the backend.

## Current implementation

- Responsive dark React interface with a source editor, character count, sample educational text, loading indicators, and accessible radio controls.
- One generated question with exactly one correct answer and three distinct distractors.
- Shuffled choices with random UUIDs; the generation response does not identify the correct choice.
- Server-side grading, positive or helpful corrective feedback, and another question from the retained source.
- Zustand manages source text, quiz, selection, result, status, and errors. Duplicate generation and submission are blocked.
- Expiring, bounded in-memory quiz storage with a lock protecting grading and creation.
- Safe structured errors, explicit CORS, environment configuration, deterministic tests, and a CI workflow.

There are no hardcoded quizzes or fallback quizzes in the running application. “Try an example” fills the editor with educational text and still requires real generation.

**Verification status:** automated validation uses mocked provider responses, including the real Groq SDK and Instructor parser over an in-memory HTTP transport. Live Groq inference requires an API key and remains unverified. See `HANDOFF.md` for executed checks and the complete file inventory.

## Tech stack

| Layer | Tools |
| --- | --- |
| Frontend | React 19, TypeScript, Vite 8, Tailwind CSS 4, Zustand 5, native Fetch |
| Backend | Python 3.12+, FastAPI, Uvicorn, uv |
| Structured AI | Groq Python SDK, Instructor, Pydantic v2 |
| Tests and quality | pytest, HTTPX, Ruff, Vitest, React Testing Library, ESLint |

`backend/uv.lock` and `frontend/package-lock.json` pin the tested dependency graph. Use `uv sync --frozen` and `npm ci` for reproducible installs.

## Architecture

```mermaid
sequenceDiagram
    actor Learner
    participant UI as React + Zustand
    participant API as FastAPI
    participant AI as Instructor + Groq SDK
    participant Groq
    participant Store as In-memory quiz store
    Learner->>UI: Paste source; Generate Quiz
    UI->>API: POST /api/quiz/generate {text}
    API->>API: Pydantic request validation
    API->>AI: Source and QuizSchema response model
    AI->>Groq: Structured generation request
    Groq-->>AI: Model response
    AI->>AI: Pydantic validation; bounded retries
    AI-->>API: Validated QuizSchema
    API->>Store: Correct option UUID, all option UUIDs, timestamps
    API-->>UI: Quiz UUID, question, shuffled public options
    Learner->>UI: Choose and submit one answer
    UI->>API: POST /api/quiz/submit {quiz_id, selected_option_id}
    API->>Store: Validate expiry, membership, original submission
    Store-->>API: Grading result
    API-->>UI: Result and correct option UUID
    UI-->>Learner: Feedback; generate another question
```

The API layers separate routes, schemas, the provider service, quiz construction, and temporary storage. Source text is sent to Groq for inference; it is not stored in the quiz store. Treat pasted text as untrusted data in the system prompt. Structural validation does not prove educational accuracy; verify generated questions against the source.

## Installation

Prerequisites: Python 3.12 or newer (tested locally with 3.13), uv 0.13.4 or newer, Node.js 24 LTS (or 22.13+), and npm. Install uv using its [official installation instructions](https://docs.astral.sh/uv/getting-started/installation/).

Run these commands from the project root in PowerShell. The same dependency and run commands work in a POSIX shell; use `cp` instead of `Copy-Item` to create environment files.

### Backend terminal

```powershell
cd E:\game\backend
uv sync --frozen --python 3.13
Copy-Item .env.example .env
```

Edit `backend/.env` and add your own Groq key. Do not put it in a Vite environment variable.

```dotenv
GROQ_API_KEY=your-own-key
GROQ_MODEL=llama-3.3-70b-versatile
FRONTEND_ORIGIN=http://localhost:5173
QUIZ_TTL_SECONDS=1800
QUIZ_STORE_CAPACITY=1000
PROVIDER_TIMEOUT_SECONDS=20
GENERATION_DEADLINE_SECONDS=45
```

Then start one worker:

```powershell
uv run --frozen uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

For development you can add `--reload`; quizzes disappear when the process reloads. Never run multiple workers or multiple backend replicas with this storage implementation.

### Frontend terminal

```powershell
cd E:\game\frontend
npm ci
Copy-Item .env.example .env
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). Its origin must match `FRONTEND_ORIGIN` exactly. `http://127.0.0.1:5173` is a different origin; change the backend configuration if you use that address.

The frontend environment file contains only:

```dotenv
VITE_API_BASE_URL=http://localhost:8000
```

If port 8000 is occupied, start Uvicorn with `--port 8001`, change `VITE_API_BASE_URL` to `http://localhost:8001`, and restart Vite. The Vite port is fixed at 5173 to avoid accidentally changing the allowed origin. Environment examples are safe to track; real `.env` files are ignored.

### AI provider configuration

The selected default, `llama-3.3-70b-versatile`, is listed in [Groq's supported models](https://console.groq.com/docs/models). Access can depend on your account and model permissions. Set `GROQ_MODEL` to an available JSON-capable Groq text model if your account requires a different model.

The service uses `instructor.from_groq(AsyncGroq(...), mode=instructor.Mode.JSON)` and passes `QuizSchema` directly as `response_model`. The installed Instructor integration accepts this mode and requests JSON output; Pydantic validators reject invalid or ambiguous structure. See [Instructor's Groq integration](https://python.useinstructor.com/integrations/groq/). SDK retries are disabled, and Instructor is allowed two retries (at most three attempts). Each provider request has a 20-second timeout; the entire generation has a 45-second deadline by default. The frontend aborts after 60 seconds. If increasing the backend deadline, increase the frontend timeout accordingly.

Without a key, `/api/health` still works and quiz generation returns a clear 503 configuration error. Provider failures never produce a fabricated quiz.

## API documentation

Interactive API documentation: [http://localhost:8000/docs](http://localhost:8000/docs). All request bodies are JSON; there are no upload or URL-ingestion endpoints. Markdown is processed as educational text, not rendered as HTML. Links in pasted content are never fetched.

### `GET /api/health`

Returns `200 {"status":"ok"}` without contacting Groq. This reports application liveness, not provider readiness.

### `POST /api/quiz/generate`

```json
{"text":"Gradient descent minimizes a loss function by following the negative gradient."}
```

Surrounding whitespace is stripped. The result must contain 20–12,000 Unicode code points. Non-string text, missing text, and extra fields are rejected.

Example response shape (illustrative values, not a live inference result):

```json
{
  "quiz_id": "fd34bd7f-5559-441b-a10a-80eb49d487ee",
  "question": "What does gradient descent minimize?",
  "options": [
    {"id":"43a0b1d4-f8ee-4118-a4bf-2d45fccfa988","text":"A network address"},
    {"id":"071fd7b7-9ba5-4b11-af0b-768de8b08cca","text":"A loss function"},
    {"id":"f18b8c06-5e83-47bd-8c17-3fbe31accf9d","text":"A file size"},
    {"id":"94759dd7-680e-44e6-97d8-f6e5c75ea6f1","text":"A sorting key"}
  ]
}
```

Exactly four options are shuffled on the server using system randomness. All IDs are random UUIDs unrelated to correctness or answer positions. No correct-answer field is returned. Instructor's internal schema requires one nonempty question, one nonempty correct answer, and exactly three nonempty distractors, with case-folded and whitespace-normalized distinct answers. Each generated field is bounded to 1,000 characters.

### `POST /api/quiz/submit`

```json
{
  "quiz_id": "fd34bd7f-5559-441b-a10a-80eb49d487ee",
  "selected_option_id": "071fd7b7-9ba5-4b11-af0b-768de8b08cca"
}
```

```json
{
  "is_correct": true,
  "correct_option_id": "071fd7b7-9ba5-4b11-af0b-768de8b08cca",
  "message": "Excellent! Your answer is correct."
}
```

Grading verifies UUID syntax, quiz existence, expiry, option membership, and correctness without calling the LLM. The **first valid answer is final**. Repeating that same answer returns the same result until expiry, making network retries safe. Submitting a different answer after grading returns 409. An invalid option never consumes the attempt or reveals the answer.

### Error contract

```json
{"error":{"code":"quiz_expired","message":"This quiz has expired. Generate a new question."}}
```

| Status | Meaning |
| --- | --- |
| 422 | Invalid body, text bounds, UUID syntax, or option membership |
| 404 | Unknown quiz, or an expired quiz already removed during cleanup |
| 409 | A different answer was submitted after grading |
| 410 | Quiz has expired and its record is still retained |
| 429 | Groq rate limit |
| 502 | Invalid model output after retries, or rejected upstream request |
| 503 | Missing/invalid configuration, provider authentication/network/server failure, or full store |
| 504 | Provider request timeout or total generation deadline |
| 500 | Unexpected application error |

Client responses never include stack traces, submitted source values, API credentials, or raw provider errors. Quiz IDs act as temporary bearer references; this is a local prototype without accounts.

## Testing

No API key or paid inference is needed. Tests never send requests to Groq.

```powershell
cd E:\game\backend
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check app tests
uv run --frozen ruff format --check app tests
```

Backend coverage includes validation bounds, Markdown, strict schemas, normalized duplicates, shuffled UUID options, answer-key security, grading, idempotency, concurrency, expiry and capacity, provider authentication/rate limits/timeouts/network errors, malformed output, total deadlines, missing configuration, and CORS. The transport tests use the real SDK and Instructor parser with `httpx.MockTransport` to verify JSON mode and bounded validation retries.

```powershell
cd E:\game\frontend
npm ci
npm test
npm run typecheck
npm run lint
npm run build
npm audit
```

Frontend tests cover text input, validation, loading, duplicate request guards, API contracts, timeouts, four options in server order, selection, grading, correct and incorrect feedback, failure recovery, and source retention. `npm run preview` serves the production build for local inspection.

`.github/workflows/ci.yml` runs backend tests and Ruff on Python 3.12/3.13 and frontend tests, lint, type checking, and build on Node 24. It needs no secrets and will run after manual publication. Its remote execution is not verified until then.

## Project structure

```text
.github/workflows/ci.yml
backend/
  app/
    api/routes/       # health, generation, submission
    schemas/          # request, internal AI, and public response models
    services/         # Groq/Instructor generation and public quiz construction
    storage/          # bounded in-memory store and atomic grading
    config.py
    errors.py
    main.py
  tests/
  .env.example
  pyproject.toml
  uv.lock
frontend/
  public/favicon.svg
  src/
    components/
    services/
    store/
    test/
    types/
    App.tsx
    main.tsx
    index.css
  .env.example
  package.json
  package-lock.json
scripts/export-source.ps1
HANDOFF.md
LICENSE
README.md
```

## Limitations

- No database or user authentication; use locally. Public hosting needs deployment-specific access controls and request limits.
- Quiz storage is process-local and bounded to 1,000 records by default. Records contain UTC creation/expiry timestamps and expire after 30 minutes. Restarting loses every quiz. A lock protects mutations within one process, not across workers.
- Expired records are removed on the next creation, so their IDs return 404 after cleanup and 410 while still retained. A full store returns 503; capacity is not an inference quota and does not prevent upstream calls.
- There is no visual skill tree, teaching persona, learning persistence, PDF/file/URL ingestion, mastery assessment, XP, or account system.
- Input and structured output constraints reduce invalid responses but cannot guarantee that a generated question is factually correct or pedagogically useful.
- Live Groq inference remains pending until a valid key is supplied. Automated provider output is simulated and explicitly confined to tests.
- This private project has an all-rights-reserved notice; no open-source license has been selected.

## Roadmap

| Phase | Scope | Status |
| --- | --- | --- |
| 1 | Core Validation Loop | Implemented; automated checks verified, live Groq acceptance pending |
| 2 | Persona Injector | Planned |
| 3 | Graph Architect | Planned |
| 4 | Persistence & Polish | Planned |

Future persona configuration can be added to a separate provider prompt/schema service behind the API. The existing quiz service and public contracts provide a place to integrate that work without exposing answer keys. No Phase 2 features are implemented.

## Manual handoff and publication

The complete implementation is available directly in `E:\game`. No commits, branches, pull requests, or remote changes are created by this implementation workflow.

Create a source-only ZIP with a SHA-256 manifest:

```powershell
cd E:\game
powershell -ExecutionPolicy Bypass -File .\scripts\export-source.ps1
```

The archive contains every project source, test, lockfile, environment example, and CI/documentation file, including dotfiles. It excludes environment secrets, Git metadata, dependencies, build output, caches, runtime files, and the export directory itself. `SOURCE-MANIFEST.sha256` inside the ZIP verifies the source files. This transfers files without commit authorship metadata.

To use an existing local clone, extract the archive over its root after reviewing any existing files. Do not replace the clone's `.git` directory. For a new local clone, clone your repository into a separate folder and extract there. `HANDOFF.md` contains exact PowerShell instructions.

The remote already has a one-line README on `main`. If you want to publish directly from this originally empty, unversioned `E:\game` folder, **you** can initialize it, fetch the remote baseline, and attach that history while preserving every working file:

```powershell
cd E:\game
git init -b main
git remote add origin https://github.com/DenishShiroya22/text-to-skill-tree.git
git fetch origin
git reset --mixed origin/main
```

The mixed reset above sets the initial index/HEAD to `origin/main` and leaves your implementation files untouched. Use that sequence only for this unversioned folder. If using an existing clone, skip that setup. Then review and run these commands yourself:

```powershell
git status
git add -A
git diff --cached
git commit -m "feat: implement phase 1 AI quiz validation loop"
git push origin main
```

If the remote gains commits before your first push, fetch and inspect that history before combining it with your local work. Do not force-push over existing history.
