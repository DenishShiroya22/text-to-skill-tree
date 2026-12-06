from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

from app.errors import AppError


@dataclass
class RequestBudget:
    limit: int
    requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0

    async def request(self, request):
        if self.requests >= self.limit:
            raise AppError(
                429,
                "assessment_budget",
                "Assessment generation reached its request limit. Try fewer questions.",
            )
        self.requests += 1

    async def response(self, response):
        if response.is_success:
            await response.aread()
            body = response.json()
            usage = (body.get("usage") or {}) if isinstance(body, dict) else {}
            self.input_tokens += usage.get("prompt_tokens") or 0
            self.output_tokens += usage.get("completion_tokens") or 0


current_budget: ContextVar[RequestBudget | None] = ContextVar("assessment_budget", default=None)


@contextmanager
def assessment_budget(limit: int, requests: int = 0):
    budget = RequestBudget(limit, requests=requests)
    token = current_budget.set(budget)
    try:
        yield budget
    finally:
        current_budget.reset(token)
