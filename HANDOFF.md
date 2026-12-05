# Phase 2 engineering handoff

## Quiz quality update — 2026-11-09

All quiz entry points use concept analysis, exact source quotes, a draft, a blinded solver, and a separate feedback audit. One repair pass replaces only rejected questions. Tutor quizzes use the original notes for facts and the generated lesson for scope. Difficulty defaults to medium, and the website retains the 5–20 question selector. API callers who need the original one-question shape can use `POST /api/quiz/generate/single`. Grading is local and returns reviewed explanations only after submission.

See [the evaluation report](backend/evaluation/README.md) for the ten-passage dataset, scored samples, token usage, rate-limit failures, and reproduction commands. The automated suite uses mocked responses: 150 backend and 50 frontend tests, plus lint, type checking and production build.

## Integrated learning flow update — 2026-10-24

The website now opens directly into tutor-led learning. The separate Phase 1 practice section and mode switch are removed. Paste notes, choose a tutor, read the lesson, then select 5–20 questions below it. Lesson quizzes return a batch using the existing exact-count validation, atomic storage, navigation, answer retention and scores. Changing the count clears cached questions while preserving the lesson. The direct-source practice API remains available for compatibility.

`POST /api/lessons/{lesson_id}/quiz` now requires a JSON object, e.g. `{"question_count": 10}` (an empty object defaults to 5), and returns `{"questions": [...]}`. The original single-question response is superseded. Updated frontend and backend must run together.

The UI copy is shortened: one heading and subtitle, concise input/tutor labels, a quiet empty state, and direct correct/incorrect feedback. Promotional badges, mode cards, journey slogans, repeated footnotes, and footer taglines are removed.

Verification for that update: 129 backend tests and 49 frontend tests passed; TypeScript, ESLint, Ruff checks/format, production build and diff whitespace checks passed. A live browser check generated a tutor lesson and six-question quiz, verified grading, next-question navigation and returning to the lesson. A 320px viewport had equal content/client widths (305px), with no horizontal overflow. Local preview: `exports/integrated-learning-preview.png`.

The sections below record the original Phase 2 delivery and its verification; descriptions of separate modes and single-question checks are historical.

