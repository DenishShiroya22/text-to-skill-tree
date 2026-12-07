# Website generation inspection — 2026-12-07

Starting revision: `536a54c67cdd7beb298d591f9a7b70bcff87bf80`.

## Scope and actual outcome

The original user paragraph about gradient descent (791 characters), Gen Z tutor, five questions and Medium difficulty were exercised through the real React website and FastAPI backend. The local servers were initially stopped. Lessons then generated, but quiz generation reproduced malformed structured outputs, rate limits, taxonomy disagreements, feedback rejections and a final transient connection failure. No complete live quiz, answer-submission journey or results screen passed in this inspection. The four-subject benchmark and larger live counts were not run.

The final main-model trial preserved three questions after initial review, a fourth after selective repair and reached the last feedback audit after the second repair. The connection failed at that final audit. The old checkpoint policy discarded this progress. A fresh retry then received actual daily exhaustion: 196,407 / 200,000 tokens used, 5,590 requested, 863-second Retry-After. A full minute bucket did not make that daily rejection recoverable by short retries.

## Engineering changes

- Persist compact structural correction hints, their retry count and bounded output-budget growth across resumptions.
- Resolve numbered exact source sentence IDs for planning and both review stages; keep the existing canonical source and count validators.
- Present equivalent inline Pydantic schemas without redundant field-title metadata. Preserve real application fields named `title` and all validation constraints.
- State source-support selection criteria in published questions. Unestablished alternatives can fail that criterion; an unknown key, multiple entailed choices, missing assumptions, unsupported certainty or poor rubric scores still reject.
- Treat negative audit decisions without repair prose as question rejections rather than forcing a whole-batch structural reask.
- Label recall warm-ups Easy; give independent review explicit rubric targets to check, with the designated answer, option rationales, inference, confidence and generated lesson withheld. Request an observable task justification before classification. Targets are criteria, never proof of alignment. Difficulty scales complexity separately from cognitive type; Easy comprehension and Hard multi-step explanation remain valid task combinations.
- Use medium GPT-OSS reasoning for drafting and low reasoning for review/other stages. A single captured five-question batch passed answer and feedback review after these changes; this is a narrow diagnostic, not a controlled quality benchmark.
- Allow two selective repair rounds/three drafts under the existing cumulative 24-HTTP-request budget. Preserve already accepted items.
- Include reserved output in proactive pacing, bound truncated-output recovery and stop provider-reported requests larger than a minute bucket with artifact-specific guidance.
- Allow six browser resumptions within six minutes. Preserve progress on known temporary provider outages and use bounded backoff; configuration/authentication failures, long daily waits and quality failures still stop.
- Remove duplicated lesson sections/internal flags from presentation and strengthen uncertainty instructions. Live analogy prose still overstated eventual arrival, so semantic lesson fidelity remains an observed limitation. Original notes remain the quiz authority.

## Model configuration

The original `openai/gpt-oss-20b` produced repeated structural/semantic failures and reached its daily allowance. The default, example and local model are now `openai/gpt-oss-120b`. This is a technical configuration decision, not proof that one model has a better measured completion or accuracy rate. Both GPT-OSS profiles encountered incomplete runs during development.

A read-only model inventory also exposed `qwen/qwen3.8-27b`. One captured-batch audit passed, but a subsequent real lesson request reported TPM 1,000 with 2,334 requested, despite generic token headers reporting 8,000. That temporary profile was removed. `llama-3.3-70b-versatile` was unavailable to this account. No model fallback, new provider/account/key or paid upgrade was introduced. Availability in documentation or a model listing does not ensure an individual request is allowed.

## Verification and limits

317 backend tests and 65 frontend tests passed. Ruff lint/format, ESLint, TypeScript and production build passed. The real-SDK offline replay used four simulated HTTP responses, returned five fixture items and made zero provider calls. These tests establish wiring, acceptance/rejection and recovery behavior; they do not prove model entailment judgments, educational validity or live availability.

Regressions cover exact evidence references, stronger keys, unknown alternatives, negative audits without repair text, cumulative budgets/corrections across 429/503, bounded output growth, artifact-specific oversize messages, two selective repair rounds, source/tutor cancellation and configuration errors excluded from automatic retry.

The latest provider-independent code checks are complete. Live end-to-end acceptance remains unresolved until the configured allowance supports another complete request and every published item can be independently reviewed. No universal completion-rate, latency, accuracy, mastery or Phase 3 readiness claim is made. Source-derived diagnostics remain private and were excluded from Git; temporary inspection snapshots/helpers were removed after recording these observations.
