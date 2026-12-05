# Phase 2.5 assessment evaluation — 2026-12-05

The assessment software is implemented, but the available live evidence does **not** establish the requested educational reliability or readiness for mastery-based unlocking. Stronger schemas and agreement between model calls did not consistently prevent ambiguity, unsupported feedback, or inflated cognitive classifications. These limitations are part of the result.

## Audit and engineering changes

The starting revision was `b1c762746f7293aacf5d556ed8b5e2a5aeee20bd`, with 150 backend and 50 frontend tests passing. It already had 5–20 questions, three difficulty settings, concept extraction, exact evidence checks, blind solving, feedback auditing, private keys/rationales, randomized public answers, backend grading, and selective repair. These components were extended rather than replaced.

The main gaps were unplanned coverage, no explicit cognitive allocation or rubric threshold, original option labels/order visible to the reviewer, weak deterministic duplicate/cue checks, and no completed-assessment concept diagnostics. Source quote membership was already checked; it did not prove that the quotation entailed every generated claim.

The new first stage combines source analysis and a validated assessment blueprint. Plans reference concepts, learning objectives, evidence, question categories, cognitive levels, expected reasoning and misconceptions. A source-capacity check can refuse an excessive count. The generator returns plan IDs and question content; the server attaches validated metadata. Misconception and learner-selection reasons are required for every distractor.

The existing independent review now gets shuffled, relabeled options and neither keys nor rationales. The final revision also withholds the planned cognitive label. A weighted rubric, critical rejection rules, separate feedback review, deterministic cue/duplicate checks, and bounded selective repair control publication. One additional conservative check requests repair when a wrong-option rationale dismisses a true alternative by inventing a “primary” purpose absent from the source. This lexical heuristic cannot detect every semantic ambiguity.

The server records expiring assessment groups, scores completed attempts by concept/cognitive level/category, identifies possible misconceptions, and supplies corrective review notes. The UI displays this review and requests five fresh questions on server-derived weak topics. Practice retains the original source, lesson and tutor and preserves the original score. A single correct answer produces “Insufficient assessment evidence,” not a mastery claim.

Normal generation still has four structured stages: analysis/blueprint, draft, blind review, and feedback review. The configured generation model remains `openai/gpt-oss-20b`. A separate Groq verifier is optional and was tested without changing the application's default or local environment file. No dependencies, database, graph, authentication or additional provider were added.

## Method and provenance

`assessment_cases.json` contains 12 engineering-authored fixtures across eight subject areas, including development/held-out labels, expected facts and answer probes. They include short/long passages and insufficient, repeated, contradictory and injection-like material. The probes are **not independently human-calibrated answers**. A held-out label alone does not establish generalization; a small development pilot cannot stand in for a completed benchmark suite.

The opt-in live harness records every attempted case, actual HTTP requests including retries, reported prompt/completion tokens, elapsed time, stage results and safe validation-error categories. It enforces a global request budget, uses isolated worker imports, and can archive a local Git revision without changing the checkout. Reports with a `source_fingerprint` identify their source tree. Stage traces contain only these synthetic fixtures and generated assessment content; application keys and private learner passages are excluded.

Measurements are separated into deterministic checks, model judgments and qualitative engineering review. Exact source-quote matches and public serialization checks are deterministic. Factual entailment, difficulty, distractor quality and educational value need independent review. The CSV contains an unblinded engineering review by the coding assistant, **not a human panel, psychometric study, or independent ground truth**. Model rubric scores must not be reported as measured accuracy.

## Matched immutable pilot

The baseline and `phase25-frozen-final.json` used the same three fixtures, configured model and requested difficulties: gradient descent/medium, TCP/easy, and object-oriented programming/hard. Each requested one question through the compatible single-question path. This small pilot does not measure diversity across a normal 5–20-question assessment. Provider limits differed between runs and timing is not a controlled model-speed experiment.

The frozen revised pilot precedes the final removal of the cognitive-label hint and priority-rationale guard. It is retained as a reproducible observed comparison, **not as evidence validating the final revision**.

| Metric | Baseline | Frozen revised pilot | Observed change |
| --- | ---: | ---: | --- |
| Independently calibrated factual correctness | Not measured | Not measured | No accuracy claim |
| Independently calibrated distractor plausibility | Not measured | Not measured | No calibrated improvement established |
| Independently calibrated difficulty alignment | Not measured | Not measured | Hard OOP item still appears too simple |
| Within-assessment question diversity | Not measured | Not measured | Single-question cases are insufficient |
| Independently calibrated overall quality | Not measured | Not measured | Requested quality targets unproven |
| Returned cases | 3 / 3 | 3 / 3 | Same in this small sample |
| Mean generation latency | 9.032 s | 32.894 s | 23.862 s slower |
| Mean HTTP requests per case | 4.667 | 7.333 | 2.666 more |
| Total input tokens | 17,617 | 31,542 | 13,925 more |
| Total output tokens | 3,091 | 6,088 | 2,997 more |
| Runs requiring a new draft | 1 / 3 | 0 / 3 | Fewer semantic repairs in this sample |
| Direct evidence quotations found | 5 / 5 | 3 / 3 | Membership only; different evidence counts |
| Returned public objects structurally valid | 3 / 3 | 3 / 3 | Same |
| Hidden-key/rationale fields in public questions | 0 | 0 | Same |

The frozen revised pilot incurred six HTTP 429 responses. Tokens include usage reported for successful provider responses, including structural retries; unsuccessful responses may not report usage. No dollar-cost claim is made because this run did not measure billing.

Manual inspection of the frozen revised TCP item found a second defensible option: sequence numbers help both ordering and duplicate detection. Its rationale dismissed duplicate detection as not the “primary role,” although the source never ranked the roles. The reviewer assigned full scores and missed the defect. The OOP item mostly restated a source scenario while claiming hard/application demand. These counterexamples directly refute any claim that agreement or all-five rubric scores prove reliability.

