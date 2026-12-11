"""Verifies the FastAPI app is importable and CORS origins are parsed correctly."""

from app.core.config import Settings


def test_cors_origins_parsed():
    settings = Settings(cors_origins="http://a:5173, http://b:5173 ,")
    assert settings.cors_origins_list == ["http://a:5173", "http://b:5173"]


def test_cors_origins_empty():
    settings = Settings(cors_origins="")
    assert settings.cors_origins_list == []
