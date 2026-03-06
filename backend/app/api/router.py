from fastapi import APIRouter

from app.api.routes import alerts, audit, auth, backups, dashboard, data_records, storage, tasks

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(tasks.router)
api_router.include_router(backups.router)
api_router.include_router(data_records.router)
api_router.include_router(alerts.router)
api_router.include_router(storage.router)
api_router.include_router(audit.router)
