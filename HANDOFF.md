# Phase 2 engineering handoff

## Full website generation inspection — 2026-12-07

Baseline: clean `main` at `536a54c67cdd7beb298d591f9a7b70bcff87bf80`. Neither local server was running at the start. Both were restored on the documented loopback ports. Browser testing used the user's 791-character gradient-descent paragraph, five questions and the default Medium target. The lesson path succeeded, while quiz generation reproduced short TPM waits, repeated schema failures and later safe quality rejections. This was not solely a connectivity problem or a daily-quota problem.

Implementation findings and repairs:

- Structural reask hints were lost across a 429, resetting the same correction on every resume. Checkpoints now preserve the correction, retry count and any bounded output-budget adjustment. The cumulative 24-HTTP-request assessment budget still applies across resumptions.
- Reviewer evidence copying introduced paraphrases, concatenated quotes and quotes over 500 characters. Planning and both review stages now select numbered exact source sentences. Referenced review models resolve IDs before the existing canonical quote/coverage validators; unknown IDs are rejected. Full source remains available. Exact membership prevents copying errors; it does not itself prove entailment.
- Nested provider schemas and unnecessary field-title metadata added size and confusion. An equivalent inline schema retains the same Pydantic validators, constraints and application field names. Planning uses each task's primary concept rather than asking the provider to repeat supporting references. Cognitive slots and per-plan task requirements are explicit.
- A blanket unknown-alternative rule incorrectly rejected source-support selection tasks. Published questions now state that answer criterion before blind review. Unknown alternatives may fail that criterion, while an unknown key, two supported answers, missing assumptions on an entailed answer, stronger claims, poor rubric scores and mismatched task levels remain rejection conditions. General questions retain the strict alternative rule. Negative feedback flags also reject even when the reviewer omits repair prose.
- Medium quizzes include recall warm-ups, yet the old per-item checker required every question to be Medium. Recall items now have an honest Easy target. Definitions distinguish isolated recall from causal explanation. The blind reviewer receives per-item rubric targets as criteria to evaluate independently, with explicit instructions to report mismatches; it never receives the generated lesson, proposed key, option annotations, inference or writer confidence. Cognitive and per-item difficulty mismatches still reject. Difficulty instructions now scale task complexity separately from cognitive type, so Easy comprehension and Hard multi-step explanation are not defined as impossible combinations. This reduces calibration confusion but does not eliminate same-model bias.
- Output-length exhaustion had been translated to an unexplained invalid-quiz error. Truncated responses have one bounded retry with more output room, capped by configuration and, when known, the provider token allowance after prompt tokens and a buffer. Retry state survives a quota pause. Drafting uses medium reasoning; review, analysis, lesson and feedback use low reasoning. The reviewer describes the observable task operation before classifying it, with explicit field-level definitions. A matched replay of five captured questions changed from four inconsistent recall classifications to all five passing blind and feedback review; this narrow diagnostic is not a model benchmark.
- TPM pacing had counted input only, although actual provider diagnostics showed reservation for the response too. Pacing now includes that reservation. A provider-reported request larger than its entire minute bucket returns a safe actionable 422. The browser allows six resumptions within six minutes, while long/unknown cooldowns still stop automatic retries. Source/tutor changes still cancel delayed work.
- Lesson presentation removes repeated takeaway sections and internal source-sufficiency flags from the explanation display. The original separate takeaway/example fields remain visible. The teaching prompt now explicitly preserves uncertainty in analogies and discourages hyperbole. This is not a semantic lesson validator: live lessons still overstated eventual arrival in an analogy, so lesson factual fidelity remains an observed limitation; original notes remain the quiz authority.

All model requests still use Instructor/Pydantic, the Groq provider and the existing secure grading/storage boundary. No graph, persistent profile, external framework or provider was added. The default selective repair allowance is now two rounds/three drafts within the existing cumulative 24-HTTP-request budget; an explicit lower configured allowance remains respected. Tests cover exact evidence IDs, missing assumptions, stronger keys, support-selection scope, negative audits without repair prose, retry persistence, truncation bounds, output reservation, impossible requests, preserving four accepted items through two repairs and lesson display cleanup. These implementation checks do not establish Phase 3 acceptance.

