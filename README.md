# Text to Skill Tree

Learn from your notes.

Text to Skill Tree is the foundation of a gamified AI learning platform: a long-term vision for turning educational text into connected concepts, personalized teaching, and demonstrable understanding. It implements **Phase 1: Core Validation Loop** and **Phase 2: Persona Injector**.

**Phase 2.5 assessment engine:** planned cognitive coverage, misconception-based distractors, shuffled blind verification, a scored quality rubric, server-calculated concept diagnostics, and targeted practice are implemented. Educational validity and live-provider reliability remain experimental; see the measured results and limits in [HANDOFF.md](HANDOFF.md).

**Phase 2.6 reliability update:** explicit per-option source support checks, unsupported-certainty rejection, shared provider cooldowns and smaller repeated inputs are implemented. Daily token exhaustion blocked live acceptance; see [the diagnosis and measured results](backend/evaluation/PHASE26_RESULTS.md). Phase 3 remains deferred.

**Website inspection, 2026-12-07:** structured-output recovery, source evidence IDs, rubric calibration, two selective repair rounds and temporary-connection recovery are implemented. The default Groq model is now `openai/gpt-oss-120b`. All 317 backend and 65 frontend tests pass; the latest live run still did not publish a complete quiz before a connection failure and subsequent daily-quota exhaustion. See [the inspection record](backend/evaluation/WEBSITE_INSPECTION_2026-12-07.md).

Paste educational text or Markdown, choose a tutor, read your lesson, then choose **5–20 questions** and a difficulty and work through a quiz based on that lesson. Questions come from Groq through Instructor; The backend checks the exact question count, evidence from your notes, whether there is one defensible answer, and the explanations. Answer verification happens entirely on the backend.

## Current implementation

The website has one learning flow: source → tutor lesson → quiz → score. The separate practice mode has been removed. Lesson quizzes reuse the existing batch validation, shuffled options, navigation, and server-side grading.

After completing a quiz, the server provides a concept review, task-level performance and indicated misconceptions. **Practice weak concepts** requests five new questions with the current tutor and difficulty. The original score stays unchanged. A correct answer on one question is labelled insufficient assessment evidence, and the application does not unlock skills or claim mastery.

## Assessment planning and review

The existing analysis call now returns an `AssessmentBlueprint`: evidence-backed core/supporting concepts, significant facts and relationships, unresolved claims, source capacity, and a plan for each question. The plan includes a distinct objective, question category, cognitive level, expected reasoning, evidence references and misconception targets. Sources are never silently truncated. Contradictory claims should be excluded by planning and reviewed against the original text; this is model judgment, not a deterministic contradiction detector.

| Difficulty | Remember | Understand | Apply | Analyze |
| --- | ---: | ---: | ---: | ---: |
| Easy | 40% | 50% | 10% | 0% |
| Medium | 10% | 40% | 40% | 10% |
| Hard | 0% | 20% | 40% | 40% |

Largest-remainder allocation converts the configured targets to question counts. An adaptation requires an explicit explanation when source limitations prevent that mix. For small counts, the percentages cannot be represented exactly. The independent reviewer classifies actual cognitive demand and difficulty; simply including a story does not qualify a question as application.

```mermaid
flowchart TD
    A[Original notes and optional studied lesson] --> B[Evidence-backed analysis and assessment blueprint]
    B --> C[Draft requested plan IDs with options and private feedback]
    C --> D[Deterministic duplicate and answer-cue checks]
    D --> E[Shuffle and relabel options for blind solver]
    E --> F[Critical failure checks and weighted rubric]
    F --> G[Audit explanation and distractor misconceptions]
    D -->|Rejected| R[Repair only rejected plans within budget]
    F -->|Rejected| R
    G -->|Rejected| R
    R --> C
    G -->|All items accepted| H[Atomically store private keys and assessment context]
    H --> I[Public UUID options]
    I --> J[Deterministic answer submission]
    J --> K[Server-calculated concept and task review]
    K --> L[Weak-topic practice with original notes and tutor]
    L --> B
```

