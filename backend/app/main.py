from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError

from app.api.routes import health, quiz
from app.config import Settings
from app.errors import register_error_handlers
from app.services.llm_service import LLMService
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
    app = FastAPI(title="Text to Skill Tree API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    app.state.llm_service = LLMService(settings, configuration_valid)
    app.state.quiz_store = QuizStore(settings.quiz_ttl_seconds, settings.quiz_store_capacity)
    register_error_handlers(app)
    app.include_router(health.router, prefix="/api")
    app.include_router(quiz.router, prefix="/api")
    return app


app = create_app()
