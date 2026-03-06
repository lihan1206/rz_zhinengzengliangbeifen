from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.models import BackupStatusEnum, BackupTypeEnum, RoleEnum, VerifyStatusEnum


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=6, max_length=64)


class UserResponse(BaseModel):
    id: int
    username: str
    role: RoleEnum

    model_config = {"from_attributes": True}


class BackupTaskCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    backup_type: BackupTypeEnum
    strategy: str = Field(default="timestamp", min_length=3, max_length=64)
    interval_minutes: int = Field(default=60, ge=5, le=1440)
    priority: int = Field(default=5, ge=1, le=10)
    auto_verify: bool = True
    enabled: bool = True


class BackupTaskUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    backup_type: BackupTypeEnum
    strategy: str = Field(default="timestamp", min_length=3, max_length=64)
    interval_minutes: int = Field(default=60, ge=5, le=1440)
    priority: int = Field(default=5, ge=1, le=10)
    auto_verify: bool = True
    enabled: bool = True


class BackupTaskResponse(BaseModel):
    id: int
    name: str
    backup_type: BackupTypeEnum
    strategy: str
    interval_minutes: int
    priority: int
    auto_verify: bool
    enabled: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class BackupRecordResponse(BaseModel):
    id: int
    task_id: int | None
    backup_type: BackupTypeEnum
    status: BackupStatusEnum
    verify_status: VerifyStatusEnum
    started_at: datetime
    finished_at: datetime | None
    file_path: str | None
    file_size: int
    checksum: str | None
    row_count: int
    metadata_json: dict
    error_message: str | None

    model_config = {"from_attributes": True}


class TriggerBackupRequest(BaseModel):
    task_id: int | None = None


class RestoreRequest(BaseModel):
    dry_run: bool = True
    target_database: str = Field(default="smart_backup", min_length=1, max_length=64)
    target_table: str = Field(default="managed_data", min_length=1, max_length=64)


class ManagedDataCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    value: str = Field(min_length=1, max_length=2000)


class ManagedDataResponse(BaseModel):
    id: int
    name: str
    value: str
    deleted: bool
    updated_at: datetime

    model_config = {"from_attributes": True}


class DashboardSummary(BaseModel):
    total_tasks: int
    enabled_tasks: int
    total_backups: int
    success_backups: int
    failed_backups: int
    data_rows: int


class AlertEventResponse(BaseModel):
    id: int
    level: str
    message: str
    resolved: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class StorageConfigUpdate(BaseModel):
    retention_days: int = Field(ge=1, le=365)
    compression_enabled: bool = True
    encryption_enabled: bool = False


class StorageConfigResponse(BaseModel):
    id: int
    provider: str
    local_path: str
    retention_days: int
    compression_enabled: bool
    encryption_enabled: bool

    model_config = {"from_attributes": True}


class AuditLogResponse(BaseModel):
    id: int
    actor: str
    action: str
    target_type: str
    target_id: str
    detail: str
    created_at: datetime

    model_config = {"from_attributes": True}
