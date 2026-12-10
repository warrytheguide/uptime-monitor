"""Worker: runs due checks and delivers notifications.

Several workers can run in parallel. Work is claimed with FOR UPDATE SKIP LOCKED
and a time-limited lease, so work held by a crashed worker is picked up again.
"""

import logging
import signal
import threading
import uuid

import requests

from . import db
from .checker import check
from .config import Settings, load_settings
from .logs import setup_logging
from .state import next_state

log = logging.getLogger("worker")


def claim_monitor(conn, settings: Settings):
    token = uuid.uuid4().hex
    return conn.execute(
        """
        UPDATE monitors SET lease_token = %s,
               lease_until = now() + make_interval(secs => %s)
        WHERE id = (
            SELECT id FROM monitors
            WHERE next_check_at <= now() AND (lease_until IS NULL OR lease_until < now())
            ORDER BY next_check_at
            FOR UPDATE SKIP LOCKED
            LIMIT 1)
        RETURNING id, url, lease_token
        """,
        (token, settings.lease_seconds),
    ).fetchone()


def record_result(conn, settings: Settings, job, result) -> str | None:
    """Stores a result. Returns the incident event, if any."""
    with conn.transaction():
        monitor = conn.execute(
            "SELECT status, failures FROM monitors WHERE id = %s AND lease_token = %s FOR UPDATE",
            (job["id"], job["lease_token"]),
        ).fetchone()
        if monitor is None:  # deleted, or the lease was taken over
            return None
        t = next_state(
            monitor["status"], monitor["failures"], result.ok, settings.failure_threshold
        )
        conn.execute(
            "INSERT INTO checks (monitor_id, ok, status_code, latency_ms, error) "
            "VALUES (%s, %s, %s, %s, %s)",
            (job["id"], result.ok, result.status_code, result.latency_ms, result.error),
        )
        conn.execute(
            "UPDATE monitors SET status = %s, failures = %s, lease_token = NULL, "
            "lease_until = NULL, next_check_at = now() + make_interval(secs => interval_seconds) "
            "WHERE id = %s",
            (t.status, t.failures, job["id"]),
        )
        if t.event is None:
            return None
        if t.event == "down":
            incident = conn.execute(
                "INSERT INTO incidents (monitor_id, reason) VALUES (%s, %s) RETURNING id",
                (job["id"], result.error),
            ).fetchone()
        else:
            incident = conn.execute(
                "UPDATE incidents SET resolved_at = now() "
                "WHERE monitor_id = %s AND resolved_at IS NULL RETURNING id",
                (job["id"],),
            ).fetchone()
        conn.execute(
            "INSERT INTO notifications (incident_id, event) VALUES (%s, %s)",
            (incident["id"], t.event),
        )
        return t.event


def run_one_check(conn, settings: Settings) -> bool:
    job = claim_monitor(conn, settings)
    if job is None:
        return False
    result = check(job["url"], settings.check_timeout, settings.allow_private_targets)
    event = record_result(conn, settings, job, result)
    log.info(
        "check done",
        extra={
            "fields": {
                "monitor_id": job["id"],
                "ok": result.ok,
                "latency_ms": result.latency_ms,
                "event": event,
            }
        },
    )
    return True


def send_webhook(url: str, payload: dict, timeout: float):
    requests.post(url, json=payload, timeout=timeout, allow_redirects=False).raise_for_status()


def deliver_one_notification(conn, settings: Settings, send=send_webhook) -> bool:
    """At-least-once delivery with exponential backoff."""
    if not settings.webhook_url:
        return False
    job = conn.execute(
        """
        UPDATE notifications SET attempts = attempts + 1,
               next_attempt_at = now() + make_interval(secs => %s)
        WHERE id = (
            SELECT n.id FROM notifications n
            WHERE n.sent_at IS NULL AND n.failed_at IS NULL AND n.next_attempt_at <= now()
              -- keep order: never send "up" before the "down" of the same incident
              AND NOT EXISTS (
                  SELECT 1 FROM notifications p
                  WHERE p.incident_id = n.incident_id AND p.id < n.id
                    AND p.sent_at IS NULL AND p.failed_at IS NULL)
            ORDER BY n.id
            FOR UPDATE SKIP LOCKED
            LIMIT 1)
        RETURNING id, incident_id, event, attempts
        """,
        (settings.lease_seconds,),
    ).fetchone()
    if job is None:
        return False
    info = conn.execute(
        "SELECT m.name, m.url, i.reason FROM incidents i "
        "JOIN monitors m ON m.id = i.monitor_id WHERE i.id = %s",
        (job["incident_id"],),
    ).fetchone()
    if info is None:  # monitor deleted meanwhile
        return True
    text = f"{info['name']} is {job['event'].upper()} ({info['url']})"
    # "content" makes the payload directly usable as a Discord webhook.
    payload = {"content": text, "event": job["event"], "incident_id": job["incident_id"]}
    try:
        send(settings.webhook_url, payload, settings.check_timeout)
    except requests.RequestException as exc:
        gave_up = job["attempts"] >= settings.max_notify_attempts
        delay = min(settings.notify_backoff_seconds * 2 ** (job["attempts"] - 1), 3600)
        conn.execute(
            "UPDATE notifications SET last_error = %s, "
            "next_attempt_at = now() + make_interval(secs => %s), "
            "failed_at = CASE WHEN %s THEN now() END WHERE id = %s",
            (type(exc).__name__, delay, gave_up, job["id"]),
        )
        log.warning(
            "notification failed",
            extra={
                "fields": {
                    "notification_id": job["id"],
                    "attempt": job["attempts"],
                    "gave_up": gave_up,
                }
            },
        )
    else:
        conn.execute("UPDATE notifications SET sent_at = now() WHERE id = %s", (job["id"],))
        log.info("notification sent", extra={"fields": {"notification_id": job["id"]}})
    return True


def main():
    setup_logging()
    settings = load_settings()
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    log.info("worker started", extra={"fields": {"version": settings.version}})
    while not stop.is_set():
        try:
            with db.connect(settings.database_url) as conn:
                while not stop.is_set():
                    checked = run_one_check(conn, settings)
                    notified = deliver_one_notification(conn, settings)
                    if not (checked or notified):
                        stop.wait(1)
        except Exception:  # e.g. database restart: log and reconnect
            log.exception("worker loop error")
            stop.wait(3)
    log.info("worker stopped")


if __name__ == "__main__":
    main()