Final model configuration: the repository default, example and ignored local configuration now use `openai/gpt-oss-120b`. The original 20B profile repeatedly failed structured generation/review and reached its daily allowance. The larger model also required calibration/repair changes; no controlled comparative accuracy or speed claim is made. A five-question captured-batch review passed after clarification of task definitions, review field order and reasoning settings. The account also listed `qwen/qwen3.8-27b`; one captured-batch audit passed there, but its subsequent lesson request was rejected with a reported TPM limit of 1,000 and 2,334 requested. The temporary Qwen profile was removed and the main model restored. No new provider, credential, account, paid plan or automatic model fallback was added.

Final live website outcome: the user's original paragraph, Gen Z tutor, five questions and Medium reached four fully verified questions through two selective repair rounds. The last feedback check then failed with a transient provider connection error. This exposed an additional recovery gap: known `provider_unavailable` failures now preserve checkpoints, and the browser resumes them with bounded 3–15 second backoff under the same six-resumption/six-minute and cumulative request limits. Configuration/authentication/quality errors are not treated as temporary outages. The original lost checkpoint could not be recovered retroactively. A fresh attempt was stopped at analysis by actual daily exhaustion: **196,407 / 200,000 used, 5,590 requested, Retry-After 863 seconds**. Live calls stopped. **No complete quiz or live grading/results journey passed during this session.** This is an external quota blocker plus remaining unmeasured generation reliability, not a successful end-to-end acceptance test.

Verification: **317 backend tests and 65 frontend tests passed**, plus Ruff lint/format, ESLint, TypeScript and production build. Offline real-SDK replay used simulated transport and made zero provider calls; it does not establish live quality. Tests explicitly preserve earlier stages after a 503 at analysis/draft/review boundaries, stop configuration retries, preserve accepted questions across a second repair, and retain critical rejection gates with rubric targets present. Both local servers were left running on ports 8001 and 5173 with normal safe logging. Private diagnostic snapshots and helper scripts from this inspection were removed rather than published. See [the detailed inspection record](backend/evaluation/WEBSITE_INSPECTION_2026-12-07.md).

## Quiz cooldown recovery — 2026-12-06

Starting revision: `a4fe93fabe8b8bb836fbfb3ae50789f9805ee286`. The reported 27-second wait exceeded the backend's 20-second wait ceiling, while each manual retry discarded completed assessment stages. Token estimates could also return a local 429 without a real provider rejection. Invalid structured outputs caused Instructor to replay the entire failed response on retry, further increasing request size.

The backend now retains validated stage results and stable blind-review shuffles in bounded private checkpoints, keyed by the complete assessment input. Rate-limit/timeouts preserve progress; completion and nonrecoverable errors discard it. The existing 24-request budget is cumulative across resumptions. Capacity is 32 checkpoints with the quiz TTL (30 minutes by default), cleaned during lookups; active work is protected from eviction. Restarting clears them. Source-derived content remains in process memory until cleanup. Estimates pace requests without fabricating 429s; actual provider cooldowns remain enforced and preserve daily-limit classification.

The browser reads the exposed `Retry-After` header, shows a real countdown and resumes short cooldowns automatically (up to three resumptions within four minutes). Explicit provider timeouts can also resume; long/unknown cooldowns stop automatic retries. Stale input/tutor requests cannot launch delayed retries. A direct **Try quiz again** action retains the lesson. No provider quota is bypassed or increased.

Planning now selects numbered exact source passages, avoiding rewritten quotation errors while keeping the full notes and all original hydrated blueprint checks. Question category aliases normalize labels; cognitive allocation and independent review remain enforced. Draft options explicitly require misconception/selection fields for wrong answers. Metadata list bounds allow up to 20 identified misconceptions and eight missing assumptions; any missing assumption still rejects the question. Compact validation retries retain only field/constraint hints, with no replay of invalid outputs. All model requests still use Instructor/Pydantic and the configured Groq model. No factual acceptance gate was removed.

