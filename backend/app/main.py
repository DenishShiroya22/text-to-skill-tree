from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError

from app.api.routes import health, lessons, quiz
from app.config import Settings
from app.errors import register_error_handlers
from app.services.lesson_service import LessonService
from app.services.llm_service import LLMService
from app.storage.lesson_store import LessonStore
from app.storage.quiz_store import QuizStore


def create_app(settings: Settings | None = None) -> FastAPI:
    configuration_valid = True
    if settings is None:
        try:
            settings = Settings()
        except ValidationError:
            # Health remains available even when environment configuration is invalid.
            settings = Settings.model_construct()
            configuration_valid = False
    app = FastAPI(title="Text to Skill Tree API", version="0.2.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        expose_headers=["Retry-After"],
    )
    app.state.llm_service = LLMService(settings, configuration_valid)
    app.state.quiz_store = QuizStore(settings.quiz_ttl_seconds, settings.quiz_store_capacity)
    app.state.lesson_store = LessonStore(
        settings.lesson_ttl_seconds, settings.lesson_store_capacity
    )
    app.state.lesson_service = LessonService(
        app.state.llm_service,
        app.state.lesson_store,
        app.state.quiz_store,
    )
    register_error_handlers(app)
    app.include_router(health.router, prefix="/api")
    app.include_router(quiz.router, prefix="/api")
    app.include_router(lessons.router, prefix="/api")
    return app


app = create_app()
