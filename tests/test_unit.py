import threading
from http.server import ThreadingHTTPServer

import pytest

from monitor.checker import check
from monitor.state import next_state
from monitor.targets import InvalidTarget, validate_url
from tools import demo_target


def fake_resolve(ip):
    return lambda *a, **kw: [(None, None, None, "", (ip, 80))]


@pytest.mark.parametrize("ip", ["127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254", "::1"])
def test_private_addresses_are_rejected(ip):
    with pytest.raises(InvalidTarget):
        validate_url("http://example.test", resolve=fake_resolve(ip))


@pytest.mark.parametrize(
    "url", ["ftp://example.com", "file:///etc/passwd", "http://", "http://u:p@host", None]
)
def test_malformed_urls_are_rejected(url):
    with pytest.raises(InvalidTarget):
        validate_url(url, allow_private=True)


def test_public_address_is_accepted():
    url = "https://example.test/health"
    assert validate_url(url, resolve=fake_resolve("93.184.215.14")) == url


def test_incident_opens_only_at_threshold_and_only_once():
    first = next_state("up", 0, False, 3)
    second = next_state(first.status, first.failures, False, 3)
    third = next_state(second.status, second.failures, False, 3)
    fourth = next_state(third.status, third.failures, False, 3)
    assert [t.event for t in (first, second, third, fourth)] == [None, None, "down", None]


def test_recovery_resolves_and_single_failure_does_not_flap():
    assert next_state("down", 5, True, 3).event == "up"
    assert next_state("up", 1, True, 3).event is None
    assert next_state("unknown", 0, True, 3).event is None


@pytest.fixture
def target():
    demo_target.broken.update(site=False, webhook=False)
    server = ThreadingHTTPServer(("127.0.0.1", 0), demo_target.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def test_check_healthy_and_broken_target(target):
    assert check(f"{target}/health", 2, allow_private=True).ok
    demo_target.broken["site"] = True
    result = check(f"{target}/health", 2, allow_private=True)
    assert (result.ok, result.status_code) == (False, 500)


def test_check_connection_error():
    result = check("http://127.0.0.1:1", 1, allow_private=True)
    assert not result.ok and result.error == "ConnectionError"


def test_check_blocks_private_target(target):
    assert not check(f"{target}/health", 1, allow_private=False).ok
