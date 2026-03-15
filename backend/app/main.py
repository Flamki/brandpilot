from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import get_service, router
from app.config import get_settings
from app.services.scheduler import IntervalScheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)

settings = get_settings()
app = FastAPI(title=settings.app_name, version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)

scheduler: IntervalScheduler | None = None


@app.on_event("startup")
def startup_event() -> None:
    global scheduler
    if settings.scheduler_enabled:
        service = get_service()
        scheduler = IntervalScheduler(
            interval_seconds=settings.scheduler_interval_minutes * 60,
            job=service.run,
        )
        scheduler.start()


@app.on_event("shutdown")
def shutdown_event() -> None:
    if scheduler is not None:
        scheduler.stop()
