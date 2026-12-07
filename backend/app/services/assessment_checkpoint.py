"""Bounded, private checkpoints for resuming interrupted assessment requests."""

import asyncio
import hashlib
import json
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import wraps
from time import monotonic

from pydantic import BaseModel

from app.errors import AppError


def digest(value) -> str:
    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            default=lambda item: (
                item.model_dump(mode="json") if isinstance(item, BaseModel) else str(item)
            ),
        ).encode()
    ).hexdigest()


@dataclass
class StructuralRetry:
    attempts: int = 0
    hints: list[dict] | None = None
    max_tokens: int | None = None


@dataclass
class Checkpoint:
    created_at: float
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    responses: dict[str, BaseModel] = field(default_factory=dict)
    orders: dict[str, list[int]] = field(default_factory=dict)
    retries: dict[str, StructuralRetry] = field(default_factory=dict)
    requests: int = 0


class Checkpoints:
    def __init__(self, ttl=1800, capacity=32, clock=monotonic):
        self.ttl, self.capacity, self.clock = ttl, capacity, clock
        self.items: dict[str, Checkpoint] = {}

    def get(self, key):
        now = self.clock()
        self.items = {
            key: item
            for key, item in self.items.items()
            if item.lock.locked() or now - item.created_at < self.ttl
        }
        if key not in self.items:
            if len(self.items) >= self.capacity:
                idle = next(
                    (key for key, item in self.items.items() if not item.lock.locked()), None
                )
                if idle is None:
                    raise AppError(
                        503, "quiz_capacity", "Quiz preparation is busy. Try again shortly."
                    )
                del self.items[idle]
            self.items[key] = Checkpoint(now)
        return self.items[key]

    def discard(self, key, item):
        if self.items.get(key) is item:
            del self.items[key]


current_checkpoint: ContextVar[Checkpoint | None] = ContextVar(
    "assessment_checkpoint", default=None
)


def resume_assessment(function):
    @wraps(function)
    async def run(llm, *args, **kwargs):
        key = digest([args, kwargs])
        checkpoint = llm.checkpoints.get(key)
        try:
            async with asyncio.timeout(llm.settings.quiz_deadline_seconds), checkpoint.lock:
                token = current_checkpoint.set(checkpoint)
                try:
                    result = await function(llm, *args, **kwargs)
                finally:
                    current_checkpoint.reset(token)
        except AppError as error:
            if error.code not in {
                "provider_rate_limit",
                "provider_timeout",
                "provider_unavailable",
            }:
                llm.checkpoints.discard(key, checkpoint)
            raise
        except TimeoutError:
            raise AppError(
                504, "provider_timeout", "Quiz preparation took too long. Try again to resume."
            ) from None
        except asyncio.CancelledError:
            raise
        except Exception:
            llm.checkpoints.discard(key, checkpoint)
            raise
        else:
            llm.checkpoints.discard(key, checkpoint)
            return result

    return run
