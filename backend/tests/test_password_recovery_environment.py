"""Offline checks for the Stage 03 connection guards."""
from unittest.mock import MagicMock, patch

import pytest

from scripts import password_recovery as recovery


STATE = {"instance": "a" * 32, "ports": {"pg": 55433, "smtp": 1025, "mail": 8025}}
TEST_DB = "dryleaf_forgot_password_test"
TEST_USER = "dryleaf_recovery_test_app"


@pytest.mark.parametrize(
    "host, port, database, user, mode",
    [
        ("127.0.0.1", 55433, "dryleaf_db", TEST_USER, "test"),
        ("127.0.0.1", 55433, "dryleaf_db", "postgres", "maintenance"),
        ("127.0.0.1", 5432, TEST_DB, TEST_USER, "test"),
        ("127.0.0.1", 55434, TEST_DB, TEST_USER, "test"),
        ("127.0.0.2", 55433, TEST_DB, TEST_USER, "test"),
        ("127.0.0.1", 55433, "dryleaf_forgot_password_dev", TEST_USER, "test"),
        ("127.0.0.1", 55433, TEST_DB, "postgres", "test"),
        ("127.0.0.1", 55433, TEST_DB, TEST_USER, "unknown"),
    ],
)
def test_rejects_unsafe_targets_before_connecting(host, port, database, user, mode):
    with patch.object(recovery.psycopg, "connect") as connect:
        with pytest.raises(recovery.SetupError, match="Unsafe PostgreSQL connection target"):
            with recovery.connect_verified(host, port, database, user, "unused", mode, STATE, "unused"):
                pytest.fail("An unsafe target was opened")
        connect.assert_not_called()


def test_rejects_port_5432_even_if_configured():
    unsafe_state = dict(STATE, ports=dict(STATE["ports"], pg=5432))
    with patch.object(recovery.psycopg, "connect") as connect:
        with pytest.raises(recovery.SetupError, match="Unsafe recovery port"):
            with recovery.connect_verified(
                "127.0.0.1", 5432, TEST_DB, TEST_USER, "unused", "test", unsafe_state, "unused",
            ):
                pytest.fail("The existing host port was opened")
        connect.assert_not_called()


@pytest.mark.parametrize(
    "server",
    [
        (TEST_DB, TEST_USER, 170011, "b" * 32, 5432),
        (TEST_DB, TEST_USER, 160011, STATE["instance"], 5432),
        ("dryleaf_db", TEST_USER, 170011, STATE["instance"], 5432),
    ],
)
def test_wrong_server_identity_prevents_setup(server):
    connection = MagicMock()
    connection.execute.return_value.fetchone.return_value = server
    with patch.object(recovery.psycopg, "connect") as connect:
        connect.return_value = connection
        with pytest.raises(recovery.SetupError, match="identity differs"):
            with recovery.connect_verified(
                "127.0.0.1", 55433, TEST_DB, TEST_USER, "unused", "test", STATE, "unused",
            ):
                pytest.fail("A connection with the wrong identity reached setup")
        assert connection.execute.call_count == 1
        connection.close.assert_called_once()


def test_wrong_docker_system_identifier_prevents_admin_setup():
    connection = MagicMock()
    connection.execute.return_value.fetchone.side_effect = [
        ("postgres", "postgres", 170011, STATE["instance"], 5432), ("unexpected",),
    ]
    with patch.object(recovery.psycopg, "connect") as connect:
        connect.return_value = connection
        with pytest.raises(recovery.SetupError, match="system identifier differs"):
            with recovery.open_admin(STATE, "expected", "unused"):
                pytest.fail("An unverified admin connection reached setup")
        assert connection.execute.call_count == 2
        connection.close.assert_called_once()
