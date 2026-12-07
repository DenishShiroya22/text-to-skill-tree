"""Small deterministic checks; these complement, rather than prove, semantic review."""

import math
import re
from difflib import SequenceMatcher

from app.schemas.quiz_quality import CognitiveLevel, QuizDraft, normalize_evidence, normalized

LEVELS: tuple[CognitiveLevel, ...] = ("remember", "understand", "apply", "analyze")
DEFAULT_TARGETS = {
    "easy": [40, 50, 10, 0],
    "medium": [10, 40, 40, 10],
    "hard": [0, 20, 40, 40],
}


def asserts_certainty(text: str) -> bool:
    """Conservative language check, not a logical entailment classifier."""
    for clause in re.split(r"[.!?;]|\bbut\b", text.casefold()):
        for match in re.finditer(
            r"\b(?:ensures?|guarantee[sd]?|always|necessarily|inevitably|certainly|prevents?)\b",
            clause,
        ):
            prefix = clause[: match.start()].split()[-4:]
            suffix = clause[match.end() :].split()[:2]
            if (
                not set(prefix)
                & {
                    "not",
                    "no",
                    "never",
                    "cannot",
                    "can't",
                    "may",
                    "might",
                    "can",
                    "could",
                    "without",
                }
                and "not" not in suffix
            ):
                return True
    return False


def stronger_than_evidence(claim: str, evidence: str) -> bool:
    return asserts_certainty(claim) and not asserts_certainty(evidence)


def evidence_context(source: str, quotes: list[str]) -> str:
    """Retain evidence neighbours and explicit source qualifications; never truncate a quote."""
    if len(source) <= 3000 or not quotes:
        return source
    paragraphs = re.split(r"\n\s*\n", source)
    selected = set()
    for quote in quotes:
        matches = [
            i
            for i, paragraph in enumerate(paragraphs)
            if normalize_evidence(quote) in normalize_evidence(paragraph)
        ]
        if not matches:
            return source
        for index in matches:
            selected.update(range(max(0, index - 1), min(len(paragraphs), index + 2)))
    # A qualification may occur far from the supporting quotation. Keep explicit
    # exceptions/conditions even when their topic was not selected by the planner.
    qualifications = re.compile(
        r"\b(if|unless|except|only|not|cannot|without|provided|assuming|however|"
        r"necessary|sufficient|may|might|can|when)\b",
        re.I,
    )
    for index, paragraph in enumerate(paragraphs):
        if qualifications.search(paragraph):
            selected.update(range(max(0, index - 1), min(len(paragraphs), index + 2)))
    return "\n\n".join(paragraphs[i] for i in sorted(selected))


def source_passages(source: str) -> list[str]:
    """Partition all notes into exact, bounded source spans; never invent a quotation."""
    passages = []
    for sentence in re.split(r"\n\s*\n|(?<=[.!?])\s+", source):
        remainder = sentence.strip()
        while remainder:
            end = len(remainder) if len(remainder) <= 480 else remainder.rfind(" ", 0, 480)
            if end <= 0:
                end = min(480, len(remainder))
            passages.append(remainder[:end])
            remainder = remainder[end:].lstrip()
    # Short fragments stay visible; the existing quote schema prevents using
    # fewer than 12 characters as independent evidence.
    return passages


def allocate_levels(count: int, weights: list[int]) -> dict[CognitiveLevel, int]:
    """Largest remainder allocation, stable ties favour understanding before recall."""
    exact = [count * value / sum(weights) for value in weights]
    allocated = [math.floor(value) for value in exact]
    priority = sorted(range(4), key=lambda i: (-(exact[i] - allocated[i]), (1, 0, 2, 3)[i]))
    for i in priority[: count - sum(allocated)]:
        allocated[i] += 1
    return dict(zip(LEVELS, allocated, strict=True))


def similar(a: str, b: str) -> bool:
    a = a.removeprefix("Choose the answer supported by the notes. ")
    b = b.removeprefix("Choose the answer supported by the notes. ")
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


def source_support_task(question: str) -> bool:
    """Only explicit positive support-selection tasks use a closed-source criterion."""
    if question.startswith("Choose the answer supported by the notes. "):
        return True
    return bool(
        re.search(
            r"\bwhich (?:statement|explanation|conclusion|prediction)"
            r"(?: about [^?]{1,120})? is (?:directly )?supported by (?:the |your |these )?"
            r"(?:notes|passage)\s*\?\s*$",
            question,
            re.I,
        )
    )


def scope_question(question: str) -> str:
    prefix = "Choose the answer supported by the notes. "
    if source_support_task(question) or len(prefix + question) > 500:
        return question
    return prefix + question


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
    if stronger_than_evidence(correct_text, " ".join(question.evidence)):
        issues.append(
            "source_entailment: answer asserts certainty beyond its evidence; "
            "qualify the claim and supply the stated conditions"
        )
    for text in (question.explanation, question.takeaway):
        if stronger_than_evidence(text, " ".join(question.evidence)):
            issues.append("source_entailment: feedback strengthens the source into a guarantee")
            break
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
