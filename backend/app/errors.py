import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

logger = logging.getLogger(__name__)


class AppError(Exception):
    def __init__(self, status: int, code: str, message: str, retry_after: int | None = None):
        self.status = status
        self.code = code
        self.message = message
        self.retry_after = retry_after


def error_response(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError) -> JSONResponse:
        response = error_response(exc.status, exc.code, exc.message)
        if exc.retry_after is not None:
            response.headers["Retry-After"] = str(exc.retry_after)
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Never echo input values, which may contain private educational content.
        if any(error["loc"][-1:] == ("persona",) for error in exc.errors()):
            return error_response(
                422, "invalid_persona", "Choose The Gen Z Tutor or The Socratic Professor."
            )
        if any(error["loc"][-1:] == ("difficulty",) for error in exc.errors()):
            return error_response(422, "invalid_difficulty", "Choose easy, medium, or hard.")
        return error_response(
            422,
            "invalid_request",
            "Check your request. Text must contain 20–12,000 characters, question_count must be "
            "a whole number from 5 to 20, and IDs must be valid UUIDs.",
        )

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException) -> JSONResponse:
        return error_response(exc.status_code, "http_error", "The request could not be completed.")

    @app.exception_handler(Exception)
    async def unexpected_error(_: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled application error (%s)", type(exc).__name__)
        return error_response(500, "internal_error", "Something went wrong. Please try again.")