Phase 2 extends the existing implementation in `E:\game`. The baseline was a clean `main` working tree at `4a439000ecc774e89cf5ce7aa6cb132c6f626826` (the user's question-count commit). Phase 1 was not rebuilt. Its 5–20-question practice UI/API and all existing tests are retained.

## Implementation

Two predefined backend personas drive system instructions: `gen_z_tutor` and `socratic_professor`. Each has an immutable ID, display name, description, system instructions, and tone rules. The frontend offers the matching choices in **Learn with a tutor**; **Quiz practice** remains the default and retains the earlier flow.

`POST /api/lessons/generate` validates educational text and persona, invokes Instructor with `LessonSchema`, rejects insufficient source, and stores temporary context. Responses contain a lesson ID, persona, title, explanation, 3–5 takeaways, and example. `POST /api/lessons/{lesson_id}/quiz` retrieves that context and invokes Instructor with `QuizSchema` for one question grounded in the generated lesson. The existing shuffled opaque-ID construction and `/api/quiz/submit` verification are reused.

The provider service shares configuration, bounded retries/timeouts and safe error translation. Application-controlled Instructor validation context enforces direct learner address for Gen Z and a guiding question followed by explanation for Socratic teaching; failures use bounded retries. Source content remains separate from trusted application/persona instructions. Generated strings are rendered as React text. Source/persona changes, lesson regeneration, or leaving the flow invalidate dependent state. Request epochs guard lesson, quiz and grading responses against stale updates. Returning to an existing lesson quiz uses cached state without another API call.

## Executed verification

| Check | Actual result |
| --- | --- |
| `uv run --frozen pytest -q` | 120 passed, including all 75 prior backend tests |
| `ruff check app tests` | Passed |
| `ruff format --check app tests` | Passed |
| `npm test` | 45 passed, including all 25 prior frontend tests |
| `npm run typecheck` | Passed |
| `npm run lint` | Passed |
| `npm run build` | Passed |
| `git diff --check` | Passed |
| Responsive browser review | Desktop and 320px mobile; no horizontal overflow |
| CI configuration | YAML and job structure validated; all original check steps retained |
| Provider integration tests | Actual SDK + Instructor parser over simulated HTTP; no paid inference |
| Live browser checks | Both personas generated lessons and single lesson-grounded questions; correct/incorrect grading and returning to a lesson verified |

Live smoke tests used only a public photosynthesis example and the securely configured backend key, never exposed in output. The Socratic explanation begins with a guiding question and explains the reasoning; the Gen Z prompt uses direct conversational language and relatable analogies. Grounding rules were tightened after reviewing live content. GPT-OSS uses its supported low reasoning effort and a larger lesson output budget after a live JSON validation failure; provider failures remain explicit errors and are never replaced with fabricated content. These checks do not guarantee that every future generated statement is correct.

No dependencies were added. Existing lockfiles are unchanged. CI's existing jobs discover all new tests; only its display name was updated. Remote CI is a separate result reported after any permitted push.

## Local execution

Backend terminal (preserve the existing configured environment file):

```powershell
cd E:\game\backend
uv sync --frozen --python 3.13
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Set your own GROQ_API_KEY if not already configured.
uv run --frozen uvicorn app.main:app --host 127.0.0.1 --port 8001 --workers 1
```

Frontend terminal:

```powershell
cd E:\game\frontend
npm ci
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
npm run dev
```

Open `http://localhost:5173` or `http://127.0.0.1:5173`. Select **Learn with a tutor** for Phase 2. The backend and frontend remain on ports 8001 and 5173 respectively. New optional settings are `LESSON_TTL_SECONDS=1800` and `LESSON_STORE_CAPACITY=200`; existing Phase 1 environment files need no changes. Restart the backend if editing its environment.

## Files and source export

The complete current project inventory follows, including new Phase 2 files. Empty `__init__.py` files establish Python packages. Generated dependencies, caches, runtime data, builds, exports, real environment files and Git metadata are excluded.

```text
.github/workflows/ci.yml
.gitignore
HANDOFF.md
LICENSE
README.md
backend/.env.example
backend/app/__init__.py
backend/app/api/__init__.py
backend/app/api/routes/__init__.py
backend/app/api/routes/health.py
backend/app/api/routes/lessons.py
backend/app/api/routes/quiz.py
backend/app/config.py
backend/app/errors.py
backend/app/main.py
backend/app/personas.py
backend/app/schemas/__init__.py
backend/app/schemas/lesson.py
backend/app/schemas/quiz.py
backend/app/services/__init__.py
backend/app/services/lesson_service.py
backend/app/services/llm_service.py
backend/app/services/quiz_service.py
backend/app/storage/__init__.py
backend/app/storage/lesson_store.py
backend/app/storage/quiz_store.py
backend/pyproject.toml
backend/tests/__init__.py
backend/tests/conftest.py
backend/tests/test_error_handling.py
backend/tests/test_health.py
backend/tests/test_instructor_integration.py
backend/tests/test_lessons.py
backend/tests/test_quiz_generation.py
backend/tests/test_quiz_schema.py
backend/tests/test_quiz_submission.py
backend/uv.lock
frontend/.env.example
frontend/eslint.config.js
frontend/index.html
frontend/package-lock.json
frontend/package.json
frontend/public/favicon.svg
frontend/src/App.tsx
frontend/src/components/Icon.tsx
frontend/src/components/LessonPanel.tsx
frontend/src/components/PersonaSelector.tsx
frontend/src/components/QuizPanel.tsx
frontend/src/components/SourceEditor.tsx
frontend/src/index.css
frontend/src/main.tsx
frontend/src/services/api.ts
frontend/src/store/quizStore.ts
frontend/src/test/App.test.tsx
frontend/src/test/api.test.ts
frontend/src/test/fixtures.ts
frontend/src/test/lessons.test.tsx
frontend/src/test/setup.ts
frontend/src/test/store.test.ts
frontend/src/types/lesson.ts
frontend/src/types/quiz.ts
frontend/tsconfig.json
frontend/vite.config.ts
scripts/export-source.ps1
```

Create the source-only ZIP with a per-file SHA-256 manifest:

```powershell
cd E:\game
powershell -ExecutionPolicy Bypass -File .\scripts\export-source.ps1
```

The result is `exports/text-to-skill-tree-phase2.zip`. All new and modified sources are included. Extract into another local clone only after reviewing/backing up matching files. No commit authorship or Git metadata is transferred by extraction.

## Publishing preflight and conditions

The repository is `https://github.com/DenishShiroya22/text-to-skill-tree`, branch `main`. The initial remote tip was `ec932493f625ad8d8b693739daeee2e0a9918751`; the local branch also contained two existing user-authored Phase 1 commits. A normal push preserves and publishes that existing history alongside Phase 2.

The connected GitHub profile and the existing HTTPS Git credential were independently verified as `DenishShiroya22`. Repository push/admin access is available. Existing Git author and committer configuration matched the connected profile and the user's Phase 1 commits. GitHub also associated the configured email with the intended account on the remote commit; main was verified unprotected. No global or repository identity configuration was changed. The credential's API permissions did not allow checking private email verification status; no password/token was requested or printed. No GitHub CLI was installed. Normal Git commit/push uses the existing personal HTTPS credential, not a replacement bot workflow.

Publication is conditional on final local checks, unchanged identity/target, a reviewed staged diff containing only Phase 2 changes, and preservation of Phase 1 history. The final engineering report supplies the actual commit SHA, branch, push result, and any CI result. No pull requests, comments, reviews, force pushes, or history rewrites are part of this workflow.

If publication cannot satisfy those conditions, use the complete ZIP or the preserved working tree and publish manually:

```powershell
git status
git add -A
git diff --cached
git commit -m "feat: implement phase 2 personalized AI lessons"
git push origin main
```

## Limitations and Phase 3 readiness

- Both stores are bounded, process-local, and use locks. Use one backend process only. Restarting loses all lessons/questions. Default lesson TTL is 30 minutes with capacity 200; question TTL is 30 minutes with capacity 1,000.
- Lesson context includes source text, persona, generated lesson and UTC timestamps. Expired records return 410 while retained, then 404 after insertion-time cleanup. Full stores return 503.
- Lesson checks contain one question. The separate 5–20-question practice mode is preserved; neither is a three-question mastery/unlocking system.
- No accounts, authentication, persistent progress/history, graphs, skill-tree nodes, XP, PDF ingestion, RAG or other future-phase features were added.
- Pydantic validates structure, not factual truth. Persona prompts enforce grounding and hypothetical analogies, but generated educational content still needs human judgment. Plain-text rendering prevents HTML injection; prompt-injection resistance is not absolute.
- The private project's all-rights-reserved notice remains unchanged. Third-party dependencies retain their licenses.

Future graph nodes can call the independent lesson/context and quiz services. Phase 3 and Phase 4 remain planned; no graph integration was implemented.
