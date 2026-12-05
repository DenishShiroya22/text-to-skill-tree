# Phase 2.6 — reliability and performance, 2026-12-05

**Status: engineering changes implemented; live acceptance blocked by the provider's daily token quota.** No new Phase 2.6 quiz was returned. The zero-unsupported-claims and zero-ambiguous-answers targets cannot be assessed on an empty sample. Phase 3 remains deferred.

## 1. Rate-limit diagnosis

The pinned starting revision is `3128c21bf4e39395ef97e930134eac97e46b0eb2`. Its existing 228 backend and 56 frontend tests passed before changes. The Phase 2.5 raw reports counted HTTP 429s but did not record error classifications or limit headers. It is impossible to retrospectively assign a precise RPM/TPM/RPD/TPD cause to each historical rejection.

The new five-question baseline request, using that exact revision, captured this **actual** diagnostic from Groq (`phase26-before.json`):

| Observation | Value |
| --- | ---: |
| Error classification from provider body | Tokens per day (TPD) |
| Daily token limit | 200,000 |
| Used daily tokens | 198,844 |
| Requested tokens according to provider | 2,321 |
| Remaining requests, daily header | 912 / 1,000 |
| Remaining tokens, minute header | 8,000 / 8,000 |
| Retry-After | 504 seconds |

