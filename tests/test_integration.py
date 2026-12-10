"""Runs against a real PostgreSQL (TEST_DATABASE_URL)."""

import dataclasses

import requests

from monitor import db, worker
from monitor.api import create_app
from monitor.checker import CheckResult

UP = CheckResult(True, 200, 5, None)
DOWN = CheckResult(False, 500, 5, "HTTP 500")
AUTH = {"X-API-Key": "test-key"}


def add_monitor(conn, interval=60):
    return conn.execute(
        "INSERT INTO monitors (name, url, interval_seconds) VALUES ('web', 'http://x', %s) "
        "RETURNING id",
        (interval,),
    ).fetchone()["id"]


def run_check(conn, settings, result):
    conn.execute("UPDATE monitors SET next_check_at = now()")
    return worker.record_result(conn, settings, worker.claim_monitor(conn, settings), result)


def count(conn, table, where="TRUE"):
    return conn.execute(f"SELECT count(*) AS n FROM {table} WHERE {where}").fetchone()["n"]


def test_migrations_are_idempotent(conn, settings):
    assert db.migrate(settings.database_url) == []


def test_api_create_read_delete(conn, settings):
    client = create_app(settings).test_client()
    assert client.get("/api/monitors").status_code == 401
    body = {"name": "web", "url": "http://example.com", "interval_seconds": 30}
    created = client.post("/api/monitors", json=body, headers=AUTH)
    assert created.status_code == 201
    url = f"/api/monitors/{created.json['id']}"
    detail = client.get(url, headers=AUTH).json
    assert detail["status"] == "unknown" and detail["last_24h"]["checks"] == 0
    assert b"web" in client.get("/").data
    assert client.delete(url, headers=AUTH).status_code == 204
    assert client.get(url, headers=AUTH).status_code == 404


def test_api_rejects_bad_input(conn, settings):
    client = create_app(settings).test_client()
    for body in (
        [],
        {"name": "", "url": "http://a"},
        {"name": "a", "url": "ftp://a"},
        {"name": "a", "url": "http://a", "interval_seconds": 1},
    ):
        assert client.post("/api/monitors", json=body, headers=AUTH).status_code == 400


def test_readiness_fails_without_database(settings):
    broken = dataclasses.replace(settings, database_url="postgresql://x@127.0.0.1:1/x")
    client = create_app(broken).test_client()
    assert client.get("/readyz").status_code == 503
    assert client.get("/healthz").status_code == 200


def test_incident_lifecycle(conn, settings):
    monitor_id = add_monitor(conn)
    assert run_check(conn, settings, DOWN) is None
    assert run_check(conn, settings, DOWN) == "down"
    assert run_check(conn, settings, DOWN) is None
    assert run_check(conn, settings, UP) == "up"
    assert count(conn, "incidents", "resolved_at IS NOT NULL") == 1
    assert count(conn, "notifications") == 2
    detail = create_app(settings).test_client().get(f"/api/monitors/{monitor_id}", headers=AUTH)
    assert detail.json["last_24h"]["uptime_percent"] == 25.0


def test_claimed_monitor_is_not_given_to_a_second_worker(conn, settings):
    add_monitor(conn)
    assert worker.claim_monitor(conn, settings) is not None
    with db.connect(settings.database_url) as other:
        assert worker.claim_monitor(other, settings) is None


def test_crashed_worker_lease_expires_and_stale_result_is_ignored(conn, settings):
    add_monitor(conn)
    stale = worker.claim_monitor(conn, settings)  # this worker "crashes" or stalls
    conn.execute("UPDATE monitors SET lease_until = now() - interval '1 second'")
    fresh = worker.claim_monitor(conn, settings)
    assert fresh["id"] == stale["id"]
    worker.record_result(conn, settings, stale, DOWN)
    assert count(conn, "checks") == 0
    worker.record_result(conn, settings, fresh, UP)
    assert count(conn, "checks") == 1


def failing_send(*_):
    raise requests.ConnectionError


def test_webhook_failure_is_retried_in_order(conn, settings):
    add_monitor(conn)
    for result in (DOWN, DOWN, UP):
        run_check(conn, settings, result)
    sent = []
    assert worker.deliver_one_notification(conn, settings, failing_send)
    # backoff: nothing is due, and "up" must not overtake "down"
    assert not worker.deliver_one_notification(conn, settings, failing_send)
    conn.execute("UPDATE notifications SET next_attempt_at = now()")
    while worker.deliver_one_notification(conn, settings, lambda u, p, t: sent.append(p)):
        pass
    assert [p["event"] for p in sent] == ["down", "up"]


def test_notification_gives_up_after_max_attempts(conn, settings):
    add_monitor(conn)
    run_check(conn, settings, DOWN)
    run_check(conn, settings, DOWN)
    for _ in range(settings.max_notify_attempts):
        conn.execute("UPDATE notifications SET next_attempt_at = now()")
        assert worker.deliver_one_notification(conn, settings, failing_send)
    assert count(conn, "notifications", "failed_at IS NOT NULL") == 1


def test_metrics_reflect_state(conn, settings):
    add_monitor(conn)
    run_check(conn, settings, DOWN)
    run_check(conn, settings, DOWN)  # opens incident + notification
    client = create_app(settings).test_client()
    text = client.get("/metrics").text
    assert 'uptime_monitor_monitors{status="down"} 1' in text
    assert 'uptime_monitor_checks_total{result="fail"} 2' in text
    assert 'uptime_monitor_notifications_total{state="pending"} 1' in text
    assert "uptime_monitor_open_incidents 1" in text
    assert text.count("# TYPE") == 6
    assert client.get("/metrics").status_code == 200


def test_metrics_lag_grows_when_worker_is_missing(conn, settings):
    add_monitor(conn)
    conn.execute("UPDATE monitors SET next_check_at = now() - interval '90 seconds'")
    text = create_app(settings).test_client().get("/metrics").text
    lag = float(
        next(
            line
            for line in text.splitlines()
            if line.startswith("uptime_monitor_check_lag_seconds ")
        ).split()[1]
    )
    assert 89 <= lag <= 95
