"""FastAPI application factory.

Keeps app creation separate from the uvicorn entrypoint so tests can import
the app without starting a server.
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes.router import api_router
from app.core.config import get_settings
from app.core.logging_config import configure_logging
from app.db.init_db import init_db
from app.services.errors import ConflictError, InvalidTransitionError, NotFoundError, ValidationError_


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    init_db()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        # Interactive API docs are unnecessary exposure in production.
        docs_url="/docs" if settings.environment == "development" else None,
        redoc_url=None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    # Consistent error shape for every domain error raised by services.
    @app.exception_handler(NotFoundError)
    @app.exception_handler(ConflictError)
    @app.exception_handler(ValidationError_)
    @app.exception_handler(InvalidTransitionError)
    async def domain_error_handler(request: Request, exc: Exception) -> JSONResponse:
        status = 404 if isinstance(exc, NotFoundError) else 409 if isinstance(exc, ConflictError) else 422
        return JSONResponse(status_code=status, content={"detail": str(exc)})

    app.include_router(api_router, prefix="/api")

    return app


app = create_app()
