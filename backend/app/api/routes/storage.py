from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import RoleEnum, StorageConfig, User
from app.schemas import StorageConfigResponse, StorageConfigUpdate
from app.services.audit_service import add_audit_log
from app.services.backup_service import backup_service

router = APIRouter(prefix="/storage", tags=["存储策略"])


@router.get("/config", response_model=StorageConfigResponse)
def get_storage_config(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.OPERATOR, RoleEnum.VIEWER)),
):
    config = db.execute(select(StorageConfig).limit(1)).scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="存储配置不存在")
    return config


@router.put("/config", response_model=StorageConfigResponse)
def update_storage_config(
    payload: StorageConfigUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.OPERATOR)),
):
    config = db.execute(select(StorageConfig).limit(1)).scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="存储配置不存在")

    config.retention_days = payload.retention_days
    config.compression_enabled = payload.compression_enabled
    config.encryption_enabled = payload.encryption_enabled
    db.add(config)
    add_audit_log(
        db,
        actor=current_user.username,
        action="更新存储策略",
        target_type="storage_config",
        target_id=str(config.id),
        detail=f"retention_days={config.retention_days}",
    )
    db.commit()
    db.refresh(config)
    return config


@router.post("/cleanup")
def cleanup_expired_backups(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.OPERATOR)),
):
    deleted_count = backup_service.cleanup_expired_backups(db, actor=current_user.username)
    return {"message": "清理完成", "deleted_count": deleted_count}
