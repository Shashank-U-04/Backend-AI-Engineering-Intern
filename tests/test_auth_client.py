"""Stage 0: configuration and the Supabase client.

Nothing here reaches the network. The point of these tests is the
switched-off path - that a missing configuration is a feature rather than
a crash, and that the startup line tells the truth about it.
"""

import pytest

from app.auth import client as supabase_client
from app.config import (
    SUPABASE_KEY_VAR,
    SUPABASE_URL_VAR,
    auth_configured,
    supabase_key,
    supabase_url,
)


@pytest.fixture
def configured(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set both variables to plausible-looking fakes."""
    monkeypatch.setenv(SUPABASE_URL_VAR, "https://example.supabase.co")
    monkeypatch.setenv(SUPABASE_KEY_VAR, "anon-key")


def test_auth_is_off_when_neither_variable_is_set() -> None:
    assert supabase_url() is None
    assert supabase_key() is None
    assert auth_configured() is False


def test_auth_stays_off_when_only_the_url_is_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Half a configuration is not a configuration."""
    monkeypatch.setenv(SUPABASE_URL_VAR, "https://example.supabase.co")

    assert auth_configured() is False


def test_blank_and_whitespace_count_as_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    """`SUPABASE_URL=` in a .env means "off", not an empty-string URL."""
    monkeypatch.setenv(SUPABASE_URL_VAR, "   ")
    monkeypatch.setenv(SUPABASE_KEY_VAR, "")

    assert auth_configured() is False


def test_configured_when_both_are_present(configured: None) -> None:
    assert auth_configured() is True
    assert supabase_url() == "https://example.supabase.co"


def test_no_client_is_built_when_auth_is_switched_off() -> None:
    assert supabase_client.build_client() is None


def test_startup_line_says_auth_is_off_and_names_the_variables() -> None:
    report = supabase_client.describe()

    assert report.startswith("not connected to Supabase")
    assert SUPABASE_URL_VAR in report
    assert SUPABASE_KEY_VAR in report


def test_startup_line_reports_an_unreachable_project_instead_of_raising(
    configured: None,
) -> None:
    """A project that does not answer is a log line, not a failed boot."""
    report = supabase_client.describe()

    assert report.startswith("not connected to Supabase")
    assert "unreachable" in report


def test_startup_line_never_contains_the_key(configured: None) -> None:
    """The key is a credential. It has no business in a log."""
    assert "anon-key" not in supabase_client.describe()
