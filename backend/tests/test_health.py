from httpx import ASGITransport, AsyncClient

from app.config import Settings
from app.main import create_app


async def test_health_does_not_call_provider(client, app):
    response = await client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    app.state.llm_service.generate.assert_not_called()


async def test_invalid_environment_does_not_break_health(monkeypatch):
    monkeypatch.setenv("QUIZ_TTL_SECONDS", "not-a-number")
    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        assert (await client.get("/api/health")).json() == {"status": "ok"}
        response = await client.post("/api/quiz/generate", json={"text": "a" * 30})
        assert response.status_code == 503


async def test_cors_only_accepts_configured_origin_and_local_alias(client):
    for origin, allowed in [
        ("http://localhost:5173", True),
        ("http://127.0.0.1:5173", True),
        ("http://127.0.0.1:5174", False),
        ("https://other.test", False),
    ]:
        response = await client.options(
            "/api/quiz/generate",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type",
            },
        )
        assert (response.headers.get("access-control-allow-origin") == origin) is allowed


def test_cors_alias_is_limited_to_loopback_hosts():
    assert Settings(_env_file=None, frontend_origin="https://learn.example.com").cors_origins == [
        "https://learn.example.com",
    ]
    assert Settings(_env_file=None, frontend_origin="http://127.0.0.1:5173").cors_origins == [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ]