The normal path still uses four structured LLM stages: combined analysis/planning, drafting, blind review, and feedback review. The draft references plan IDs; the server attaches concept, difficulty, cognitive and evidence metadata. Each distractor carries a misconception, why a learner might select it, and why it is wrong. Blind review receives the original notes, question and freshly shuffled/relabelled options, never the proposed key, option rationales or expected inference. It checks plausible alternative interpretations, unsupported assumptions, repeated objectives, weak distractors and cross-question clues. Similar-wording and purpose/control paraphrase checks run before inference. Semantic redundancy still depends on the reviewer.

Blind review must now classify all options as entailed, contradicted or underdetermined, with exact source evidence for an entailed answer and explicit missing assumptions. Underdetermined alternatives reject general questions even with high rubric scores. For an explicit source-support selection task, an unestablished alternative fails that selection criterion; the key still needs exact evidence and must be the only entailed answer. A conservative language check requests repair when certainty in a key or feedback exceeds its evidence. Feedback review rechecks the provisional key. These safeguards are tested, but general live accuracy remains unverified.

Planning and blind review retain the full notes. Drafting and feedback use complete evidence paragraphs/neighbours for long notes, preserving explicit qualifications elsewhere and falling back to full notes when necessary. Cached concepts are reused for remediation, and accepted questions remain preserved across repairs. The normal four-stage structure is unchanged; selective repairs add bounded drafting and review calls.

The 0–5 rubric weights correctness 20%, grounding 15%, distractors 20%, cognitive alignment 15%, difficulty alignment 10%, clarity 10% and educational value 10%. Defaults require at least 80/100, correctness 5/5, grounding 5/5 and distractors 4/5. Key disagreement, ambiguity, unsupported claims, cognitive/difficulty mismatch or other explicit critical issues reject a question regardless of its total. These thresholds are engineering heuristics, not validated psychometric scores. The default same-model solver can share errors with the writer; an optional second Groq model is configurable.

One repair round preserves items that passed both review stages and requests only failed plan IDs. Replacements are checked against accepted and prior-practice questions. If a complete set cannot pass within the attempt, HTTP-request and time budgets, the app returns an explicit error; it never publishes a partial quiz disguised as complete. Feedback and diagnostic metadata remain private until grading; the summary is available only after all questions are answered.

## Assessment configuration

Existing environment files continue to work; do not overwrite a configured `.env`. No dependencies were added.

| Setting | Default | Purpose |
| --- | --- | --- |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Generation and review model; configurable for your Groq account |
| `GROQ_VERIFIER_MODEL` | blank | Optional Groq model for both review stages |
| `PROVIDER_VALIDATION_RETRIES` | 1 | Structural retries after the initial Instructor attempt |
| `PROVIDER_RATE_RETRIES` | 2 | Maximum bounded rate-limit retries per stage |
| `PROVIDER_MAX_WAIT_SECONDS` | 20 | Cumulative rate/pacing wait ceiling per stage |
| `ASSESSMENT_MAX_ATTEMPTS` | 3 | Initial draft plus any repair drafts |
| `ASSESSMENT_REPAIR_ROUNDS` | 2 | Maximum selective repair rounds |
| `ASSESSMENT_REQUEST_BUDGET` | 24 | Actual HTTP requests, including retries |
| `ASSESSMENT_MAX_OUTPUT_TOKENS` | 14000 | Per-call output ceiling |
| `ASSESSMENT_QUALITY_THRESHOLD` | 80 | Weighted acceptance threshold |
| `ASSESSMENT_MIN_CORRECTNESS` | 5 | Correctness minimum on the 0–5 rubric |
| `ASSESSMENT_MIN_DISTRACTORS` | 4 | Distractor minimum on the 0–5 rubric |
| `QUIZ_DEADLINE_SECONDS` | 90 | Whole preparation deadline |

`ASSESSMENT_TARGETS` can override the table with a JSON object, for example `{"easy":[40,50,10,0],"medium":[10,40,40,10],"hard":[0,20,40,40]}`. Every row must contain four nonnegative integer percentages summing to 100. Generation temperature remains 0.2 and review temperature 0. Request timeouts, short rate-limit waits, structural retries, total deadline and request budget all apply together. Logs contain counts, timings and error categories, not source passages, reviewer prose or provider credentials.

