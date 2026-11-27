"""MedVision AI API entry point.

Run locally:  uvicorn app.main:app --reload --port 8000   (from backend/)
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import Settings, get_settings
from .ml.registry import ModelRegistry
from .routers import analyses, assistant, dashboard, notifications, profile, system
from .services.assistant import AnthropicBackend
from .services.database import SupabaseDatabase
from .services.storage import SupabaseStorage

log = logging.getLogger("medvision")


def create_app(settings: Settings | None = None, *, connect: bool = True) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        registry = ModelRegistry(settings.model_store_dir)
        registry.load_all()
        app.state.registry = registry
        if connect:
            if settings.supabase_configured:
                app.state.db = SupabaseDatabase(settings.supabase_url, settings.supabase_secret_key)
                app.state.storage = SupabaseStorage(settings.supabase_url, settings.supabase_secret_key, settings.storage_bucket)
            else:
                log.warning("Supabase is not configured; data endpoints will return 503 until it is.")
            if settings.anthropic_api_key:
                app.state.assistant = AnthropicBackend(settings.anthropic_api_key, settings.assistant_model, settings.assistant_max_tokens)
            else:
                log.warning("ANTHROPIC_API_KEY is not set; the assistant is disabled.")
        yield
        for name in ("db", "storage"):
            client = getattr(app.state, name, None)
            if client is not None and hasattr(client, "aclose"):
                await client.aclose()

    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Content-Disposition"],
        max_age=600,
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        field = ".".join(str(p) for p in first.get("loc", [])[1:]) or "request"
        return JSONResponse(status_code=422, content={"detail": f"Invalid {field}: {first.get('msg', 'invalid value')}"})

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception) -> JSONResponse:
        log.exception("Unhandled error", exc_info=exc)
        return JSONResponse(status_code=500, content={"detail": "Something went wrong on the server."})

    for router in (system.router, profile.router, analyses.router, dashboard.router, notifications.router, assistant.router):
        app.include_router(router)
    return app


app = create_app()
