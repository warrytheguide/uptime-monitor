import os

import pytest

from monitor.config import Settings

DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "")


@pytest.fixture
def settings():
    return Settings(
        database_url=DATABASE_URL,
        api_key="test-key",
        allow_private_targets=True,
        webhook_url="http://webhook.invalid/hook",
        failure_threshold=2,
        max_notify_attempts=3,
        version="test",
    )


@pytest.fixture
def conn():
    if not DATABASE_URL:
        if os.environ.get("CI"):
            pytest.fail("TEST_DATABASE_URL is required in CI")
        pytest.skip("TEST_DATABASE_URL not set")
    from monitor import db

    db.migrate(DATABASE_URL)
    with db.connect(DATABASE_URL) as c:
        # Destructive: only ever point TEST_DATABASE_URL at a throwaway database.
        c.execute("TRUNCATE monitors, checks, incidents, notifications RESTART IDENTITY CASCADE")
        yield c
