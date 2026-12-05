from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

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
    # Lists, progress and the heatmap are tens of KB of repetitive JSON: compress them.
    app.add_middleware(GZipMiddleware, minimum_size=1024)

    # Services raise these; one handler each replaces a try/except around every endpoint. Same body as HTTPException: {"detail": {"message", "code"}}.
    from app.llm.errors import LLMError
    from app.services.coach import CoachError
    from app.services.submissions import ProblemNotFound

    def _error(status: int, message: str, code: str) -> JSONResponse:
        return JSONResponse({"detail": {"message": message, "code": code}}, status_code=status)

    @app.exception_handler(CoachError)
    def coach_error(_: Request, e: CoachError) -> JSONResponse:
        return _error(e.status, str(e), e.code)

    @app.exception_handler(ProblemNotFound)
    def problem_not_found(_: Request, e: ProblemNotFound) -> JSONResponse:
        return JSONResponse({"detail": f"Problem '{e}' not found"}, status_code=404)

    @app.exception_handler(LLMError)
    def llm_error(_: Request, e: LLMError) -> JSONResponse:
        return _error(e.status, str(e), "llm")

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
