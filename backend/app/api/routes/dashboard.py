from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import BackupRecord, BackupStatusEnum, BackupTask, ManagedData, User
from app.schemas import DashboardSummary

router = APIRouter(prefix="/dashboard", tags=["仪表盘"])


@router.get("/summary", response_model=DashboardSummary)
def summary(db: Session = Depends(get_db), _: User = Depends(get_current_user)) -> DashboardSummary:
    total_tasks = db.scalar(select(func.count(BackupTask.id))) or 0
    enabled_tasks = db.scalar(select(func.count(BackupTask.id)).where(BackupTask.enabled.is_(True))) or 0
    total_backups = db.scalar(select(func.count(BackupRecord.id))) or 0
    success_backups = (
        db.scalar(select(func.count(BackupRecord.id)).where(BackupRecord.status == BackupStatusEnum.SUCCESS)) or 0
    )
    failed_backups = (
        db.scalar(select(func.count(BackupRecord.id)).where(BackupRecord.status == BackupStatusEnum.FAILED)) or 0
    )
    data_rows = db.scalar(select(func.count(ManagedData.id)).where(ManagedData.deleted.is_(False))) or 0

    return DashboardSummary(
        total_tasks=total_tasks,
        enabled_tasks=enabled_tasks,
        total_backups=total_backups,
        success_backups=success_backups,
        failed_backups=failed_backups,
        data_rows=data_rows,
    )
