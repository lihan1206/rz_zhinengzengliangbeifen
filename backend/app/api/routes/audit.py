from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import AuditLog, RoleEnum, User
from app.schemas import AuditLogResponse

router = APIRouter(prefix="/audit", tags=["审计日志"])


@router.get("/logs", response_model=list[AuditLogResponse])
def list_audit_logs(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.OPERATOR, RoleEnum.VIEWER)),
):
    stmt = select(AuditLog).order_by(AuditLog.id.desc()).limit(300)
    return list(db.execute(stmt).scalars())