This rejection was daily token exhaustion, **not** depleted minute tokens or daily requests. Headers do not provide an RPM counter; the provider's TPD classification is the decisive evidence. Groq documents that its request-limit headers describe RPD and token-limit headers describe TPM. See [Groq's rate-limit documentation](https://console.groq.com/docs/rate-limits). Numeric limits are account observations, not universal account entitlements.

The subsequent five-question Phase 2.6 trial received one HTTP 200 response, which failed Pydantic enum validation (`literal_error`). On the structural retry the provider reported **200,000 used daily tokens**, **3,287 requested**, and **Retry-After 1,420 seconds**, despite **5,156 minute tokens** remaining. The first outgoing message payload had 8,888 characters; Instructor's schema repair increased the retry payload to 14,643 characters. No question batch passed analysis. The recorded error category does not identify which enum value was invalid; no unrecorded detail is asserted here.

Contributors visible in the code and reports were repeated source/lesson/metadata across stages, long overlapping system instructions, structural reasks containing previous output, and repeated short rate-limit retries. The old pipeline was sequential within a quiz; excessive concurrency is not established as the cause of the historical pilot failures. Overlapping API requests could still compete for a shared model quota, so the updated service serializes them per model within the existing process.

No further live runs were made after the 1,420-second cooldown. The runner stopped and recorded OS/deadlock, DBMS/normalization and biology/photosynthesis as **unattempted**, rather than sending three more known-blocked requests. A paid plan is not assumed necessary; quota recovery, smaller input/output demand and avoiding retries are the relevant controls demonstrated here.

## 2. Unsupported convergence guarantee: exact failure

The preserved item is in `unsupported_guarantee.json`, copied from `phase25-release.json`, gradient question 1.

- Source: “A rate that is too low can make progress unnecessarily slow.”
- Question: “Which statement best describes the effect of the learning rate on the convergence of gradient descent?”
- Designated answer: “A very small learning rate ensures convergence but may require many iterations to reach a low loss.”
- Another option said a high rate **can** reach a local minimum faster; the possibility was not refuted by showing that overshooting is possible.

The source did not establish unconditional convergence. Exact quote membership validated the evidence's existence, not logical entailment of the answer. The old blind solver's justification itself falsely attributed a convergence guarantee to the notes and assigned every rubric dimension 5/5. It had no required per-option evidence witness or distinction between an option being false and merely unproven. The feedback prompt additionally primed the reviewer with “The answer key has been independently solved”; it returned null repair without exposing an evidence check.

The new deterministic regression rejects this exact item **before any review call**. This is reproduced by the automated test, not claimed as a new live-model success. Production checks contain no gradient-descent-specific rule.

## 3. Implemented changes

### Rate controls and observability

- `provider_limits.py` classifies TPM/TPD/RPM/RPD using the actual error body and numeric headers. It retains only fixed categories and numbers, never raw error messages, account/org identifiers, sources or keys.
- A shared per-model lane serializes provider stages from concurrent requests. Header observations estimate minute-token recovery; a characters/4 input estimate is used only for proactive pacing, never for claiming billed tokens or accepting questions.
- A provider's cooldown persists across stages and user requests in the same service instance. Long cooldowns fail promptly with the existing `provider_rate_limit` code, a useful wait message and HTTP `Retry-After`, without another network request. The entire process still uses the existing single-worker design.
- `PROVIDER_MAX_WAIT_SECONDS=20` caps cumulative waits per stage; existing 45-second stage/90-second quiz deadlines remain. `PROVIDER_RATE_RETRIES=2` caps rate retries. Unknown recovery times are not retried immediately.
- `PROVIDER_VALIDATION_RETRIES=1` reduces structural attempts from three to two by default; configuration allows 0–2 retries. All attempts still use Instructor and Pydantic, and actual HTTP requests count toward the existing assessment budget.
- Local cooldown/budget errors raised in HTTP hooks are unwrapped from the SDK's connection-error wrapper. They correctly remain 429s rather than misleading 503 connection failures.
- Benchmark reports now contain safe per-HTTP stage usage, headers and limit classifications. The runner stops on daily quotas, long waits or unresolved rate-limit failures and records skipped cases.

### General source-entailment checks

- A conservative pre-review language guard compares certainty in the designated answer, explanation and takeaway against their source evidence. Unsupported ensures/guarantees/always/necessarily/inevitably language triggers targeted repair; negated and qualified claims are distinguished. This is a lexical safety gate, not a theorem prover.
- Every blind review now returns four typed `OptionCheck` records: **entailed**, **contradicted**, or **underdetermined**, with a reason and missing assumptions. An entailed option requires an exact source quotation. Fabricated quotes fail deterministic validation.
- Publication requires agreement with exactly one entailed option and no underdetermined alternatives or missing assumptions. The server compares that option's strength with its specific supporting quote. A high rubric score cannot override these failures.
- Prompts explicitly test possibility versus certainty, necessity versus sufficiency, missing conditions, and the invalid inference that preventing one failure guarantees success. A “can” distractor must actually be contradicted under the stated scenario, not dismissed as uncommon.
- Feedback review treats the proposed key as provisional and must explicitly report answer/claim support with an exact quotation. An unsupported key or feedback requires repair.
- Accepted questions remain preserved; only rejected plan IDs are repaired. Exhausted checks publish no partial assessment and never fall back to unchecked questions.

### Input reduction and reuse

- Condensed duplicated instructions while retaining source-only authority and independent verification.
- Removed redundant concept dumps and repeated full lesson text from drafting after planning has selected the studied objectives. Plans and verified evidence remain available.
- Full notes remain in planning and blind review. For long multi-paragraph notes, drafting/feedback receive complete evidence paragraphs and neighbours, plus explicit qualifications/conditions elsewhere in the source and their neighbours. Spanning/unlocatable quotes fall back to full notes; short notes remain complete. This preserves recognized caveats but is not a semantic proof that every distant condition was identified.
- Reduced feedback inputs to the question, options/private feedback and proposed key; omitted unrelated plan/analysis metadata.
- Reused cached verified concepts and unresolved claims as planning context for remediation. Repairs reuse the same blueprint and do not re-extract concepts or re-review previously accepted items.

The normal path still has four structured stages. Both personas, 5–20 counts, difficulty selection, blueprints, misconceptions, private grading, diagnostics, targeted practice, frontend design and public API shapes are preserved. No dependencies, frameworks, graph, database or authentication were added. The generation model and local configured environment file were not changed.

## 4–7. Measured performance and generation outcomes

### Actual live five-question attempts

| Metric | Phase 2.5 revision baseline | Phase 2.6 trial |
| --- | ---: | ---: |
| Subject/difficulty/count | Gradient / medium / 5 | Gradient / medium / 5 |
| Completed quizzes | 0 / 1 | 0 / 1 |
| Returned questions | 0 | 0 |
| Reported input tokens | 0 | 2,045 |
| Reported output tokens | 0 | 1,022 |
| Actual HTTP requests | 1 | 2 |
| HTTP 429s | 1 | 1 |
| Latency until failure | 3.714 s | 5.563 s |
| Failing stage | Analysis | Analysis |
| Main blocking limit | Daily tokens | Daily tokens after a structural reask |

The baseline's zero tokens mean **no usage was reported for its rejected response**, not a complete quiz cost. These failed attempts occurred at different points in a recovering daily window. They do not establish lower token consumption, faster completed quizzes or improved generation success under comparable conditions. Completed-quiz stage costs remain unmeasured for this milestone. Historical Phase 2.5 single-question measurements are retained in its separate report and are not silently compared against five-question requests.

`phase26-after.json` records a source snapshot fingerprint `14bf4281e5005694cd0cebecaa120bba6dc72ebd450abf2632bb9a12783f6bcf`. The final application additionally retains explicit distant source qualifications when selecting long-note evidence; no new paid trial was run for that refinement. The offline payload reports fingerprint the final application source.

### Controlled offline HTTP replay

The new `payload_replay.py` executes the real SDK/Instructor pipeline with an in-memory HTTP transport and scripted fixture responses. It never calls Groq or reads the configured key. Both revisions receive the same five synthetic fixture items and source text. The short source is 78 characters; the long layout fixture is 9,388 characters including synthetic supplementary paragraphs. These are payload measurements, not educational samples or provider timing measurements.

| Outgoing message characters, including Instructor schemas | Before | After | Change |
| --- | ---: | ---: | ---: |
| Short: analysis | 9,267 | 8,473 | −794 |
| Short: draft | 7,901 | 7,011 | −890 |
| Short: blind review | 9,434 | 10,174 | +740 for explicit evidence checks |
| Short: feedback review | 9,713 | 9,042 | −671 |
| **Short total** | **36,315** | **34,700** | **−4.45%** |
| **Long total** | **73,731** | **56,792** | **−22.97%** |
| Simulated HTTP calls per quiz | 4 | 4 | Same |
| Real provider calls | 0 | 0 | Same |

**Characters are not tokens.** New evidence-check outputs may add completion tokens and offset input savings. No tokenizer, actual billing, or live completed-quiz speed reduction was inferred from these counts. Scripted approvals are not independent reviewer judgments.

## 8–9. Actual samples and quality findings

Fresh returned Phase 2.6 questions: **0**. There is no new acceptance sample to display or score. The actual historical rejected question is reproduced above and retained in the regression fixture. Scripted replacements in tests/replays are clearly synthetic and are not presented as newly generated model questions.

The reviewed historical failure is now rejected by a deterministic gate. Cross-subject tests cover unsupported guarantees in health, economics and biology as well as the original technical case. Typed review tests cover missing assumptions, underdetermined choices, invented evidence and necessary-versus-sufficient reasoning. These demonstrate rejection plumbing and the narrow deterministic guard; they do not demonstrate general live entailment accuracy or difficulty calibration. Independent human review remains absent.

## 10. Executed software verification

- Baseline: 228 backend and 56 frontend tests passed.
- Updated full backend suite: **263 passed, 0 failed** (35 additional reliability tests).
- Frontend suite: **56 passed, 0 failed**.
- Ruff lint/format, ESLint, TypeScript, production build and Git whitespace checks passed.
- New tests exercise safe rate classification, numeric/duration/date headers, cumulative retry bounds, persistent cooldown, concurrent-call serialization, real SDK wrapping of local budget errors, no publication after request exhaustion, the exact historical guarantee fixture, cross-subject certainty, negation, missing assumptions, source quotes, semantic repair, exhausted repair, distant conditions and benchmark stopping.
- All provider integration regression tests still exercise actual Instructor parsing over simulated HTTP. Privacy tests retain the public question/key separation; these are separate from the empty live acceptance sample.

## Reproduce

From `E:\game\backend`, with dev dependencies installed:

```powershell
uv run --frozen pytest -q
uv run --frozen ruff check app tests evaluation
uv run --frozen ruff format --check app tests evaluation

# Zero provider calls: compare actual outgoing message sizes on scripted data.
uv run --frozen python evaluation/payload_replay.py --revision 3128c21 --long --output ../exports/payload-before.json
uv run --frozen python evaluation/payload_replay.py --long --output ../exports/payload-after.json

uv run --frozen python evaluation/assessment_metrics.py evaluation/phase26-before.json evaluation/phase26-after.json

# Run only after provider recovery, using your securely configured key.
# A cooldown stops the remaining subjects; use one subject per invocation if needed.
uv run --frozen python evaluation/assessment_benchmark.py --live --ids gradient deadlock normalization photosynthesis --count 5 --max-requests 12 --pause 30 --output ../exports/phase26-live.json
```

The subjects' configured difficulties are medium, hard, medium and easy respectively. They were selected, not all executed in this milestone. Do not keep relaunching the suite during a daily cooldown. The runner's budget is an HTTP-attempt cap, not a reservation of the account's remaining daily tokens.

## 11–12. Limits and Phase 3 recommendation

Phase 2.6 live acceptance is **blocked**, not declared complete. Daily quota recovery is required before the requested multi-subject five-question evaluation can produce a meaningful sample. Reduced input size and capped retries cannot create tokens the account does not currently have.

The certainty guard is conservative English-language matching and can miss paraphrases, misread scope or reject a valid deduction. Source quotes can still be misinterpreted by the same model used for generation and review. Exact membership is not semantic proof. Difficulty alignment, distractor plausibility, factual precision and actual output cost still require live, independently reviewed samples. Shared cooldown/pacing is process-local and cannot coordinate separate deployments or other clients using the account. Input pacing is an estimate; provider headers remain authoritative.

Keep Phase 3 deferred. Proceed only after representative complete quizzes across the requested subjects are individually reviewed with zero unsupported/ambiguous items in the acceptance sample, and successful generation, total tokens and latency are measured under comparable recovered quota conditions. This milestone supplies stronger safeguards and reproducible diagnostics, not a claim of universal educational reliability.
