from __future__ import annotations

import gzip
import hashlib
import json
import logging
import os
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    BackupRecord,
    BackupStatusEnum,
    BackupTypeEnum,
    IntegrityCheck,
    ManagedData,
    RestoreRecord,
    StorageConfig,
    VerifyStatusEnum,
)
from app.schemas import RestoreRequest
from app.services.alert_service import create_alert_event
from app.services.audit_service import add_audit_log

logger = logging.getLogger("backup_service")


class BackupService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.backup_root = Path(self.settings.backup_root)
        self.backup_root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _serialize_rows(rows: list[ManagedData]) -> list[dict]:
        return [
            {
                "id": row.id,
                "name": row.name,
                "value": row.value,
                "deleted": row.deleted,
                "updated_at": row.updated_at.isoformat(),
            }
            for row in rows
        ]

    @staticmethod
    def _build_checksum(file_bytes: bytes) -> str:
        return hashlib.sha256(file_bytes).hexdigest()

    def _save_payload(self, payload: dict, backup_type: BackupTypeEnum) -> tuple[str, int, str]:
        now_tag = datetime.utcnow().strftime("%Y%m%d%H%M%S")
        folder = self.backup_root / backup_type.value
        folder.mkdir(parents=True, exist_ok=True)
        output_path = folder / f"{backup_type.value}_{now_tag}.json.gz"

        text_data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        compressed = gzip.compress(text_data)
        output_path.write_bytes(compressed)
        checksum = self._build_checksum(compressed)
        return str(output_path), len(compressed), checksum

    @staticmethod
    def _load_payload(file_path: str) -> dict:
        compressed = Path(file_path).read_bytes()
        content = gzip.decompress(compressed).decode("utf-8")
        return json.loads(content)

    @staticmethod
    def _get_latest_success(db: Session) -> BackupRecord | None:
        stmt = (
            select(BackupRecord)
            .where(BackupRecord.status == BackupStatusEnum.SUCCESS)
            .order_by(BackupRecord.finished_at.desc())
            .limit(1)
        )
        return db.execute(stmt).scalar_one_or_none()

    def create_backup(
        self,
        db: Session,
        backup_type: BackupTypeEnum,
        actor: str,
        task_id: int | None = None,
        strategy: str = "timestamp",
    ) -> BackupRecord:
        record = BackupRecord(task_id=task_id, backup_type=backup_type, status=BackupStatusEnum.RUNNING)
        db.add(record)
        db.commit()
        db.refresh(record)

        try:
            rows_stmt = select(ManagedData)
            if backup_type == BackupTypeEnum.INCREMENTAL:
                latest_success = self._get_latest_success(db)
                baseline = datetime.fromtimestamp(0)
                if latest_success and latest_success.metadata_json.get("snapshot_time"):
                    baseline = datetime.fromisoformat(latest_success.metadata_json["snapshot_time"])
                elif latest_success and latest_success.finished_at:
                    baseline = latest_success.finished_at
                rows_stmt = rows_stmt.where(ManagedData.updated_at > baseline)
            rows = list(db.execute(rows_stmt.order_by(ManagedData.updated_at.asc())).scalars())
            snapshot_time = datetime.utcnow().isoformat()
            payload = {
                "backup_type": backup_type.value,
                "strategy": strategy,
                "generated_at": snapshot_time,
                "snapshot_time": snapshot_time,
                "row_count": len(rows),
                "rows": self._serialize_rows(rows),
            }
            file_path, file_size, checksum = self._save_payload(payload, backup_type)

            record.status = BackupStatusEnum.SUCCESS
            record.finished_at = datetime.utcnow()
            record.file_path = file_path
            record.file_size = file_size
            record.checksum = checksum
            record.row_count = len(rows)
            record.metadata_json = {
                "snapshot_time": snapshot_time,
                "strategy": strategy,
            }
            db.add(record)

            add_audit_log(
                db,
                actor=actor,
                action="创建备份",
                target_type="backup_record",
                target_id=str(record.id),
                detail=f"类型={backup_type.value}, 行数={len(rows)}",
            )
            db.commit()
            db.refresh(record)
            logger.info("backup_created id=%s type=%s rows=%s", record.id, backup_type.value, len(rows))
            return record
        except Exception as exc:  # noqa: BLE001
            record.status = BackupStatusEnum.FAILED
            record.finished_at = datetime.utcnow()
            record.error_message = str(exc)
            db.add(record)
            create_alert_event(db, message=f"备份失败: {exc}", level="error")
            add_audit_log(
                db,
                actor=actor,
                action="备份失败",
                target_type="backup_record",
                target_id=str(record.id),
                detail=str(exc),
            )
            db.commit()
            logger.exception("backup_failed id=%s", record.id)
            raise

    def verify_backup(self, db: Session, record: BackupRecord, actor: str) -> BackupRecord:
        if not record.file_path:
            raise ValueError("备份文件不存在")

        try:
            compressed = Path(record.file_path).read_bytes()
            checksum = self._build_checksum(compressed)
            status = VerifyStatusEnum.SUCCESS if checksum == record.checksum else VerifyStatusEnum.FAILED
            message = "校验通过" if status == VerifyStatusEnum.SUCCESS else "校验失败：校验码不一致"

            record.verify_status = status
            db.add(record)
            db.add(IntegrityCheck(backup_record_id=record.id, status=status, message=message))
            add_audit_log(
                db,
                actor=actor,
                action="校验备份",
                target_type="backup_record",
                target_id=str(record.id),
                detail=message,
            )
            if status == VerifyStatusEnum.FAILED:
                create_alert_event(db, message=f"备份校验失败，记录ID={record.id}")
            db.commit()
            db.refresh(record)
            return record
        except Exception as exc:  # noqa: BLE001
            create_alert_event(db, message=f"备份校验异常: {exc}")
            logger.exception("backup_verify_failed id=%s", record.id)
            raise

    def restore_backup(self, db: Session, record: BackupRecord, payload: RestoreRequest, actor: str) -> RestoreRecord:
        if not record.file_path:
            raise ValueError("备份文件不存在")

        backup_payload = self._load_payload(record.file_path)
        rows = backup_payload.get("rows", [])

        if not payload.dry_run:
            for item in rows:
                existing = db.get(ManagedData, item["id"])
                if existing:
                    existing.name = item["name"]
                    existing.value = item["value"]
                    existing.deleted = item["deleted"]
                    existing.updated_at = datetime.fromisoformat(item["updated_at"])
                else:
                    db.add(
                        ManagedData(
                            id=item["id"],
                            name=item["name"],
                            value=item["value"],
                            deleted=item["deleted"],
                            updated_at=datetime.fromisoformat(item["updated_at"]),
                        )
                    )

        restore_record = RestoreRecord(
            backup_record_id=record.id,
            dry_run=payload.dry_run,
            target_database=payload.target_database,
            target_table=payload.target_table,
            status=BackupStatusEnum.SUCCESS,
            details_json={"restored_rows": len(rows), "backup_type": record.backup_type.value},
        )
        db.add(restore_record)
        add_audit_log(
            db,
            actor=actor,
            action="恢复备份",
            target_type="backup_record",
            target_id=str(record.id),
            detail=f"dry_run={payload.dry_run}, 行数={len(rows)}",
        )
        db.commit()
        db.refresh(restore_record)
        return restore_record

    def cleanup_expired_backups(self, db: Session, actor: str) -> int:
        storage_config = db.execute(select(StorageConfig).limit(1)).scalar_one_or_none()
        retention_days = storage_config.retention_days if storage_config else self.settings.retention_days
        threshold = datetime.utcnow() - timedelta(days=retention_days)

        expired_stmt = select(BackupRecord).where(
            BackupRecord.finished_at.is_not(None),
            BackupRecord.finished_at < threshold,
        )
        expired_records = list(db.execute(expired_stmt).scalars())
        deleted_count = 0

        for record in expired_records:
            if record.file_path and os.path.exists(record.file_path):
                os.remove(record.file_path)
            db.delete(record)
            deleted_count += 1

        add_audit_log(
            db,
            actor=actor,
            action="清理过期备份",
            target_type="backup_record",
            target_id="batch",
            detail=f"删除数量={deleted_count}",
        )
        db.commit()
        return deleted_count

    def merge_recent_incrementals(self, db: Session, actor: str, limit: int = 3) -> BackupRecord | None:
        stmt = (
            select(BackupRecord)
            .where(
                BackupRecord.backup_type == BackupTypeEnum.INCREMENTAL,
                BackupRecord.status == BackupStatusEnum.SUCCESS,
            )
            .order_by(BackupRecord.finished_at.desc())
            .limit(limit)
        )
        records = list(db.execute(stmt).scalars())
        if len(records) < 2:
            return None

        merged_map: dict[int, dict] = {}
        for record in reversed(records):
            if not record.file_path:
                continue
            payload = self._load_payload(record.file_path)
            for row in payload.get("rows", []):
                merged_map[row["id"]] = row

        merged_payload = {
            "backup_type": BackupTypeEnum.INCREMENTAL.value,
            "strategy": "merge",
            "generated_at": datetime.utcnow().isoformat(),
            "snapshot_time": datetime.utcnow().isoformat(),
            "row_count": len(merged_map),
            "rows": list(merged_map.values()),
            "merged_from": [record.id for record in records],
        }

        file_path, file_size, checksum = self._save_payload(merged_payload, BackupTypeEnum.INCREMENTAL)
        merged_record = BackupRecord(
            task_id=None,
            backup_type=BackupTypeEnum.INCREMENTAL,
            status=BackupStatusEnum.SUCCESS,
            verify_status=VerifyStatusEnum.PENDING,
            started_at=datetime.utcnow(),
            finished_at=datetime.utcnow(),
            file_path=file_path,
            file_size=file_size,
            checksum=checksum,
            row_count=len(merged_map),
            metadata_json={"strategy": "merge", "merged_from": [record.id for record in records]},
        )
        db.add(merged_record)
        add_audit_log(
            db,
            actor=actor,
            action="合并增量备份",
            target_type="backup_record",
            target_id="batch",
            detail=f"来源={','.join([str(item.id) for item in records])}",
        )
        db.commit()
        db.refresh(merged_record)
        return merged_record


backup_service = BackupService()
