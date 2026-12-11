"""Shared router dependencies and error -> HTTP mapping."""

from fastapi import Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.errors import ConflictError, InvalidTransitionError, NotFoundError, ValidationError_

db_dep = Depends(get_db)


def error_responses() -> dict:
    return {
        404: {"description": "Not found"},
        409: {"description": "Conflict"},
        422: {"description": "Validation error"},
    }


def to_http_error(exc: Exception) -> JSONResponse:
    if isinstance(exc, NotFoundError):
        return JSONResponse(status_code=404, content={"detail": str(exc)})
    if isinstance(exc, ConflictError):
        return JSONResponse(status_code=409, content={"detail": str(exc)})
    if isinstance(exc, (ValidationError_, InvalidTransitionError)):
        return JSONResponse(status_code=422, content={"detail": str(exc)})
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