The service serializes calls per model within one process and respects shared cooldowns across requests. Long waits return a safe 429 and `Retry-After` without another provider call. Numeric diagnostic logs distinguish daily/minute token and request limits; unknown limits are not guessed. Pacing estimates do not measure billed tokens or synchronize other deployments using the same account.

## Assessment review and practice API

New generated question objects and batch responses add an opaque `assessment_id`; existing question and grading fields remain. `POST /api/quiz/submit` adds concept, cognitive level, category, selected/correct answer text and an indicated misconception to the existing explanation fields. The backend uses the first valid submission and idempotent same-answer replay, not client scores.

- `GET /api/quiz/assessments/{assessment_id}` returns counts, percentage, concept/cognitive/category groups, indicated misconceptions and suggested topics. It returns 409 until the assessment is finished, 404 for an unknown ID and 410 for a retained expired record.
- `POST /api/quiz/assessments/{assessment_id}/practice` accepts `{"question_count":5,"difficulty":"medium"}`. Topics are derived from wrong answers server-side. The app retains original notes, lesson and persona, supplies previous objectives/questions to planning/review, and caches the prior concept analysis as context. Requests cannot provide their own mastery score or weak-topic list.

Assessments share the existing bounded, locked, in-memory quiz store and TTL. Restarting removes all state; use one worker. Diagnostics describe this assessment only. “Demonstrated understanding” means at least two recorded correct answers in that group with no mistakes, not durable mastery. A mistake means additional practice is needed, and fewer than two correct observations without mistakes means insufficient evidence. No graph progression is implemented.

## Phase 2.5 benchmark

The [Phase 2.6 report](backend/evaluation/PHASE26_RESULTS.md) adds actual rate diagnostics and a zero-provider-call SDK replay. Live evaluation automatically stops on unresolved quotas and records unattempted cases. `uv run --frozen python -m evaluation.payload_replay --long` measures request characters only; it does not certify token savings or educational quality.

`backend/evaluation/assessment_cases.json` includes eight subject areas plus insufficient, repeated, contradictory and injected-source cases, with development and held-out labels, source facts and answer probes. These fixtures/probes need independent human calibration; an engineering-authored key is not a validated educational instrument.

```powershell
cd E:\game\backend
uv run --frozen python -m evaluation.assessment_benchmark
uv run --frozen python -m evaluation.assessment_benchmark --live --ids gradient tcp oop --count 1 --pause 45 --max-requests 24 --output ../exports/assessment-run.json
uv run --frozen python -m evaluation.assessment_benchmark --live --ids deadlock normalization --count 5 --repeats 2 --max-requests 32 --output ../exports/assessment-batches.json
uv run --frozen python -m evaluation.assessment_metrics ../exports/assessment-run.json
```

The default command is an offline inventory and makes no API calls. Live evaluation is opt-in, uses synthetic educational passages and the existing Groq configuration, and saves all completed and failed runs. `--revision b1c7627` evaluates the pinned baseline without changing the checkout; `--source-root` accepts another local snapshot. Per-request hooks measure actual requests and reported token usage; stage traces retain blueprint/review/repair outcomes for fixture-only debugging. Deterministic structural/quote/leakage checks, same-model judgments and manual judgments are reported separately. The ordinary tests mock provider responses and do not prove live educational quality. See [the Phase 2.5 results](backend/evaluation/PHASE25_RESULTS.md) for actual runs, failures and limitations.

- **The Gen Z Tutor** (`gen_z_tutor`): short conversational explanations, encouraging language, relatable analogies and modern examples.
- **The Socratic Professor** (`socratic_professor`): guiding questions, step-by-step reasoning and explicit factual explanations.
- Click **Start Learning** to generate a title, explanation, 3–5 key takeaways, and practical example. Below the lesson, choose the number of questions (5–20, default 5), then use **Take Quiz**.
- Return to the lesson after an incorrect answer, generate another check, regenerate the lesson, or try another persona. Returning to an existing lesson quiz reuses its result without another API request.
- Changing the question count or difficulty clears only the cached quiz, preserving the lesson. Source/persona changes and regeneration clear dependent state. Request epochs prevent older lesson, quiz, or grading responses from overwriting newer choices.
- Model output is rendered as plain React text, including literal formatting characters; no unsanitized HTML is injected.