Verification: **279 backend tests and 62 frontend tests passed**, plus Ruff lint, ESLint, TypeScript/production build and offline real-SDK replay (zero provider calls). Regressions cover interrupted stages, cumulative budgets, changed inputs, checkpoint expiry/capacity, exact passage references, actual versus estimated cooldowns, compact retries, browser retry bounds/countdown, and stale-request cancellation. Live diagnostics demonstrated resuming cached stages without new provider calls. The final five-question/medium browser trial completed analysis and drafting, then Groq rejected review with **daily token exhaustion: 199,975 / 200,000 used, 2,963 requested, Retry-After 1,270 seconds**. The frontend displayed the daily-limit message and stopped automatic retries. A prior lesson regeneration also needed a manual retry after malformed output. No complete live quiz passed in this repair session; earlier trials also encountered structural and semantic-review failures. Educational/Phase 3 acceptance remains unresolved. The running backend retains this trial's checkpoint, subject to TTL and process lifetime.

## Lesson output recovery — 2026-12-06

The reported frontend lesson error was reproduced as Groq HTTP 400 `json_validate_failed`, including malformed JSON and outputs missing required lesson fields. It was intermittent: the same gradient-descent notes could also succeed. The service translated the 400 to a safe 502 immediately; lessons previously bypassed the shared recovery loop.

Lessons on `openai/gpt-oss-20b` / `openai/gpt-oss-120b` now use Instructor's typed tool-call mode, preserving the configured model, Pydantic constraints, source-sufficiency checks and persona validation. Provider JSON/tool-generation errors have bounded recovery under the existing configuration; lessons also participate in short rate retries and cooldowns. Request-size pacing includes tool/response schemas. Strict JSON-schema mode was tested but still produced provider validation failures, so it was not retained. No raw failed-generation text or credentials are logged or returned.

Verification: **268 backend tests passed**, including five new regressions for recognized output failures, retry exhaustion, non-retryable request errors and mixed output/rate failures. Ruff lint/format passed. Both tutors generated live lessons from the user's notes; the Gen Z lesson was then generated through the actual frontend and visibly rendered with its takeaways/example and quiz controls. A Socratic trial also encountered a Pydantic lesson-validation failure before a later successful trial; these checks are smoke tests, not a universal reliability or educational-accuracy claim. The backend was restarted with the fix. Assessment/Phase 3 acceptance remains separate from this lesson repair.

## Phase 2.6 — implemented safeguards, live acceptance blocked

Starting revision: `3128c21bf4e39395ef97e930134eac97e46b0eb2`; its 228 backend and 56 frontend tests passed. The new full suite passes **263 backend tests and 56 frontend tests**, plus Ruff lint/format, ESLint, TypeScript and production build. Existing frontend design, personas, assessment APIs, grading, diagnostics and practice remain intact. The configured generation model, existing local `.env` and dependencies are unchanged. No Phase 3 work was added.

Actual five-question rate diagnostics identified **daily token exhaustion**: 198,844 / 200,000 used, 2,321 requested, despite a full 8,000-token minute bucket and 912 daily requests remaining. A later trial received one enum-invalid analysis response and then another daily-token rejection (200,000 used, 1,420-second Retry-After). It stopped before the other three subjects. The older pilot's individual 429 classes cannot be reconstructed because its reports lacked headers.

The exact historical “small learning rate ensures convergence” item now has a retained regression fixture and fails before AI review. General safeguards compare certainty with evidence; blind review requires per-option entailment/contradiction/underdetermination, exact evidence and missing assumptions. Feedback no longer assumes the proposed key is correct. New shared per-model cooldown/pacing and serialized calls bound retries and preserve local budget errors through the SDK. Default Instructor structural retries decrease from two to one. Full notes remain available to planning/blind solving; drafting/feedback omit redundant metadata and select whole evidence/qualification contexts for long inputs.

The offline real-SDK replay measured input-message characters down 4.45% (short source) and 22.97% (long layout fixture), with four simulated calls on both revisions and **zero provider calls**. Actual completed-quiz tokens, speed and quality improvement are unmeasured: neither live five-question attempt returned a quiz. Do not treat the empty acceptance sample as meeting the zero-defect target. See [PHASE26_RESULTS.md](backend/evaluation/PHASE26_RESULTS.md) for exact diagnostics, raw reports, commands, source fingerprints, test coverage and limitations. Phase 3 remains deferred until representative complete quizzes can be independently reviewed under recovered quotas.

## Phase 2.5 — implemented assessment engine, experimental calibration

The implementation adds planned assessment coverage, explicit cognitive levels, misconception metadata, randomized blind verification, weighted quality gates, request budgets, server-side concept review, and fresh weak-topic practice. It preserves the existing stack, generation model, question-count controls, persona teaching, public question shape, opaque IDs, grading, expiry, and selective repair. No graph, permanent profile, authentication or database was added.