## Development traces retained

| Report | Returned | Mean seconds | Mean HTTP requests | Notes |
| --- | ---: | ---: | ---: | --- |
| `phase25-before.json` | 3 / 3 | 9.032 | 4.667 | Pinned original application |
| `phase25-after.json` | 1 / 3 | 63.505 | 10 | Early blueprint version; two deadlines |
| `phase25-optimized.json` | 1 / 3 | 38.902 | 8 | Plan-only drafting reduced repeated metadata |
| `phase25-final.json` | 0 / 3 | See raw report | See raw report | Failed development trial; name does not imply release validation |
| `phase25-review-limit-fix.json` | 1 / 1 | 31.541 | 10 | Longer review rationale fields reduced schema failures; unsupported ACK details still accepted |
| `phase25-separate-verifier.json` | 1 / 1 | 9.874 | 5 | Optional same-provider 120b verifier; feedback still imperfect |
| `phase25-frozen-final.json` | 3 / 3 | 32.894 | 7.333 | Immutable pre-release comparison described above |

Intermediate traces were collected while development was changing files. Treat each as a diagnostic trace, not a pooled final-version success rate. All failures remain in the reports. The optional separate-verifier sample is too small to justify claiming superiority or changing the default model.

## Final source snapshot checks

`phase25-release.json` and `phase25-held-out.json` use the final application source snapshot, fingerprint `678933890b445277e0479564f5885f2abf2f568bc56d629fca687f6bb1733b19`. They include the independently withheld cognitive label and the new unsupported-priority repair trigger.

| Case | Requested count | Returned | Seconds | HTTP requests | Input / output tokens | HTTP 429s |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Gradient / medium | 1 | Yes | 37.035 | 9 | 11,305 / 2,110 | 3 |
| TCP / easy | 1 | No: provider rate limit | 56.729 | 11 | 11,430 / 2,541 | 5 |
| OOP / hard | 1 | No: provider rate limit | 5.663 | 2 | 2,192 / 658 | 1 |
| Normalization / medium, held-out | 5 | No: provider rate limit | 3.400 | 1 | 0 / 0 | 1 |

The matched three-case release pilot returned **1/3**, averaged **33.142 seconds** and **7.333 HTTP requests**, and used **24,927 input / 5,309 output tokens**. The normal five-question held-out request did not get past analysis, so it supplies no batch quality evidence. These outcomes do not demonstrate acceptable live availability.

The returned gradient item has a further correctness defect: its key says a very small learning rate **“ensures convergence.”** The source supports slow progress, not unconditional convergence. A distractor saying a high rate **“can”** reach a local minimum faster is also not refuted merely by saying it can overshoot. Both review stages accepted the item. This failure remains unresolved in the general semantic reviewer; it is explicitly retained rather than presented as a quality improvement. The deterministic regression tests validate the two targeted guards, not universal detection of unsupported guarantees or probabilistic ambiguity.

## Reproduction

From `backend`, with your own securely configured Groq key:

```powershell
# Offline inventory; zero provider calls.
uv run --frozen python evaluation/assessment_benchmark.py

# Current code, bounded three-case pilot.
uv run --frozen python evaluation/assessment_benchmark.py --live --ids gradient tcp oop --count 1 --max-requests 24 --pause 45 --output ../exports/phase25-current.json

# Same fixture selection against the pinned baseline, without checking it out.
uv run --frozen python evaluation/assessment_benchmark.py --live --revision b1c762746f7293aacf5d556ed8b5e2a5aeee20bd --ids gradient tcp oop --count 1 --max-requests 24 --pause 45 --output ../exports/phase25-baseline.json

# A normal-size held-out assessment; refusal/failure remains a result.
uv run --frozen python evaluation/assessment_benchmark.py --live --ids normalization --count 5 --max-requests 12 --output ../exports/phase25-held-out.json

uv run --frozen python evaluation/assessment_metrics.py evaluation/phase25-before.json evaluation/phase25-frozen-final.json
```

Repeat across all fixtures, all difficulty settings and normal question counts, then obtain independently solved, blinded ratings before interpreting quality percentages. The harness does not automatically score free-form semantic claims against its probes. It retains material needed for review.

## Checks and integration limits

Final local software verification: **228 backend tests passed; 56 frontend tests passed**. Ruff lint/format, ESLint, TypeScript, production build and whitespace checks passed. Tests include real Instructor parsing over simulated Groq HTTP, blind-payload privacy/relabeling, quote/reference validation, rubric failure gates, bounded requests/repairs, summary completion/expiry/idempotency, server-derived remediation, frontend end-to-end state transitions, failed-practice recovery and stale-response handling. Mocked provider responses establish control flow, not live educational accuracy.

Live browser attempts exercised source retention and useful retry errors when lesson generation failed at the provider. A later direct lesson call succeeded. The complete new lesson-to-assessment-to-remediation UI path was verified with automated component/store tests, but **was not successfully completed against live Groq in the browser**. Do not treat earlier historical browser checks in the handoff as verification of these new results screens.

The store is process-local, expiring and requires the existing single-worker deployment. Refreshing/restarting loses learner state. There is no durable learner model, calibrated mastery estimate, or proven transfer/retention measurement. A five-question weak-topic request can legitimately fail when a narrow source cannot support five distinct new objectives.

Phase 3's Graph Architect should wait for representative, independently reviewed batch assessments, stronger rejection sensitivity on known bad items, measured difficulty separation, and acceptable latency/reliability under actual quotas. The software provides integration points for future work; the educational acceptance targets have **not** been demonstrated.