- Responsive dark React interface with a source editor, character count, sample educational text, loading indicators, and accessible radio controls.
- A question-count selector with every whole number from 5 through 20, defaulting to 5.
- Exactly the requested number of distinct questions, each with one correct answer and three distinct distractors.
- Shuffled choices with random UUIDs; the generation response does not identify the correct choice.
- Server-side grading, per-question feedback, previous/next navigation, answered/correct counters, and a final score.
- Another quiz retains the educational source and selected count. Return to the lesson to change the count; edit the source to change content.
- Zustand manages source text, quiz, selection, result, status, and errors. Duplicate generation and submission are blocked.
- Expiring, bounded in-memory quiz storage with a lock protecting grading and creation.
- Safe structured errors, explicit CORS, environment configuration, deterministic tests, and a CI workflow.

There are no hardcoded quizzes or fallback quizzes in the running application. “Try an example” fills the editor with educational text and still requires real generation.

**Verification status:** automated validation uses mocked provider responses, including the real Groq SDK and Instructor parser over an in-memory HTTP transport. Live Groq generation and server-side grading have also been verified in the browser using a public educational example and a configured backend API key. See `HANDOFF.md` for executed checks and the complete file inventory.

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
    UI->>API: POST /api/quiz/generate {text, question_count}
    API->>API: Pydantic request validation
    API->>AI: Source, requested count, exact-length batch schema
    AI->>Groq: Extract concepts, draft questions, solve independently, review feedback
    Groq-->>AI: Pydantic results for each stage
    AI-->>API: Reviewed draft batch with private explanations
    API->>Store: Atomically store every question's IDs and timestamps
    API-->>UI: questions array with UUIDs and shuffled public options
    Learner->>UI: Choose and submit one answer
    UI->>API: POST /api/quiz/submit {quiz_id, selected_option_id}
    API->>Store: Validate expiry, membership, original submission
    Store-->>API: Grading result
    API-->>UI: Result and correct option UUID
    UI-->>Learner: Feedback, next question, final score
```

The API layers separate routes, schemas, the provider service, quiz construction, and temporary storage. Source text is sent to Groq for inference; it is not stored in the quiz store. Treat pasted text as untrusted data in the system prompt. Structural validation does not prove educational accuracy; verify generated questions against the source.

The website uses the lesson flow below. The direct-source practice endpoint above remains available for API compatibility, but has no separate section in the website:

```mermaid
sequenceDiagram
    actor Learner
    participant UI as React + Zustand
    participant API as FastAPI
    participant AI as Instructor + Groq
    participant Lessons as In-memory lessons
    participant Quizzes as In-memory questions
    Learner->>UI: Source + persona; Start Learning
    UI->>API: POST /api/lessons/generate
    API->>API: Validate source and predefined persona
    API->>AI: Trusted persona instructions + untrusted source
    AI-->>API: Pydantic LessonSchema
    API->>Lessons: Store source, persona, lesson and expiry
    API-->>UI: LessonResponse + lesson_id
    UI-->>Learner: Explanation, takeaways, example
    Learner->>UI: Take Quiz
    UI->>API: POST /api/lessons/{lesson_id}/quiz {question_count}
    API->>Lessons: Retrieve nonexpired lesson and persona
    API->>AI: Original notes as evidence, with lesson and persona as context
    AI-->>API: Independently reviewed question batch
    API->>Quizzes: Atomically store correct option IDs
    API-->>UI: Public questions + four shuffled options each
    Learner->>UI: Select and submit an answer
    UI->>API: POST /api/quiz/submit
    API->>Quizzes: Verify answer without inference
    API-->>UI: Grading feedback