### Audit and root causes

The baseline was clean `main` at `b1c762746f7293aacf5d556ed8b5e2a5aeee20bd`. Existing tests passed (150 backend, 50 frontend). Source inspection confirmed concept extraction, exact quote checks, distinct option IDs, shuffling for users, separate blind solving, private explanations, feedback audit and one selective repair. Weaknesses were unplanned objective coverage, no cognitive allocation or independent cognitive classification, no scored rejection threshold, answer options retaining generator labels/order during review, only light duplicate checks, and no concept-level assessment records. Grading was already correct and idempotent; the frontend already rendered supplied explanation fields. Missing explanations in an old screenshot alone did not prove the current component was broken.

### Reused and new components

- `app/schemas/quiz_quality.py`: reuses analysis, draft and review models; adds blueprint plans, importance, Bloom levels, distractor misconceptions, actual-level review and rubric scores. Evidence normalization permits Unicode punctuation/whitespace equivalents, not invented quotes.
- `app/services/quiz_quality.py`: combines analysis and planning in the existing first call; attaches plan metadata server-side; runs deterministic checks before blind review; shuffles/relabels options and withholds all key/rationale/inference metadata. It preserves accepted questions and repairs only failed plan IDs. Feedback is separately audited before publication.
- `app/services/assessment_rules.py`: configurable cognitive allocation, normalized/purpose-paraphrase similarity, and answer-length/absolute-language cues. Semantic duplicates and factual entailment remain model judgments.
- `app/services/assessment_budget.py` and `llm_service.py`: count actual HTTP requests and reported tokens, including retries; apply deadlines/output ceilings; optionally use a separate Groq verifier. Secret/source data is omitted from normal logs. Normal preparation remains four structured stages, not a new multi-agent workflow.
- `app/storage/quiz_store.py` and `schemas/assessment.py`: group questions into an expiring assessment, deterministically calculate scores and concept/cognitive/category groups, retain indicated misconceptions and corrective review notes, and derive weak topics from recorded answers. Summary requests require completion, and one correct answer does not demonstrate mastery.
- `api/routes/quiz.py`: adds completed-assessment review and targeted practice endpoints. Weak topics cannot be supplied by the client. Practice retains source, studied lesson and persona, supplies previous objectives/questions to planning/review, and keeps the previous assessment unchanged.
- `frontend/.../AssessmentResults.tsx`, `QuizPanel.tsx`, API types and Zustand: show explanations, selected/correct answer text, concepts after grading, cautious diagnostics and review notes; request five fresh weak-topic questions; handle loading, retries, stale responses and preserved results after failures. No fabricated progress percentages are shown.
- `evaluation/assessment_benchmark.py`, `assessment_metrics.py`, `assessment_cases.json`: opt-in, budgeted live evaluation with stage traces, synthetic cases, held-out labels, expected facts/probes, per-request tokens and separate measurement categories. See [PHASE25_RESULTS.md](backend/evaluation/PHASE25_RESULTS.md) for actual results and unresolved limitations.

### Integration boundary for Phase 3

An opaque assessment ID can be used to retrieve immutable recorded answer outcomes and concept diagnostics until expiry. “Demonstrated understanding” is a cautious label for at least two correct observations with no mistakes in this assessment, not a validated mastery score. Phase 3 should consume these outcomes through a separate policy only after benchmark calibration and stronger live reliability. Do not implement unlocking based solely on a perfect quiz score. This milestone's software implementation is ready for continued evaluation; educational readiness for high-confidence node unlocking is not established.

### Final local validation and observed live results

On 2026-12-05, 228 backend tests and 56 frontend tests passed, with Ruff lint/format, ESLint, TypeScript, production build and whitespace checks passing. The final three-case live pilot returned one case and encountered provider rate limits on two. Manual inspection still found an unsupported convergence guarantee in the accepted item. A held-out five-question request failed at analysis with a provider rate limit. These are unresolved semantic-review and availability limitations, not evidence that the educational acceptance targets have been achieved. Full measured comparisons, raw reports, reproduction commands and browser-check limits are in [the Phase 2.5 results](backend/evaluation/PHASE25_RESULTS.md).

The sections below document earlier deliveries and their historical checks.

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
