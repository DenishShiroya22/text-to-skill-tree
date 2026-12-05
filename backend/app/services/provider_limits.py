"""Safe, numeric provider diagnostics; never retain raw error messages or IDs."""

import asyncio
import re
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from time import monotonic


def seconds(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
        return number if 0 <= number < 864000 else None
    except ValueError:
        pass
    parts = re.findall(r"(\d+(?:\.\d+)?)(ms|s|m|h)", value)
    if parts and "".join(number + unit for number, unit in parts) == value:
        return sum(
            float(number) * {"ms": 0.001, "s": 1, "m": 60, "h": 3600}[unit]
            for number, unit in parts
        )
    try:
        date = parsedate_to_datetime(value)
        if date.tzinfo is None:
            date = date.replace(tzinfo=UTC)
        return max(0, (date - datetime.now(UTC)).total_seconds())
    except (ValueError, TypeError, OverflowError):
        return None


def rate_snapshot(headers, body=None) -> dict:
    """Groq requests headers describe RPD; token headers describe TPM, not RPM."""
    result = {}
    for key in ("limit-requests", "remaining-requests", "limit-tokens", "remaining-tokens"):
        value = headers.get("x-ratelimit-" + key, "")
        if re.fullmatch(r"\d+(?:\.\d+)?", value):
            result[key.replace("-", "_")] = float(value)
    for key in ("retry-after", "x-ratelimit-reset-requests", "x-ratelimit-reset-tokens"):
        value = seconds(headers.get(key))
        if value is not None:
            result[key.removeprefix("x-ratelimit-").replace("-", "_") + "_seconds"] = value
    error = body.get("error", body) if isinstance(body, dict) else {}
    message = str(error.get("message", "")) if isinstance(error, dict) else ""
    # Match units only; account/org identifiers and arbitrary provider text never escape.
    match = re.search(
        r"\b(tokens?|requests?) per (minute|day)\b|\b(TPM|TPD|RPM|RPD)\b", message, re.I
    )
    if match:
        unit = match[3].upper() if match[3] else match[1][0].upper() + "P" + match[2][0].upper()
        result["kind"] = {
            "TPM": "tokens_per_minute",
            "TPD": "tokens_per_day",
            "RPM": "requests_per_minute",
            "RPD": "requests_per_day",
        }[unit]
        for label in ("limit", "used", "requested"):
            number = re.search(r"\b" + label + r"\s*[:=]?\s*(\d+(?:\.\d+)?)", message, re.I)
            if number:
                result[label] = float(number[1])
    elif result.get("remaining_requests") == 0:
        result["kind"] = "requests_per_day"
    elif result.get("remaining_tokens") == 0:
        result["kind"] = "tokens_per_minute"
    else:
        result["kind"] = "unknown"
    return result


class ProviderWindow:
    """One in-process serial lane per model, shared by all stages and API requests."""

    def __init__(self, clock=monotonic):
        self.lock = asyncio.Lock()
        self.clock = clock
        self.blocked_until = 0.0
        self.kind = "unknown"
        self.remaining_tokens = None
        self.token_limit = None
        self.observed_at = 0.0

    def observe(self, status, snapshot):
        now = self.clock()
        self.observed_at = now
        self.remaining_tokens = snapshot.get("remaining_tokens")
        self.token_limit = snapshot.get("limit_tokens")
        if status == 429:
            self.kind = snapshot["kind"]
            delay = snapshot.get("retry_after_seconds")
            if delay is None and self.kind == "tokens_per_minute":
                delay = snapshot.get("reset_tokens_seconds")
            elif delay is None and self.kind == "requests_per_day":
                delay = snapshot.get("reset_requests_seconds")
            # Unknown recovery times do not trigger immediate retry storms.
            self.blocked_until = now + max(0.25, delay if delay is not None else 60)

    def wait(self, estimated_input=0):
        now = self.clock()
        cooldown = max(0, self.blocked_until - now)
        if cooldown:
            return cooldown
        if self.remaining_tokens is not None and self.token_limit:
            available = min(
                self.token_limit,
                self.remaining_tokens + (now - self.observed_at) * self.token_limit / 60,
            )
            estimated_input = min(estimated_input, self.token_limit)
            # Estimate is only proactive pacing; it never authorizes bypassing validation.
            return max(0, min(60, (estimated_input - available) * 60 / self.token_limit))
        return 0