```

`LessonService` resolves context and orchestrates lesson checks. The shared provider service centralizes settings, retries and safe errors across practice quizzes, lessons and lesson quizzes. Lesson regeneration invalidates stale frontend quiz state; stored records expire independently.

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
GROQ_MODEL=openai/gpt-oss-120b
FRONTEND_ORIGIN=http://localhost:5173
QUIZ_TTL_SECONDS=1800
QUIZ_STORE_CAPACITY=1000
LESSON_TTL_SECONDS=1800
LESSON_STORE_CAPACITY=200
PROVIDER_TIMEOUT_SECONDS=20
GENERATION_DEADLINE_SECONDS=45
QUIZ_DEADLINE_SECONDS=90
```

Then start one worker:

```powershell
uv run --frozen uvicorn app.main:app --host 127.0.0.1 --port 8001 --workers 1
```

For development you can add `--reload`; quizzes disappear when the process reloads. Never run multiple workers or multiple backend replicas with this storage implementation.

### Frontend terminal

```powershell
cd E:\game\frontend
npm ci
Copy-Item .env.example .env
npm run dev
```

Open [http://localhost:5173](http://localhost:5173) or [http://127.0.0.1:5173](http://127.0.0.1:5173). For local development, the backend explicitly allows both loopback hostnames on the configured port. Other hosts, schemes, and ports are not added automatically.

The frontend environment file contains only:

```dotenv
VITE_API_BASE_URL=http://localhost:8001
```

The backend defaults documented here use port 8001 to avoid conflicting with other local applications on port 8000. If port 8001 is occupied, choose another free port and update `VITE_API_BASE_URL` to match, then restart Vite. The Vite port is fixed at 5173 to avoid accidentally changing the allowed origin. Environment examples are safe to track; real `.env` files are ignored.

### AI provider configuration

The selected default, `openai/gpt-oss-120b`, is listed in [Groq's supported models](https://console.groq.com/docs/models). Access can depend on your account and model permissions. Set `GROQ_MODEL` to an available JSON-capable Groq text model if your account requires a different model.

Every model call uses Instructor and a Pydantic schema. Lessons on the configured GPT-OSS models use typed tool-call output; quiz stages retain JSON mode. Quiz generation analyzes the full original notes and validates its evidence quotes against them. The drafter references validated plans, so the server can attach the exact objective and quotes without asking the model to retype them. A separate blind solver checks the questions and options, followed by an audit of the feedback. Code checks the count, evidence references, duplicate wording, option IDs, and review coverage. One repair pass replaces only rejected questions. The server stores the batch only after all items pass. See [the live comparison and evaluation procedure](backend/evaluation/README.md).

Each Groq request has a 20-second timeout and each stage is bounded by `GENERATION_DEADLINE_SECONDS` (45 seconds by default). Each complete quiz API attempt is limited by `QUIZ_DEADLINE_SECONDS` (90 seconds by default). Lesson quizzes and weak-topic practice allow six minutes overall in the browser, including at most six resumptions after explicit short provider cooldowns (60 seconds or less) or provider timeouts. Known temporary provider outages also resume with bounded 3–15 second backoff. A countdown uses the exposed `Retry-After` header. Longer/unknown limits stop automatic recovery; **Try quiz again** can resume without regenerating the lesson. Changing the source or tutor cancels delayed retries. The direct-source compatibility API keeps its 125-second browser timeout.

Interrupted assessments retain only validated stage outputs and their blind-review option order in private, process-local checkpoints (at most 32, using `QUIZ_TTL_SECONDS`, default 30 minutes). Identical inputs resume completed stages; changed notes, lesson, persona, count, difficulty or practice context use separate checkpoints. The HTTP request budget remains cumulative across resumptions. Actual rate limits, provider timeouts and temporary provider outages preserve progress. Success and nonrecoverable errors discard the checkpoint; restarting clears all checkpoints. Expired entries are cleaned on the next lookup. Checkpoints can retain source-derived content in memory until cleanup, and are neither persistent nor shared across workers.

The SDK's automatic retries are disabled. Instructor/Pydantic validation remains mandatory; structural retries use compact field/constraint hints rather than replaying the full rejected output. The validation retry count is configurable (one by default), and recognized provider JSON/tool-generation failures use that same bound. Planning selects numbered passages from the full original notes; the server attaches their exact source text and validates the original blueprint constraints. Category aliases normalize labels only; independent cognitive and factual review still applies. Lessons and quizzes share bounded rate retries, a cumulative wait ceiling and model cooldowns. Token estimates can pace requests but cannot create rate-limit errors without an actual provider cooldown. Authentication/configuration errors are not retried as malformed output. Stage logs contain elapsed time and token counts without notes or answer text.

Review stages also select numbered source sentences; the server resolves these to exact quotes before normal Pydantic checks. Provider schemas inline nested definitions and omit redundant field-title metadata without removing constraints. A failed structural correction and its retry count survive cooldowns. Truncated output gets one larger retry within the same validation-retry bound, global output ceiling and known provider token allowance. Pacing includes reserved output tokens; requests that the provider reports as larger than its entire minute bucket stop with an actionable 422 rather than an impossible retry loop. Larger quizzes remain subject to source coverage and provider allowances.

Generated questions explicitly ask for an answer supported by the notes. An unestablished alternative is not a second supported answer in that task; general questions still reject underdetermined alternatives. The designated answer always needs exact source evidence, no missing assumptions and one defensible key. Unsupported or stronger claims, cognitive mismatches, difficulty mismatches and low quality scores still block publication. Negative or inconsistent audit judgments are rejected per question rather than retried merely to obtain repair prose. Recall warm-ups in mixed quizzes are honestly labeled/audited as Easy; other items retain their requested difficulty. Drafting uses medium reasoning on GPT-OSS models; review and other stages use low reasoning. The reviewer describes the task operation before classifying it, with explicit field-level definitions and bounded output allowances. Blind review receives original notes and rubric targets to evaluate independently, while the generated lesson, answer key, rationales and writer confidence are withheld. Rubric targets are assessment criteria, never factual evidence or proof that a question matches them.

Without a key, `/api/health` still works and quiz generation returns a clear 503 configuration error. Provider failures never produce a fabricated quiz.

### Persona and lesson configuration

After starting both apps, paste educational notes, choose a tutor and click **Start Learning**. In the lesson, choose 5–20 questions and a difficulty, then click **Take Quiz**.

The authoritative persona registry is `backend/app/personas.py`. Each immutable entry has an ID, display name, description, system instructions and tone rules. API validation accepts only the two predefined IDs; arbitrary client-supplied system prompts are rejected. Frontend display metadata and matching TypeScript IDs are in `frontend/src/types/lesson.ts`. Update both sides and tests when deliberately adding an approved persona.

All lesson inference also uses `instructor.from_groq` with `LessonSchema` directly as its response model. This internal schema assesses source sufficiency; unusable source returns 422 rather than storing an invented lesson. Lesson quizzes use the original submitted notes as their factual source. The generated lesson and persona guide topic coverage and phrasing, and cannot override the original notes.

The application supplies the selected persona as Instructor validation context. Gen Z explanations must directly address the learner with you/your; Socratic explanations must include a guiding question followed by a substantive explanation. These are basic structural style checks, not a complete measure of teaching quality. Failed checks participate in Instructor's bounded retries.

The new lesson environment variables have defaults, so an existing Phase 1 `.env` continues to work. Do not overwrite a configured `.env` with the example. No new dependencies or lockfile changes were needed for Phase 2.

## API documentation

Interactive API documentation: [http://localhost:8001/docs](http://localhost:8001/docs). All request bodies are JSON; there are no upload or URL-ingestion endpoints. Markdown is processed as educational text, not rendered as HTML. Links in pasted content are never fetched.

### `POST /api/lessons/generate`

```json
{"text":"Gradient descent minimizes a loss function by moving against its gradient.","persona":"gen_z_tutor"}
```

Source text is trimmed and has the same 20–12,000-character bounds as practice input. Persona defaults to `gen_z_tutor`. Empty, invalid, excessive or non-string input, unknown personas, extra fields, and insufficient educational content return 422.

The response contains `lesson_id` (UUID), `persona`, `title`, `explanation`, `key_points` and `example`. `LessonSchema` requires a 1–160-character title, an 80–6,000-character explanation, 3–5 nonempty normalized-distinct key points of at most 500 characters each, and a 20–1,500-character example. Its internal `source_sufficient` assessment is excluded from the public response. The original source is stored server-side and is not returned in that response.

### `POST /api/lessons/{lesson_id}/quiz`

Send a JSON object with `question_count` (5–20, default 5) and optional `difficulty` (`easy`, `medium` or `hard`; default `medium`):

```json
{ "question_count": 10, "difficulty": "medium" }
```

The backend retrieves the stored lesson and persona, verifies expiry, generates exactly the selected count through Instructor/Pydantic, checks expiry again, and atomically stores the batch. The response is `{ "questions": [...] }`; each question has `quiz_id`, `question`, `difficulty`, and four `options` containing opaque `id` and `text` values. There is no answer key in the response.

Use the existing `/api/quiz/submit` endpoint to grade it. Each invocation of the lesson-quiz endpoint creates a new question batch; returning to a cached quiz in the frontend avoids another request. This separate endpoint leaves the practice API contract unchanged.

### `GET /api/health`

Returns `200 {"status":"ok"}` without contacting Groq. This reports application liveness, not provider readiness.

### `POST /api/quiz/generate`

```json
{"text":"Paste educational source material here, with enough detail for your selected number of questions.","question_count":10}
```

Surrounding whitespace is stripped. The source must contain 20–12,000 Unicode code points. `question_count` must be a JSON integer from 5 to 20; it defaults to 5 when omitted. Strings, booleans, fractions, and counts outside the range are rejected before calling Groq. Non-string text, missing text, and extra fields are also rejected. Optional `difficulty` accepts `easy`, `medium` (default), or `hard`.

The response is an object with a `questions` array containing exactly `question_count` entries. **Each question entry** has this shape (illustrative values, not a live inference result):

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

Each question has an opaque `quiz_id`, a `difficulty`, and four shuffled public options. Answer IDs, evidence, rationales, and explanations are not exposed before grading. The full batch is stored atomically: insufficient capacity produces 503 without retaining a partial quiz.

### `POST /api/quiz/generate/single`

Send `{"text": "...", "difficulty": "medium"}` to get exactly one public question object with four options, using the original Phase 1 question shape plus the additive difficulty field. The existing `/api/quiz/generate` route retains its five-question default and batch wrapper. Both routes use the same review pipeline.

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

Submit one question at a time using that question's `quiz_id`. Grading verifies UUID syntax, question existence, expiry, option membership, and correctness without calling the LLM. The **first valid answer to each question is final**. Repeating that same answer returns the same result until expiry, making network retries safe. Submitting a different answer after grading returns 409. An invalid option never consumes the attempt or reveals the answer. Grading one question does not reveal answers to the others. The existing grading fields are preserved. New quizzes also return an `explanation`; incorrect answers include `selected_option_rationale` and `takeaway`. The frontend retains each question's selection/result and calculates a final score from the backend grading results.

### Error contract

```json
{"error":{"code":"quiz_expired","message":"This quiz has expired. Generate a new question."}}
```

| Status | Meaning |
| --- | --- |
| 422 | Invalid body/persona, insufficient source, text bounds, question count, UUID, or option |
| 404 | Unknown lesson/quiz, or an expired record already removed during cleanup |
| 409 | A different answer was submitted after grading |
| 410 | Lesson/quiz has expired and its record is still retained |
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

Backend coverage includes question counts at 5 and 20, exact batch lengths, invalid count types and bounds, normalized duplicate questions/answers, atomic batch storage, Markdown, shuffled UUID options, answer-key security, grading, idempotency, concurrency, expiry/capacity, provider failures, total deadlines, missing configuration, and CORS. Transport tests use the real SDK and Instructor parser with `httpx.MockTransport` to verify JSON/tool-call responses, provider-output recovery and bounded retries.

Phase 2 adds both personas, trusted prompt selection, strict lesson constraints, insufficient-source rejection, lesson context/expiry/capacity, lesson quiz batches, and end-to-end SDK/Instructor lesson-to-grading tests. Frontend tests add persona selection, lesson rendering/loading, source/persona switching, stale responses at all request stages, safe text rendering, cached transitions, regeneration and error recovery. Quiz UI tests cover the integrated lesson-to-quiz flow; direct practice API tests remain in place. CI discovers the new tests automatically and requires no Groq secrets. See `HANDOFF.md` for actual results and limited live checks.

```powershell
cd E:\game\frontend
npm ci
npm test
npm run typecheck
npm run lint
npm run build
npm audit
```

Frontend tests cover the 5–20 selector, requested count propagation, text validation, loading, duplicate guards, API contracts, timeouts, option order, grading, previous/next navigation, retained selections, final scores, error recovery, and source/count retention for another quiz. `npm run preview` serves the production build for local inspection.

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
- Quiz storage is process-local and bounded to 1,000 question records by default; each generated quiz consumes 5–20 records. Records contain UTC creation/expiry timestamps and expire after 30 minutes. Restarting loses every quiz. A lock protects mutations within one process, not across workers.
- Expired records are removed on the next creation, so their IDs return 404 after cleanup and 410 while still retained. A full store returns 503; capacity is not an inference quota and does not prevent upstream calls.
- Lessons are also process-local: the default limit is 200 lessons with a 30-minute TTL. Records retain original source text, selected persona, generated content, and UTC creation/expiry timestamps. A lock protects access; restarting clears both lesson and quiz stores. Source text therefore remains in server memory until expiry cleanup or process exit.
- Persona-led lessons use 5–20-question quizzes. There is no separate practice section in the website and no mastery/unlocking system.
- There are no prerequisite graphs, visual or historical skill trees, persistent progress, PDF/file/URL ingestion, mastery assessment, XP, or accounts.
- Input and structured output constraints reduce invalid responses but cannot guarantee that a generated question is factually correct or pedagogically useful.
- Longer quizzes need source material with enough distinct ideas. Sparse text can lead to a clean validation error after bounded retries. The reviewer can miss errors, especially subtle assumptions and answer ambiguity. A passing quiz is not a guarantee of accuracy.
- Live Groq generation and grading were verified with `openai/gpt-oss-20b`. Availability depends on the configured account; an unavailable model returns configuration guidance. Automated provider output remains simulated and explicitly confined to tests.
- This private project has an all-rights-reserved notice; no open-source license has been selected.

## Roadmap

| Phase | Scope | Status |
| --- | --- | --- |
| 1 | Core Validation Loop | Complete; automated checks and live Groq generation/grading verified |
| 2 | Persona Injector and personalized lesson engine | Complete; automated and live verification recorded in HANDOFF.md |
| 3 | Graph Architect | Planned |
| 4 | Persistence & Polish | Planned |

The lesson and quiz services accept source/context independently of the UI. Future graph nodes can call the same services while retaining the server-side grading boundary. No Phase 3 graph integration is implemented.

## Source handoff and publication

Source lives in the existing `E:\game` checkout. Export all project source files, tests, lockfiles, environment examples, CI and documentation:

```powershell
cd E:\game
powershell -ExecutionPolicy Bypass -File .\scripts\export-source.ps1
```

The default output is `exports/text-to-skill-tree-phase2.zip` with `SOURCE-MANIFEST.sha256`. It excludes real environment files, Git metadata, dependencies, build output, caches and runtime files. Pass `-ArchiveName another-name.zip` to choose a different filename. Review existing work before extracting the archive over another local clone.

Normal publication from this existing checkout is:

```powershell
git status
git add -A
git diff --cached
git commit -m "feat: implement phase 2 personalized AI lessons"
git push origin main
```

Use the existing authorized account. Do not force push or rewrite Phase 1 history. The engineering handoff records identity and verification checks; the final delivery reports whether publication actually occurred. The private project retains its all-rights-reserved notice, and third-party dependencies retain their licenses.
