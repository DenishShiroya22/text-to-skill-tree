# Quiz quality evaluation

The prior pipeline sent the source straight to the model and validated count, nonempty fields, and normalized wording. It did not select learning objectives or check semantic duplicates, evidence, ambiguous choices, or difficulty. The tutor flow trusted the generated lesson as its source, so a lesson error could carry into the quiz. The grading store kept the correct option ID, which correctly prevented answer leakage, but had no material for feedback.

The revised pipeline extracts concepts and objectives with exact source quotes, drafts questions by referencing numbered objectives and quotes, sends the hydrated draft to a separate solver without the key or explanations, then audits feedback against the source. Up to two bounded repair passes replace only rejected questions. If an item still fails, the batch is withheld. Exact quotes and ID/count checks are deterministic; judging factual entailment, educational value, and distractor plausibility still relies on model judgment.

## Reproduce

`passages.json` contains ten original passages: two each in computer science, mathematics, physics, biology, and general technical education. Several passages have Markdown sections. Run from the backend folder with a configured Groq key; the runner sends these fixture passages and writes outputs locally:

```powershell
uv run --frozen python -m evaluation.run --ids cs-cache math-mean --pause 60 --output ../exports/quiz-quality.json
```

Omit `--ids` for all ten. Use `--count` to change the batch size, `--difficulty` to change the revised pipeline's difficulty, and `--pipeline baseline` or `--pipeline improved` to run one side independently. Create the output folder first if needed. The baseline is loaded from the pinned repository commit; both sides use the same configured model. The baseline had no difficulty control. Record model, count, difficulty, date, failed runs, elapsed seconds, HTTP attempts, and the prompt/completion token counts reported by the provider. Report errors separately and do not silently discard them.

For each completed batch, review **every** question against its passage. Ideally, have two reviewers score shuffled question cards without seeing the pipeline label; reveal the key only after independently solving. Score each dimension from 0 to 5, and record a reason for anything below 4:

| Dimension | 0 | 3 | 5 |
| --- | --- | --- | --- |
| Relevance | Off-topic | Related but peripheral | Tests a central source objective |
| Factual correctness | Unsupported key or multiple defensible answers | Key mostly supported; an assumption or explanation needs work | Exactly one defensible key; all claims supported |
| Clarity | Cannot tell what is asked | Understandable but could be more precise | Plain, fully specified, unambiguous stem and options |
| Distractor quality | Obviously unrelated or effectively correct | Some plausible errors; one or more weak distractors | Three distinct, plausible, demonstrably wrong alternatives |
| Learning value | Trivial or misleading | Useful recall or basic comprehension | Tests meaningful reasoning at the target level |

Use 1, 2, or 4 for intermediate cases. For comparison, average per dimension on matched passages and report completion separately. Baseline has no generated feedback; grade its stem, key and options on the same rubric, and discuss the presence/accuracy of feedback separately. For batch diversity, also count repeated ideas and questions that require recall versus reasoning; the model's declared type is only a hint.

The ordinary test suite uses mocked model outputs, including actual Instructor parsing over a simulated SDK transport. It proves that acceptance, rejection, repair and grading are wired correctly. It cannot establish that a live model will judge every question accurately.

## Observed results — 2026-11-09

Model: `openai/gpt-oss-20b`. The preliminary live pilot compared five questions per passage on cache locality and mean/median. The [cache samples](preliminary-cache.json), [mean/median samples](preliminary-mean.json), and [per-question scores](preliminary-scores.csv) are retained. Scores below are a single, unblinded manual review, averaged over ten questions per pipeline. The preliminary pipeline included semantic review, but exposed explanations to the solver and did not audit feedback separately.

| Pipeline | Relevance | Factual correctness | Clarity | Distractors | Learning value |
| --- | ---: | ---: | ---: | ---: | ---: |
| Previous | 5.0 | 4.6 | 4.6 | 2.0 | 2.4 |
| Preliminary | 5.0 | 3.9 | 4.1 | 2.9 | 3.6 |

The preliminary questions more often asked why a rule works or what would change. For example, the mean/median pilot asked what happens to both statistics together, using plausible combinations as alternatives. The baseline focused more on recalling individual values. However, the preliminary cache batch assumed a stride of ten crossed cache lines without specifying line size and accepted a cache-hit item with multiple defensible options. That regression motivated the blinded solver, explicit checks for missing assumptions, and a separate feedback audit. These are engineering mitigations, not evidence that the same error can never recur.

The [blinded single-question sample](final-single.json) passed all four live stages before numbered evidence was introduced. It asks what changes when 9 becomes 24 in the worked example, with a supported key and an explanation of both the sum and median. Manual scores: relevance **5**, correctness **5**, clarity **5**, distractors **4**, learning value **4**. Two incorrect options are easier to eliminate than the choice that says both statistics rise; the question uses the source's worked example, so it does not establish transfer to a novel problem. It took **7.24 s**, **4 HTTP requests**, **4,976 prompt tokens** and **1,125 completion tokens**. The older five-question pipeline normally needed one completion; its two matched pilot runs took **2.93–4.41 s**. That timing comparison is descriptive, since the single-question run used a different question count.

Provider limits affected the early blinded batch trials: two five-question comparisons returned `provider_rate_limit` after bounded retry, and one returned `invalid_quiz` during analysis. A separate five-question mean/median run recorded 5 attempts (2 rate limited), 4,550 prompt tokens, 2,916 completion tokens, and no published batch. Logs showed repeated invalid draft structures before the rate limits, prompting the switch to numbered objectives and evidence and the bounded backoff adjustment. These failures are distinct from the quality scores. Sparse notes, large counts, model output errors and Groq's [organization quotas and Retry-After behavior](https://console.groq.com/docs/rate-limits) can all affect availability.

After numbered evidence was introduced, a five-question medium mean/median batch passed structure validation on its first draft, but the blind solver rejected two items. A full redraft passed the blind check and was then rejected for feedback issues. That run took **59.41 s**, **9 HTTP requests** (3 rate limited), **10,302 prompt tokens** and **3,862 completion tokens**. No batch was published. This prompted the change to preserve questions that already passed both checks and replace only those rejected.

With selective repair in place, a five-question easy [backup-strategy batch](batch-backups.json) passed both automated checks in **14.08 s**, with **5 HTTP requests** (1 rate limited), **5,994 prompt tokens** and **1,839 completion tokens**. Manual review [scored every item](batch-backups-scores.csv). Four items had a recognizable correct option, but question 5 conflated restoring the incremental chain with a separate differential restore. The reviewer missed that ambiguity. The review prompt was tightened to explicitly try to defend each distractor under any reasonable interpretation; this sample predates that wording. A live pass therefore shows the batch workflow can complete, not that the final model reliably rejects all ambiguous items. The available results do not establish a broad accuracy or completion-rate improvement across all ten passages.


## Website inspection — 2026-12-07

The latest [inspection record](WEBSITE_INSPECTION_2026-12-07.md) separates repaired engineering behavior, captured-batch diagnostics and incomplete live website trials. No completed batch or educational acceptance claim is inferred from the automated tests.
