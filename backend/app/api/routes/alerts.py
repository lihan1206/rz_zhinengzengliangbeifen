from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import AlertEvent, RoleEnum, User
from app.schemas import AlertEventResponse

router = APIRouter(prefix="/alerts", tags=["告警"])


@router.get("/events", response_model=list[AlertEventResponse])
def list_alert_events(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(RoleEnum.ADMIN, RoleEnum.OPERATOR, RoleEnum.VIEWER)),
):
    stmt = select(AlertEvent).order_by(AlertEvent.id.desc()).limit(200)
    return list(db.execute(stmt).scalars())
