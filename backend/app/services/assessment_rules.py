"""Small deterministic checks; these complement, rather than prove, semantic review."""

import math
import re
from difflib import SequenceMatcher

from app.schemas.quiz_quality import CognitiveLevel, QuizDraft, normalized

LEVELS: tuple[CognitiveLevel, ...] = ("remember", "understand", "apply", "analyze")
DEFAULT_TARGETS = {
    "easy": [40, 50, 10, 0],
    "medium": [10, 40, 40, 10],
    "hard": [0, 20, 40, 40],
}


def allocate_levels(count: int, weights: list[int]) -> dict[CognitiveLevel, int]:
    """Largest remainder allocation, stable ties favour understanding before recall."""
    exact = [count * value / sum(weights) for value in weights]
    allocated = [math.floor(value) for value in exact]
    priority = sorted(range(4), key=lambda i: (-(exact[i] - allocated[i]), (1, 0, 2, 3)[i]))
    for i in priority[: count - sum(allocated)]:
        allocated[i] += 1
    return dict(zip(LEVELS, allocated, strict=True))


def similar(a: str, b: str) -> bool:
    left, right = normalized(a), normalized(b)
    # Strip numbering: changing a suffix is not a different assessment task.
    left = re.sub(r"\s*\(?\s*\d+\s*\)?\s*$", "", left)
    right = re.sub(r"\s*\(?\s*\d+\s*\)?\s*$", "", right)
    if left == right:
        return True
    purpose_patterns = (
        r"what (?:is|are) the (?:purpose|role|function) of (.+)",
        r"what (?:does|do) (.+) (?:control|determine|govern)",
    )

    def purpose(text):
        for pattern in purpose_patterns:
            match = re.fullmatch(pattern, text)
            if match:
                return re.sub(r"^the ", "", match[1])
        return None

    if purpose(left) and purpose(left) == purpose(right):
        return True
    tokens_a, tokens_b = set(left.split()), set(right.split())
    if not tokens_a or not tokens_b:
        return False
    jaccard = len(tokens_a & tokens_b) / len(tokens_a | tokens_b)
    return jaccard >= 0.82 and SequenceMatcher(None, left, right).ratio() >= 0.85


def deterministic_issues(
    question: QuizDraft, accepted: list[QuizDraft], source: str | None = None
) -> list[str]:
    issues = []
    for prior in accepted:
        if similar(question.question, prior.question) or similar(
            question.learning_objective, prior.learning_objective
        ):
            issues.append("duplicate: test a different fact or reasoning objective")
            break
    lengths = {option.id: len(option.text.split()) for option in question.options}
    correct = lengths[question.correct_option_id]
    wrong = max(value for key, value in lengths.items() if key != question.correct_option_id)
    if correct > wrong + 6 and correct > wrong * 1.4:
        issues.append("answer_cue: balance option specificity and length")
    correct_text = next(
        option.text for option in question.options if option.id == question.correct_option_id
    )
    absolutes = re.compile(r"\b(always|never|instantly|guarantees?|inevitably)\b", re.IGNORECASE)
    if (
        not absolutes.search(correct_text)
        and sum(
            bool(absolutes.search(option.text))
            for option in question.options
            if option.id != question.correct_option_id
        )
        >= 2
    ):
        issues.append("answer_cue: avoid making only the distractors absolute claims")
    # A true alternative cannot be dismissed by inventing a hierarchy of purposes.
    # This is a conservative repair trigger, not a semantic proof of ambiguity.
    if source is not None and not re.search(r"\b(primary|main|principal)\b", source, re.I):
        for option in question.options:
            if option.id != question.correct_option_id and re.search(
                r"\b(?:but|however|rather)\b.{0,100}\b(?:primary|main|principal)\b",
                option.rationale,
                re.I,
            ):
                issues.append(
                    "ambiguity: do not dismiss a true alternative using an unsupported priority"
                )
                break
    return issues
