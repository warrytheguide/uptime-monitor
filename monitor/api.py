import hmac
import logging
from datetime import datetime

from flask import Flask, Response, jsonify, render_template, request
from flask.json.provider import DefaultJSONProvider

from . import db
from .config import Settings, load_settings
from .logs import setup_logging
from .targets import InvalidTarget, validate_url

MONITOR_COLUMNS = "id, name, url, interval_seconds, status, created_at"


class IsoJSONProvider(DefaultJSONProvider):
    @staticmethod
    def default(o):
        return o.isoformat() if isinstance(o, datetime) else DefaultJSONProvider.default(o)


def render_metrics(query, version: str) -> str:
    lines = []

    def gauge(name, help_text, samples, kind="gauge"):
        lines.append(f"# HELP {name} {help_text}")
        lines.append(f"# TYPE {name} {kind}")
        for labels, value in samples:
            label_text = (
                "{" + ",".join(f'{k}="{v}"' for k, v in labels.items()) + "}" if labels else ""
            )
            lines.append(f"{name}{label_text} {value}")

    by_status = {
        r["status"]: r["n"]
        for r in query("SELECT status, count(*) AS n FROM monitors GROUP BY status")
    }
    gauge(
        "uptime_monitor_monitors",
        "Monitors by current status.",
        [({"status": s}, by_status.get(s, 0)) for s in ("up", "down", "unknown")],
    )

    row = query(
        "SELECT count(*) FILTER (WHERE ok) AS ok, count(*) FILTER (WHERE NOT ok) AS fail "
        "FROM checks",
        one=True,
    )
    gauge(
        "uptime_monitor_checks_total",
        "Checks performed, by result.",
        [({"result": "ok"}, row["ok"]), ({"result": "fail"}, row["fail"])],
        "counter",
    )

    row = query(
        "SELECT coalesce(max(extract(epoch FROM now() - next_check_at)), 0)::float8 AS lag "
        "FROM monitors WHERE (lease_until IS NULL OR lease_until < now())",
        one=True,
    )
    gauge(
        "uptime_monitor_check_lag_seconds",
        "How late the most overdue monitor is (0 when nothing is overdue).",
        [({}, round(max(row["lag"], 0), 1))],
    )

    row = query(
        "SELECT count(*) FILTER (WHERE sent_at IS NULL AND failed_at IS NULL) AS pending, "
        "count(*) FILTER (WHERE sent_at IS NOT NULL) AS sent, "
        "count(*) FILTER (WHERE failed_at IS NOT NULL) AS failed FROM notifications",
        one=True,
    )
    gauge(
        "uptime_monitor_notifications_total",
        "Notifications by delivery state.",
        [({"state": k}, row[k]) for k in ("pending", "sent", "failed")],
    )

    row = query("SELECT count(*) AS n FROM incidents WHERE resolved_at IS NULL", one=True)
    gauge("uptime_monitor_open_incidents", "Currently open incidents.", [({}, row["n"])])
    gauge("uptime_monitor_build_info", "Application version.", [({"version": version}, 1)])
    return "\n".join(lines) + "\n"


def create_app(settings: Settings | None = None) -> Flask:
    settings = settings or load_settings()
    if not settings.api_key:
        raise RuntimeError("API_KEY must be set")
    app = Flask(__name__)
    app.json = IsoJSONProvider(app)
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
    log = logging.getLogger("api")

    def query(sql, params=(), one=False):
        with db.connect(settings.database_url) as conn:
            cur = conn.execute(sql, params)
            return cur.fetchone() if one else cur.fetchall()

    def error(message, code):
        return jsonify(error=message), code

    @app.before_request
    def require_api_key():
        if request.path.startswith("/api/"):
            given = request.headers.get("X-API-Key", "")
            if not hmac.compare_digest(given.encode(), settings.api_key.encode()):
                return error("missing or invalid API key", 401)

    @app.get("/healthz")
    def healthz():
        return jsonify(status="ok", version=settings.version)

    @app.get("/readyz")
    def readyz():
        try:
            query("SELECT 1 FROM monitors LIMIT 1")
        except Exception:
            log.exception("readiness check failed")
            return error("database unavailable", 503)
        return jsonify(status="ready")

    @app.get("/metrics")
    def metrics():
        # Computed from the database, so it is correct with several gunicorn processes
        # and several replicas (no per-process counters). Not exposed outside the cluster.
        try:
            text = render_metrics(query, settings.version)
        except Exception:
            log.exception("metrics failed")
            return error("database unavailable", 503)
        return Response(text, mimetype="text/plain; version=0.0.4")

    @app.get("/")
    def status_page():
        monitors = query("SELECT name, status FROM monitors ORDER BY name")
        return render_template("status.html", monitors=monitors, version=settings.version)

    @app.post("/api/monitors")
    def create_monitor():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return error("JSON object expected", 400)
        name = body.get("name")
        interval = body.get("interval_seconds", 60)
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
            return error("name must be 1-100 characters", 400)
        if type(interval) is not int or not 5 <= interval <= 86400:
            return error("interval_seconds must be an integer between 5 and 86400", 400)
        try:
            url = validate_url(body.get("url"), settings.allow_private_targets)
        except InvalidTarget as exc:
            return error(str(exc), 400)
        row = query(
            "INSERT INTO monitors (name, url, interval_seconds) VALUES (%s, %s, %s) "
            f"RETURNING {MONITOR_COLUMNS}",
            (name.strip(), url, interval),
            one=True,
        )
        return jsonify(row), 201

    @app.get("/api/monitors")
    def list_monitors():
        return jsonify(query(f"SELECT {MONITOR_COLUMNS} FROM monitors ORDER BY id"))

    @app.get("/api/monitors/<int:monitor_id>")
    def get_monitor(monitor_id):
        row = query(
            f"SELECT {MONITOR_COLUMNS} FROM monitors WHERE id = %s", (monitor_id,), one=True
        )
        if row is None:
            return error("not found", 404)
        row["last_24h"] = query(
            "SELECT count(*) AS checks, "
            "round(100.0 * count(*) FILTER (WHERE ok) / nullif(count(*), 0), 2)::float8 "
            "AS uptime_percent, round(avg(latency_ms))::int AS avg_latency_ms "
            "FROM checks WHERE monitor_id = %s AND checked_at > now() - interval '24 hours'",
            (monitor_id,),
            one=True,
        )
        row["recent_checks"] = query(
            "SELECT ok, status_code, latency_ms, error, checked_at FROM checks "
            "WHERE monitor_id = %s ORDER BY id DESC LIMIT 20",
            (monitor_id,),
        )
        row["incidents"] = query(
            "SELECT id, reason, opened_at, resolved_at FROM incidents "
            "WHERE monitor_id = %s ORDER BY id DESC LIMIT 20",
            (monitor_id,),
        )
        return jsonify(row)

    @app.delete("/api/monitors/<int:monitor_id>")
    def delete_monitor(monitor_id):
        row = query("DELETE FROM monitors WHERE id = %s RETURNING id", (monitor_id,), one=True)
        return ("", 204) if row else error("not found", 404)

    return app


def create_production_app() -> Flask:
    setup_logging()
    return create_app()
