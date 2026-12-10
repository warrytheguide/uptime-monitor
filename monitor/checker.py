"""Performs one HTTP check."""

import time
from dataclasses import dataclass

import requests

from .targets import InvalidTarget, validate_url


@dataclass(frozen=True)
class CheckResult:
    ok: bool
    status_code: int | None
    latency_ms: int
    error: str | None


def check(url: str, timeout: float, allow_private: bool) -> CheckResult:
    started = time.monotonic()

    def result(ok, code=None, error=None):
        return CheckResult(ok, code, int((time.monotonic() - started) * 1000), error)

    try:
        # Validate again at check time: DNS may have changed since registration.
        validate_url(url, allow_private)
        # No redirects (they could point to an internal address), no body download.
        with requests.get(url, timeout=timeout, allow_redirects=False, stream=True) as resp:
            ok = resp.status_code < 400
            return result(ok, resp.status_code, None if ok else f"HTTP {resp.status_code}")
    except InvalidTarget as exc:
        return result(False, error=str(exc))
    except requests.RequestException as exc:
        return result(False, error=type(exc).__name__)
