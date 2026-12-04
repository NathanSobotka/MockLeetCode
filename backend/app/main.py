from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="MockLeetCode", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "sandbox_mode": settings.sandbox_mode}

    from app.api import coach, learning, lld, problems, walkthrough

    app.include_router(problems.router)
    app.include_router(learning.router)
    app.include_router(coach.router)
    app.include_router(lld.router)
    app.include_router(walkthrough.problem_router)
    app.include_router(walkthrough.lld_router)

    @app.on_event("startup")
    def load_ai_choice() -> None:
        # Restore the provider/model picked on the Settings page. Uses get_db through the
        # dependency overrides, so tests read their own temporary database.
        from app.db.session import get_db
        from app.llm.provider import load_choice

        gen = app.dependency_overrides.get(get_db, get_db)()
        try:
            load_choice(next(gen))
        finally:
            gen.close()

    return app


app = create_app()
