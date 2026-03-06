import logging
from collections.abc import Callable

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import BackupRecord, BackupTask
from app.services.backup_service import backup_service

logger = logging.getLogger("scheduler_service")


class SchedulerService:
    def __init__(self) -> None:
        settings = get_settings()
        self.scheduler = BackgroundScheduler(timezone=settings.scheduler_timezone)
        self._db_factory: Callable[[], Session] | None = None

    def start(self, db_factory: Callable[[], Session]) -> None:
        if self.scheduler.running:
            return
        self._db_factory = db_factory
        self.scheduler.start()
        logger.info("scheduler_started")

    def stop(self) -> None:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
            logger.info("scheduler_stopped")

    def refresh_jobs(self) -> None:
        if not self._db_factory:
            return
        if not self.scheduler.running:
            return

        for job in self.scheduler.get_jobs():
            if job.id.startswith("backup_task_"):
                self.scheduler.remove_job(job.id)

        db = self._db_factory()
        try:
            tasks = list(db.execute(select(BackupTask).where(BackupTask.enabled.is_(True))).scalars())
        finally:
            db.close()

        for task in tasks:
            self.scheduler.add_job(
                self.run_task,
                trigger=IntervalTrigger(minutes=task.interval_minutes),
                id=f"backup_task_{task.id}",
                args=[task.id],
                replace_existing=True,
            )
        logger.info("scheduler_jobs_refreshed task_count=%s", len(tasks))

    def run_task(self, task_id: int) -> None:
        if not self._db_factory:
            return
        db = self._db_factory()
        try:
            task = db.get(BackupTask, task_id)
            if not task or not task.enabled:
                return
            record = backup_service.create_backup(
                db=db,
                backup_type=task.backup_type,
                actor="system",
                task_id=task.id,
                strategy=task.strategy,
            )
            if task.auto_verify and record.status.value == "success":
                latest = db.get(BackupRecord, record.id)
                if latest:
                    backup_service.verify_backup(db, latest, actor="system")
        except Exception:  # noqa: BLE001
            logger.exception("scheduled_task_failed task_id=%s", task_id)
        finally:
            db.close()


scheduler_service = SchedulerService()
