from sqlalchemy.orm import Session

from app.models import AlertEvent


def create_alert_event(db: Session, message: str, level: str = "error") -> None:
    db.add(AlertEvent(message=message, level=level))
