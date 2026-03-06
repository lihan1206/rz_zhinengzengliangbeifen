from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import BackupTask, RoleEnum, User
from app.schemas import BackupTaskCreate, BackupTaskResponse, BackupTaskUpdate
from app.services.audit_service import add_audit_log
from app.services.scheduler_service import scheduler_service

router = APIRouter(prefix="/tasks", tags=["备份任务"])


@router.get("", response_model=list[BackupTaskResponse])
def list_tasks(db: Session = Depends(get_db), _: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.OPERATOR, RoleEnum.VIEWER))):
    return list(db.execute(select(BackupTask).order_by(BackupTask.priority.desc(), BackupTask.id.desc())).scalars())


@router.post("", response_model=BackupTaskResponse)
def create_task(
    payload: BackupTaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.OPERATOR)),
):
    exists = db.execute(select(BackupTask).where(BackupTask.name == payload.name)).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=409, detail="任务名称已存在")

    task = BackupTask(**payload.model_dump())
    db.add(task)
    add_audit_log(
        db,
        actor=current_user.username,
        action="创建任务",
        target_type="backup_task",
        target_id="new",
        detail=task.name,
    )
    db.commit()
    db.refresh(task)
    scheduler_service.refresh_jobs()
    return task


@router.put("/{task_id}", response_model=BackupTaskResponse)
def update_task(
    task_id: int,
    payload: BackupTaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.OPERATOR)),
):
    task = db.get(BackupTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    for key, value in payload.model_dump().items():
        setattr(task, key, value)

    add_audit_log(
        db,
        actor=current_user.username,
        action="更新任务",
        target_type="backup_task",
        target_id=str(task_id),
        detail=task.name,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    scheduler_service.refresh_jobs()
    return task


@router.delete("/{task_id}")
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.OPERATOR)),
):
    task = db.get(BackupTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    name = task.name
    db.delete(task)
    add_audit_log(
        db,
        actor=current_user.username,
        action="删除任务",
        target_type="backup_task",
        target_id=str(task_id),
        detail=name,
    )
    db.commit()
    scheduler_service.refresh_jobs()
    return {"message": "删除成功"}
