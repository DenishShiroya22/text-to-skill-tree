from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from threading import Lock
from uuid import UUID, uuid4

from app.errors import AppError
from app.personas import PersonaId
from app.schemas.lesson import LessonSchema


@dataclass(frozen=True)
class StoredLesson:
    lesson_id: UUID
    source_text: str
    persona: PersonaId
    lesson: LessonSchema
    created_at: datetime
    expires_at: datetime


class LessonStore:
    def __init__(
        self,
        ttl_seconds: int = 1800,
        capacity: int = 200,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ):
        self._ttl = timedelta(seconds=ttl_seconds)
        self._capacity = capacity
        self._clock = clock
        self._lessons: dict[UUID, StoredLesson] = {}
        self._lock = Lock()

    def add(self, source_text: str, persona: PersonaId, lesson: LessonSchema) -> StoredLesson:
        with self._lock:
            now = self._clock()
            self._lessons = {
                key: item for key, item in self._lessons.items() if item.expires_at > now
            }
            if len(self._lessons) >= self._capacity:
                raise AppError(503, "lesson_capacity", "Lesson storage is busy. Try again later.")
            item = StoredLesson(uuid4(), source_text, persona, lesson, now, now + self._ttl)
            self._lessons[item.lesson_id] = item
            return item

    def get(self, lesson_id: UUID) -> StoredLesson:
        with self._lock:
            item = self._lessons.get(lesson_id)
            if item is None:
                raise AppError(404, "lesson_not_found", "Lesson not found. Start learning again.")
            if item.expires_at <= self._clock():
                raise AppError(410, "lesson_expired", "Your lesson expired. Generate a new lesson.")
            return item
