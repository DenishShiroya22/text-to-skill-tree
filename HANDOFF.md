# Phase 1 implementation handoff

All source files are written locally in `E:\game` for manual review and publication to `https://github.com/DenishShiroya22/text-to-skill-tree`. Read-only access confirmed a private repository with an existing one-line README on `main`. The local folder was empty and was not initialized as a Git repository. No commits, pushes, pull requests, issues, releases, settings changes, or global Git configuration changes were made.

## Implementation and architecture

The React/TypeScript/Vite/Tailwind interface and Zustand store implement text entry, a 5–20 question selector (default 5), batch generation, per-question selection/grading, previous/next navigation, progress, final score, and another quiz using retained source text and count. The Fetch service handles network failures, deadlines, structured API errors, and malformed or incorrectly sized batches.

FastAPI validates source text and an integer question count from 5 through 20. It calls Groq through Instructor with an exact-length Pydantic batch model containing `QuizSchema` items, rejects normalized duplicate questions, and returns a `questions` array. Every question has four shuffled opaque option IDs and its own `quiz_id`. A bounded store retains correctness/timestamps and inserts the whole batch atomically. Grading is independent per question; the first answer is final, identical retries are idempotent, and changed answers return 409.

The real SDK and Instructor parser are exercised through a simulated HTTP transport. Normal application execution has no fake provider mode or fallback quiz.

## Executed verification

| Check | Command / method | Result |
| --- | --- | --- |
| Backend tests | `uv run --frozen pytest -q` from `backend` | 75 passed; external provider HTTP is simulated |
| Python lint | `ruff check app tests` | Passed |
| Python formatting | `ruff format --check app tests` | Passed |
| Dependency lock | `uv lock --check --offline` | Passed |
| Frozen Python install | `uv sync --frozen --offline` | Passed |
| Frontend tests | `npm test` | 25 passed across 3 files |
| TypeScript | `npm run typecheck` | Passed |
| ESLint | `npm run lint` | Passed |
| Production build | `npm run build` | Passed with Vite 8.3.5 |
| Frozen npm install | `npm ci` | Passed |
| Dependency audit | npm install audit / `npm audit` | 0 reported frontend vulnerabilities |
| CI configuration | YAML parsing plus trigger/permission/job-shape validation | Passed; action references checked against upstream documentation |
| Backend HTTP smoke | Uvicorn on `127.0.0.1:8001` | Health returned 200; generation returned the expected 503 configuration error |
| Browser integration | React → local FastAPI → Instructor/Groq → grading | Live batch of 20 questions generated; first answer graded and navigation to question 2 verified at `http://127.0.0.1:5173` |
| Responsive inspection | Desktop, 768px tablet, 390px and 320px mobile | Layout inspected; minimum-width overflow corrected and rechecked |
| Source review | Credential-pattern and unwanted attribution scan | No matching credentials or unwanted attribution in project artifacts |
| Source export | ZIP integrity, inventory comparison, per-file SHA-256 verification | 54 source files plus manifest; verified |

Local versions: Python 3.13.7, uv 0.13.4, Node 24.11.0, FastAPI 0.161.1, Instructor 1.17.0, Groq SDK 0.37.1, Pydantic 2.14.1, Vite 8.3.5, Vitest 5.0.5, ESLint 10.13.0. Exact direct and transitive versions are in the lockfiles.

Windows asyncio tests require local socket-pair creation. The sandbox blocked that operation, so backend tests were executed outside that restriction. Tests still used simulated provider HTTP and no API key.

## Complete new-file inventory

The local folder was empty before implementation; every local file below was created. The new README replaces the remote's original one-line README when applied to a clone. Empty `__init__.py` files establish Python packages.

```text
.gitignore
.github/workflows/ci.yml
HANDOFF.md
LICENSE
README.md
scripts/export-source.ps1
backend/.env.example
backend/pyproject.toml
backend/uv.lock
backend/app/__init__.py
backend/app/config.py
backend/app/errors.py
backend/app/main.py
backend/app/api/__init__.py
backend/app/api/routes/__init__.py
backend/app/api/routes/health.py
backend/app/api/routes/quiz.py
backend/app/schemas/__init__.py
backend/app/schemas/quiz.py
backend/app/services/__init__.py
backend/app/services/llm_service.py
backend/app/services/quiz_service.py
backend/app/storage/__init__.py
backend/app/storage/quiz_store.py
backend/tests/__init__.py
backend/tests/conftest.py
backend/tests/test_error_handling.py
backend/tests/test_health.py
backend/tests/test_instructor_integration.py
backend/tests/test_quiz_generation.py
backend/tests/test_quiz_schema.py
backend/tests/test_quiz_submission.py
frontend/.env.example
frontend/eslint.config.js
frontend/index.html
frontend/package.json
frontend/package-lock.json
frontend/tsconfig.json
frontend/vite.config.ts
frontend/public/favicon.svg
frontend/src/App.tsx
frontend/src/main.tsx
frontend/src/index.css
frontend/src/components/Icon.tsx
frontend/src/components/SourceEditor.tsx
frontend/src/components/QuizPanel.tsx
frontend/src/services/api.ts
frontend/src/store/quizStore.ts
frontend/src/types/quiz.ts
frontend/src/test/setup.ts
frontend/src/test/fixtures.ts
frontend/src/test/App.test.tsx
frontend/src/test/api.test.ts
frontend/src/test/store.test.ts
```

