from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "智能增量备份平台"
    api_prefix: str = "/api"

    mysql_user: str = "root"
    mysql_password: str = "root"
    mysql_host: str = "db"
    mysql_port: int = 3306
    mysql_db: str = "smart_backup"

    jwt_secret_key: str = "replace-with-strong-secret"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 720

    backup_root: str = "/app/data/backups"
    retention_days: int = 30

    scheduler_timezone: str = "Asia/Shanghai"
    frontend_origin: str = "http://localhost:3207"

    @property
    def database_url(self) -> str:
        return (
            f"mysql+pymysql://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_db}?charset=utf8mb4"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
