export type Role = "admin" | "operator" | "viewer";
export type BackupType = "full" | "incremental";

export interface UserInfo {
  id: number;
  username: string;
  role: Role;
}

export interface DashboardSummary {
  total_tasks: number;
  enabled_tasks: number;
  total_backups: number;
  success_backups: number;
  failed_backups: number;
  data_rows: number;
}

export interface BackupTask {
  id: number;
  name: string;
  backup_type: BackupType;
  strategy: string;
  interval_minutes: number;
  priority: number;
  auto_verify: boolean;
  enabled: boolean;
  created_at: string;
}

export interface BackupRecord {
  id: number;
  task_id: number | null;
  backup_type: BackupType;
  status: "running" | "success" | "failed";
  verify_status: "pending" | "success" | "failed";
  started_at: string;
  finished_at: string | null;
  file_path: string | null;
  file_size: number;
  checksum: string | null;
  row_count: number;
  metadata_json: Record<string, unknown>;
  error_message: string | null;
}

export interface ManagedData {
  id: number;
  name: string;
  value: string;
  deleted: boolean;
  updated_at: string;
}

export interface AlertEvent {
  id: number;
  level: string;
  message: string;
  resolved: boolean;
  created_at: string;
}

export interface AuditLog {
  id: number;
  actor: string;
  action: string;
  target_type: string;
  target_id: string;
  detail: string;
  created_at: string;
}

export interface StorageConfig {
  id: number;
  provider: string;
  local_path: string;
  retention_days: number;
  compression_enabled: boolean;
  encryption_enabled: boolean;
}
