from types import SimpleNamespace
from unittest.mock import Mock

import psycopg
import pytest

from tests import docker_postgres_target as target


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"host": "127.0.0.2"}, "host or port"),
        ({"port": 5432}, "host or port"),
        (
            {"database": target.DEVELOPMENT_DATABASE, "role": target.APP_ROLE},
            "outside the approved",
        ),
        (
            {
                "database": target.DEVELOPMENT_DATABASE,
                "role": target.DEVELOPMENT_ROLE,
            },
            "outside the approved",
        ),
        ({"database": "postgres", "role": "postgres"}, "outside the approved"),
        ({"schema": "public; DROP SCHEMA public"}, "unexpected PostgreSQL schema"),
    ],
)
def test_docker_connect_rejects_unapproved_connection_targets(kwargs, message):
    with pytest.raises(RuntimeError, match=message):
        target.connect(**kwargs)


def test_docker_connect_rejects_inherited_postgres_overrides(monkeypatch):
    driver = Mock()
    monkeypatch.setattr(target.psycopg, "connect", driver)
    monkeypatch.setenv("PGHOST", "unexpected")
    with pytest.raises(RuntimeError, match="inherited PG"):
        target.connect()
    driver.assert_not_called()


def test_docker_connect_does_not_fallback_after_bad_credentials(monkeypatch):
    monkeypatch.setattr(target, "approved_target", lambda: {"system_identifier": "123"})
    monkeypatch.setattr(
        target,
        "assert_compose_target",
        lambda **_kwargs: {"container_ip": "172.20.0.2"},
    )
    driver = Mock(side_effect=psycopg.errors.InvalidPassword("rejected"))
    monkeypatch.setattr(target.psycopg, "connect", driver)
    with pytest.raises(psycopg.errors.InvalidPassword):
        target.connect(password="incorrect")
    driver.assert_called_once()


def test_wrong_server_identity_is_rejected_before_connection_can_be_used(monkeypatch):
    monkeypatch.setattr(target, "approved_target", lambda: {"system_identifier": "approved"})
    monkeypatch.setattr(
        target,
        "credentials",
        lambda: {"application_password": "test-password"},
    )
    monkeypatch.setattr(
        target,
        "assert_compose_target",
        lambda **_kwargs: {"container_ip": "172.20.0.2"},
    )
    connection = Mock()
    connection.info = SimpleNamespace(
        host=target.HOST,
        hostaddr=target.HOST,
        port=target.PORT,
        dbname=target.DATABASE,
        user=target.APP_ROLE,
    )
    connection.execute.return_value.fetchone.return_value = (
        target.DATABASE,
        target.APP_ROLE,
        "172.20.0.2",
        target.SERVER_PORT,
        target.DATA_DIRECTORY,
        target.VERSION,
        "*",
        "different-system",
    )
    monkeypatch.setattr(target.psycopg, "connect", Mock(return_value=connection))
    with pytest.raises(RuntimeError, match="server identity"):
        target.connect()
    connection.close.assert_called_once()


def test_unintended_compose_container_is_rejected(monkeypatch):
    monkeypatch.setattr(
        target,
        "compose",
        lambda *_args, **_kwargs: SimpleNamespace(returncode=0, stdout="container-id\n"),
    )
    monkeypatch.setattr(
        target,
        "_docker_json",
        lambda *_args: [
            {
                "Id": "container-id",
                "Config": {
                    "Labels": {
                        "com.docker.compose.project": "unrelated",
                        "com.docker.compose.service": target.SERVICE,
                    },
                    "Image": target.IMAGE,
                },
                "HostConfig": {"Privileged": False},
            }
        ],
    )
    with pytest.raises(RuntimeError, match="not the approved Compose service"):
        target.assert_compose_target()
