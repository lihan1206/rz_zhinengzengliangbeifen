from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import ManagedData, RoleEnum, User
from app.schemas import ManagedDataCreate, ManagedDataResponse
from app.services.audit_service import add_audit_log

router = APIRouter(prefix="/data", tags=["业务数据"])


@router.get("", response_model=list[ManagedDataResponse])
def list_data(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.OPERATOR, RoleEnum.VIEWER)),
):
    stmt = select(ManagedData).where(ManagedData.deleted.is_(False)).order_by(ManagedData.id.desc())
    return list(db.execute(stmt).scalars())


@router.post("", response_model=ManagedDataResponse)
def create_data(
    payload: ManagedDataCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.OPERATOR)),
):
    item = ManagedData(name=payload.name, value=payload.value)
    db.add(item)
    add_audit_log(
        db,
        actor=current_user.username,
        action="新增业务数据",
        target_type="managed_data",
        target_id="new",
        detail=item.name,
    )
    db.commit()
    db.refresh(item)
    return item


@router.delete("/{data_id}")
def delete_data(
    data_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.OPERATOR)),
):
    item = db.get(ManagedData, data_id)
    if not item:
        raise HTTPException(status_code=404, detail="数据不存在")

    item.deleted = True
    add_audit_log(
        db,
        actor=current_user.username,
        action="删除业务数据",
        target_type="managed_data",
        target_id=str(data_id),
        detail=item.name,
    )
    db.add(item)
    db.commit()
    return {"message": "删除成功"}
