"""Report deterministic measurements separately from model and manual judgments."""

import argparse
import json
import statistics
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def summarize(report):
    from app.schemas.quiz_quality import QuizDraft, normalize_evidence, normalized
    from app.services.quiz_service import create_public_quiz
    from app.storage.quiz_store import QuizStore

    cases = json.loads(
        Path(__file__).with_name("assessment_cases.json").read_text(encoding="utf-8")
    )
    sources = {case["id"]: normalize_evidence(case["text"]) for case in cases}
    rows = report["results"]
    events = [event for row in rows for event in row.get("http_events", [])]
    returned = [row for row in rows if row.get("questions")]
    questions = [question for row in returned for question in row["questions"]]
    structural_valid = 0
    leaked = 0
    for question in questions:
        parsed = QuizDraft.model_validate(question)
        public = create_public_quiz(parsed, QuizStore()).model_dump(mode="json", exclude_none=True)
        structural_valid += int(len(public["options"]) == 4)
        leaked += int(
            any(
                key in public
                for key in (
                    "correct_option_id",
                    "correct_answer",
                    "explanation",
                    "takeaway",
                    "evidence",
                )
            )
            or any(set(option) != {"id", "text"} for option in public["options"])
        )
    drafted = sum(
        len(stage.get("result", {}).get("questions", []))
        for row in rows
        for stage in row["stages"]
        if stage["stage"] == "draft"
    )
    supported_quotes = 0
    quotes = 0
    duplicates = 0
    for row in returned:
        stems = [normalized(question["question"]) for question in row["questions"]]
        duplicates += len(stems) - len(set(stems))
        for question in row["questions"]:
            for quote in question.get("evidence", []):
                quotes += 1
                supported_quotes += int(normalize_evidence(quote) in sources[row["id"]])
    draft_stages = [sum(stage["stage"] == "draft" for stage in row["stages"]) for row in rows]
    model_scores = []
    levels = {}
    reviewed = 0
    issues = 0
    ambiguities = 0
    for row in rows:
        for stage in row["stages"]:
            if stage["stage"] == "review" and "result" in stage:
                for review in stage["result"]["reviews"]:
                    reviewed += 1
                    ambiguities += int(
                        "ambiguity" in review["issues"] or len(review["defensible_option_ids"]) != 1
                    )
                    issues += int(bool(review["issues"]))
                    if "scores" in review:
                        model_scores.append(review["scores"])
                    level = review.get("actual_cognitive_level", "not_reported")
                    levels[level] = levels.get(level, 0) + 1

    def mean(values):
        return round(statistics.mean(values), 3) if values else None

    return {
        "deterministic": {
            "sample_size": len(rows),
            "returned_quizzes": len(returned),
            "generation_success_rate": len(returned) / len(rows) if rows else 0,
            "returned_questions": len(questions),
            "drafted_questions": drafted,
            "returned_fraction_of_drafted": len(questions) / drafted if drafted else None,
            "structurally_valid_returned": structural_valid,
            "public_answer_leakage": leaked,
            "exact_duplicates": duplicates,
            "direct_quotes": quotes,
            "direct_quotes_found": supported_quotes,
            "average_latency_seconds": mean([row["seconds"] for row in rows]),
            "average_http_requests": mean([row["usage"]["requests"] for row in rows]),
            "input_tokens": sum(row["usage"]["input_tokens"] for row in rows),
            "output_tokens": sum(row["usage"]["output_tokens"] for row in rows),
            "repair_run_rate": mean([int(value > 1) for value in draft_stages]),
            "stage_usage": {
                stage: {
                    "http_requests": sum(event["stage"] == stage for event in events),
                    "input_tokens": sum(
                        event.get("input_tokens", 0) for event in events if event["stage"] == stage
                    ),
                    "output_tokens": sum(
                        event.get("output_tokens", 0) for event in events if event["stage"] == stage
                    ),
                    "rate_limits": sum(
                        event["stage"] == stage and event["status"] == 429 for event in events
                    ),
                }
                for stage in {event["stage"] for event in events}
            }
            if events
            else None,
            "rate_limit_kinds": {
                kind: sum(
                    event["status"] == 429 and event["limits"]["kind"] == kind for event in events
                )
                for kind in {event["limits"]["kind"] for event in events if event["status"] == 429}
            },
            "stage_seconds": {
                stage: round(
                    sum(
                        item["seconds"]
                        for row in rows
                        for item in row["stages"]
                        if item["stage"] == stage
                    ),
                    3,
                )
                for stage in ("analysis", "draft", "review", "feedback_review")
            },
        },
        "model_judgments_not_ground_truth": {
            "reviews_including_rejected_drafts": reviewed,
            "ambiguity_rate": ambiguities / reviewed if reviewed else None,
            "issue_free_rate": 1 - issues / reviewed if reviewed else None,
            "cognitive_distribution": levels,
            "mean_scores": {
                key: mean([score[key] for score in model_scores]) for key in model_scores[0]
            }
            if model_scores
            else None,
        },
        "human_review": "Use saved questions and sources; not inferred from software tests.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path, nargs="+")
    args = parser.parse_args()
    for path in args.reports:
        result = summarize(json.loads(path.read_text(encoding="utf-8")))
        print(json.dumps({"report": str(path), **result}, indent=2))


if __name__ == "__main__":
    main()
