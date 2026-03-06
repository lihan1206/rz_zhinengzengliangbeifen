import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.db.session import SessionLocal
from app.services.init_service import init_db_with_retry, seed_data
from app.services.scheduler_service import scheduler_service

setup_logging()
logger = logging.getLogger("app")
settings = get_settings()

app = FastAPI(title=settings.app_name, version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin, "http://localhost:3207"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup_event() -> None:
    init_db_with_retry()
    seed_data()
    scheduler_service.start(SessionLocal)
    scheduler_service.refresh_jobs()
    logger.info("application_started")


@app.on_event("shutdown")
def shutdown_event() -> None:
    scheduler_service.stop()
    logger.info("application_stopped")


@app.exception_handler(HTTPException)
async def http_exception_handler(_: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(Exception)
async def global_exception_handler(_: Request, exc: Exception):
    logger.exception("unhandled_exception")
    return JSONResponse(status_code=500, content={"detail": f"系统异常: {exc}"})


@app.get("/healthz")
def health_check() -> dict:
    return {"status": "ok"}


app.include_router(api_router, prefix=settings.api_prefix)
