from sqlalchemy.orm import Session

from app.models import AuditLog


def add_audit_log(
    db: Session,
    actor: str,
    action: str,
    target_type: str,
    target_id: str,
    detail: str,
) -> None:
    db.add(
        AuditLog(
            actor=actor,
            action=action,
            target_type=target_type,
            target_id=target_id,
            detail=detail,
        )
    )
