from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    ad_studio,
    ai,
    analytics,
    automation,
    campaigns,
    communication,
    datasets,
    demo,
    forecasting,
    leads,
    reports,
    segmentation,
    settings as settings_api,
    simulator,
    workspaces,
)
from app.core.config import get_settings
from app.core.logging_config import configure_logging
from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.demo.sample_generator import ensure_sample_files
from app.models import models  # noqa: F401

app_settings = get_settings()
configure_logging(app_settings.log_level)
logger = logging.getLogger("marketingflow")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    app_settings.ensure_directories()
    Base.metadata.create_all(bind=engine)
    ensure_sample_files()
    # Ensure at least one default workspace exists on first run
    db = SessionLocal()
    try:
        if db.query(models.Workspace).count() == 0:
            db.add(
                models.Workspace(
                    name="Client A — Default Workspace",
                    industry="Digital Marketing",
                    description="Primary client workspace for uploaded marketing datasets.",
                    currency="INR",
                    is_demo=False,
                )
            )
            db.commit()
    finally:
        db.close()
    yield


app = FastAPI(
    title="MarketingFlow AI API",
    description="Universal Marketing Data Intelligence, Predictive Forecasting & Automation Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=app_settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def safe_global_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled server error: %s", type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal processing error occurred. Please check inputs or server logs."},
    )


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "app": app_settings.app_name}


app.include_router(workspaces.router)
app.include_router(datasets.router)
app.include_router(analytics.router)
app.include_router(ai.router)
app.include_router(forecasting.router)
app.include_router(segmentation.router)
app.include_router(leads.router)
app.include_router(campaigns.router)
app.include_router(automation.router)
app.include_router(simulator.router)
app.include_router(reports.router)
app.include_router(settings_api.router)
app.include_router(demo.router)
app.include_router(communication.router)
app.include_router(ad_studio.router)