Generated dependency folders, caches, build output, runtime files, and exports are ignored and are not project sources. A browser preview is available separately at `exports/app-preview.png`.

## Run locally

In the backend terminal:

```powershell
cd E:\game\backend
uv sync --frozen --python 3.13
Copy-Item .env.example .env
# Edit .env and supply GROQ_API_KEY.
uv run --frozen uvicorn app.main:app --host 127.0.0.1 --port 8001 --workers 1
```

In the frontend terminal:

```powershell
cd E:\game\frontend
npm ci
Copy-Item .env.example .env
npm run dev
```

Open `http://localhost:5173` or `http://127.0.0.1:5173`. Both local hostnames are explicitly allowed on the configured frontend port. The backend uses port 8001 and `frontend/.env` sets `VITE_API_BASE_URL=http://localhost:8001`; the frontend fallback and environment example use the same port. If changing the backend port, update that environment variable and restart Vite.

Do not repeat `Copy-Item` over an environment file that you have already configured. No real `.env` file is included in the handoff.

## Retrieve and apply every file

The working source is already available in `E:\game`; no transfer is necessary to publish from this folder. A complete source-only archive is also provided at `exports/text-to-skill-tree-phase1.zip`. It includes all inventory files above plus `SOURCE-MANIFEST.sha256`, and excludes `.git`, `.env`, dependencies, builds, caches, and runtime/export files.

Recreate the archive after making changes:

```powershell
cd E:\game
powershell -ExecutionPolicy Bypass -File .\scripts\export-source.ps1
```

To copy the implementation into a separate, already-existing local clone, review its current files first and then extract the source archive into its root:

```powershell
Expand-Archive -LiteralPath E:\game\exports\text-to-skill-tree-phase1.zip -DestinationPath C:\path\to\text-to-skill-tree -Force
```

Replace the destination with your actual clone path. The ZIP contains no `.git` metadata and will not transfer commit authorship. It can overwrite files with matching names, so review or back up existing work first. The archive's SHA-256 manifest records every exported source file.

## Manual GitHub publication

To publish directly from the originally empty local folder, run these setup commands yourself. Fetch and attach the existing `main` history with a mixed reset, which preserves all files in the working tree and sets the index to the remote baseline:

```powershell
cd E:\game
git init -b main
git remote add origin https://github.com/DenishShiroya22/text-to-skill-tree.git
git fetch origin
git reset --mixed origin/main
```

Then review, commit with your own configured identity, and push manually:

```powershell
git status
git add -A
git diff --cached
git commit -m "feat: implement phase 1 AI quiz validation loop"
git push origin main
```

These commands have not been executed as part of implementation. The initialization sequence applies only while this folder is unversioned; do not reset an existing checkout using these instructions. If using an existing clone, skip initialization, remote setup, fetch, and reset and review its normal working changes. Review any new remote history before publication; do not force push.

## Remaining limitations and acceptance

- **Live Groq inference is verified:** after a key was configured, the original model returned `model_not_found` for this account. Switching to the account-accessible `openai/gpt-oss-20b` enabled real generation and successful browser grading. The API key was preserved and is excluded from source exports. Automated tests continue to simulate provider responses.
- **GitHub Actions execution is unverified:** the workflow has been added and statically validated, but can only run after manual publication. Local execution used Windows/Python 3.13; the workflow also targets Linux/Python 3.12.
- The backend intentionally supports only one process, with no database, authentication, or progress persistence. Quizzes are lost on restart and expire after 30 minutes by default. Detailed capacity and expiry semantics are documented in the README.
- Questions are structurally validated but educational accuracy still needs human judgment. No skill graph, teaching personas, file/URL ingestion, or other future-phase features are implemented.
- The private project retains an all-rights-reserved notice until its owner chooses a different license.

All implementation and local automated verification requirements are satisfied, including live generation and grading. Remote CI execution remains a separate verification step after manual publication.

## Phase 2 readiness

The provider service, validated internal schemas, public quiz contracts, and storage layer are separate. A future persona service can extend prompts and add its own schema without changing the existing server-side grading boundary. No Phase 2 implementation is included.
