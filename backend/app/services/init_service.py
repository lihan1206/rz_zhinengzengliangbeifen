import logging
import time

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import Base, SessionLocal, engine
from app.models import AlertRule, BackupTask, BackupTypeEnum, ManagedData, RoleEnum, StorageConfig, User

logger = logging.getLogger("init_service")


def init_db_with_retry(max_attempts: int = 30, delay_seconds: int = 2) -> None:
    for attempt in range(1, max_attempts + 1):
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            Base.metadata.create_all(bind=engine)
            logger.info("database_ready attempt=%s", attempt)
            return
        except Exception:  # noqa: BLE001
            logger.warning("database_not_ready attempt=%s", attempt)
            time.sleep(delay_seconds)
    raise RuntimeError("数据库连接失败，请检查 MySQL 容器状态")


def seed_data() -> None:
    settings = get_settings()
    db: Session = SessionLocal()

    try:
        users = list(db.execute(select(User)).scalars())
        if not users:
            db.add_all(
                [
                    User(username="admin", password_hash=hash_password("123456"), role=RoleEnum.ADMIN),
                    User(username="ops", password_hash=hash_password("123456"), role=RoleEnum.OPERATOR),
                    User(username="viewer", password_hash=hash_password("123456"), role=RoleEnum.VIEWER),
                ]
            )

        if not db.execute(select(StorageConfig)).scalar_one_or_none():
            db.add(
                StorageConfig(
                    provider="local",
                    local_path=settings.backup_root,
                    retention_days=settings.retention_days,
                    compression_enabled=True,
                    encryption_enabled=False,
                )
            )

        if not db.execute(select(AlertRule)).scalar_one_or_none():
            db.add(AlertRule(name="默认失败告警", channel="email", fail_threshold=1, receiver="ops@example.com"))

        tasks = list(db.execute(select(BackupTask)).scalars())
        if not tasks:
            db.add_all(
                [
                    BackupTask(
                        name="每小时增量备份",
                        backup_type=BackupTypeEnum.INCREMENTAL,
                        strategy="timestamp",
                        interval_minutes=60,
                        priority=8,
                        auto_verify=True,
                        enabled=True,
                    ),
                    BackupTask(
                        name="每日全量备份",
                        backup_type=BackupTypeEnum.FULL,
                        strategy="full",
                        interval_minutes=1440,
                        priority=6,
                        auto_verify=True,
                        enabled=True,
                    ),
                ]
            )

        data_rows = list(db.execute(select(ManagedData)).scalars())
        if not data_rows:
            db.add_all(
                [
                    ManagedData(name="订单服务", value="最近一次同步成功"),
                    ManagedData(name="库存服务", value="库存阈值更新为 100"),
                    ManagedData(name="结算服务", value="新增结算规则 V2"),
                ]
            )

        db.commit()
        logger.info("seed_completed")
    finally:
        db.close()
