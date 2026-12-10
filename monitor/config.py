import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str
    api_key: str
    allow_private_targets: bool = False
    webhook_url: str = ""
    failure_threshold: int = 3
    check_timeout: float = 5.0
    lease_seconds: int = 60
    max_notify_attempts: int = 8
    notify_backoff_seconds: int = 5
    version: str = "dev"


def load_settings(env=os.environ) -> Settings:
    return Settings(
        database_url=env["DATABASE_URL"],
        api_key=env.get("API_KEY", ""),
        allow_private_targets=env.get("ALLOW_PRIVATE_TARGETS", "0") == "1",
        webhook_url=env.get("WEBHOOK_URL", ""),
        failure_threshold=int(env.get("FAILURE_THRESHOLD", "3")),
        check_timeout=float(env.get("CHECK_TIMEOUT", "5")),
        lease_seconds=int(env.get("LEASE_SECONDS", "60")),
        max_notify_attempts=int(env.get("MAX_NOTIFY_ATTEMPTS", "8")),
        notify_backoff_seconds=int(env.get("NOTIFY_BACKOFF_SECONDS", "5")),
        version=env.get("APP_VERSION", "dev"),
    )
