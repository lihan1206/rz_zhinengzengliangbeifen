from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import BackupRecord, BackupTask, BackupTypeEnum, RoleEnum, User
from app.schemas import BackupRecordResponse, RestoreRequest, TriggerBackupRequest
from app.services.backup_service import backup_service

router = APIRouter(prefix="/backups", tags=["备份记录"])


def _get_task_or_none(db: Session, task_id: int | None) -> BackupTask | None:
    if task_id is None:
        return None
    task = db.get(BackupTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


@router.get("", response_model=list[BackupRecordResponse])
def list_backups(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.OPERATOR, RoleEnum.VIEWER)),
):
    stmt = select(BackupRecord).order_by(BackupRecord.id.desc()).limit(200)
    return list(db.execute(stmt).scalars())


@router.post("/trigger/full", response_model=BackupRecordResponse)
def trigger_full_backup(
    payload: TriggerBackupRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.OPERATOR)),
):
    task = _get_task_or_none(db, payload.task_id)
    strategy = task.strategy if task else "full"
    record = backup_service.create_backup(
        db,
        backup_type=BackupTypeEnum.FULL,
        actor=current_user.username,
        task_id=task.id if task else None,
        strategy=strategy,
    )
    if task and task.auto_verify:
        record = backup_service.verify_backup(db, record, actor=current_user.username)
    return record


@router.post("/trigger/incremental", response_model=BackupRecordResponse)
def trigger_incremental_backup(
    payload: TriggerBackupRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.OPERATOR)),
):
    task = _get_task_or_none(db, payload.task_id)
    strategy = task.strategy if task else "timestamp"
    record = backup_service.create_backup(
        db,
        backup_type=BackupTypeEnum.INCREMENTAL,
        actor=current_user.username,
        task_id=task.id if task else None,
        strategy=strategy,
    )
    if task and task.auto_verify:
        record = backup_service.verify_backup(db, record, actor=current_user.username)
    return record


@router.post("/{record_id}/verify", response_model=BackupRecordResponse)
def verify_backup(
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.OPERATOR)),
):
    record = db.get(BackupRecord, record_id)
    if not record:
        raise HTTPException(status_code=404, detail="备份记录不存在")
    return backup_service.verify_backup(db, record, actor=current_user.username)


@router.post("/{record_id}/restore")
def restore_backup(
    record_id: int,
    payload: RestoreRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.OPERATOR)),
):
    record = db.get(BackupRecord, record_id)
    if not record:
        raise HTTPException(status_code=404, detail="备份记录不存在")
    result = backup_service.restore_backup(db, record, payload=payload, actor=current_user.username)
    return {
        "message": "已完成恢复流程" if not payload.dry_run else "已完成模拟恢复",
        "result": {
            "id": result.id,
            "dry_run": result.dry_run,
            "status": result.status.value,
            "details": result.details_json,
        },
    }


@router.post("/merge")
def merge_incremental_backups(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.OPERATOR)),
):
    record = backup_service.merge_recent_incrementals(db, actor=current_user.username)
    if not record:
        return {"message": "可合并的增量备份不足两条"}
    return {"message": "增量合并成功", "record_id": record.id}
