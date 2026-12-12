import json
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import psycopg
import pytest

from tests import ci_postgres_target as target, final_postgres as shared


@pytest.fixture
def hosted(monkeypatch):
    for key, value in {
        "RUNNER_ENVIRONMENT": "github-hosted", "RUNNER_OS": "Linux", "GITHUB_ACTIONS": "true",
        "CI": "true", "GITHUB_JOB": "postgres", "GITHUB_RUN_ID": "12", "GITHUB_RUN_ATTEMPT": "1",
        "DRYLEAF_PG_TARGET": "ci", "DRYLEAF_SERVICE_ID": "a" * 64, "DRYLEAF_SERVICE_PORT": "34567",
        "DRYLEAF_SERVICE_NETWORK": "job_network", "DRYLEAF_CI_SYSTEM": "123",
        "DRYLEAF_CI_ADMIN": "synthetic", "DRYLEAF_CI_APP": "synthetic",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(target.sys, "platform", "linux")
    target.approved_service.cache_clear()
    yield
    target.approved_service.cache_clear()


def test_unknown_target(monkeypatch):
    monkeypatch.setenv("DRYLEAF_PG_TARGET", "other")
    with pytest.raises(RuntimeError, match="Unsupported"):
        shared.cluster_identifier()


@pytest.mark.parametrize("key,value", [
    ("RUNNER_ENVIRONMENT", "self-hosted"), ("GITHUB_ACTIONS", "false"), ("RUNNER_OS", "Windows"),
    ("GITHUB_JOB", "frontend"), ("DRYLEAF_PG_TARGET", "docker"), ("PGSERVICE", "other"),
])
def test_runner_and_inherited_settings(hosted, monkeypatch, key, value):
    monkeypatch.setenv(key, value)
    with pytest.raises(RuntimeError):
        target.connect()


@pytest.mark.parametrize("params", [
    {"database": "dryleaf_development"}, {"role": "postgres"}, {"schema": "integration_wrong"},
])
def test_target_rejected_before_inspection(hosted, params):
    with pytest.raises(RuntimeError):
        target.connect(**params)


@pytest.fixture
def inspected(hosted, monkeypatch):
    container = {
        "Id": "a" * 64, "Image": "image-id",
        "Config": {"Labels": {"dryleaf.ci.job": "12-1-postgres"}, "Image": target.IMAGE},
        "State": {"Running": True, "Health": {"Status": "healthy"}},
        "HostConfig": {"Privileged": False}, "Mounts": [],
        "NetworkSettings": {"Ports": {"5432/tcp": [{"HostIp": target.HOST, "HostPort": "34567"}]},
                            "Networks": {"job_network": {"IPAddress": "172.19.0.2"}}},
    }
    image = {"RepoDigests": ["postgres@" + target.IMAGE_DIGEST]}
    def docker(*args):
        if args[:2] == ("container", "inspect"):
            return json.dumps([container])
        if args[:2] == ("image", "inspect"):
            return json.dumps([image])
        if "stat" in args:
            return "tmpfs"
        assert "pg_controldata" in args
        return "Database system identifier:  123"

    monkeypatch.setattr(target, "docker", docker)
    return container


@pytest.mark.parametrize("field", ["id", "label", "health", "port", "host", "mount", "system"])
def test_inspection_blocks_wrong_service(inspected, monkeypatch, field):
    if field == "id":
        inspected["Id"] = "b" * 64
    elif field == "label":
        inspected["Config"]["Labels"]["dryleaf.ci.job"] = "another-job"
    elif field == "health":
        inspected["State"]["Health"]["Status"] = "starting"
    elif field in {"host", "port"}:
        mapping = inspected["NetworkSettings"]["Ports"]["5432/tcp"][0]
        mapping["HostIp" if field == "host" else "HostPort"] = "0"
    elif field == "mount":
        inspected["Mounts"].append({"Type": "bind"})
    else:
        monkeypatch.setenv("DRYLEAF_CI_SYSTEM", "456")
    with pytest.raises(RuntimeError):
        target.approved_service()


def session(role, system):
    conn = MagicMock()
    conn.__enter__.return_value = conn
    conn.info = SimpleNamespace(host=target.HOST, hostaddr=target.HOST, port=34567,
                                dbname=target.DATABASE, user=role)
    conn.execute.return_value.fetchone.return_value = (
        target.DATABASE, role, "172.19.0.2", 5432, target.DATA_DIRECTORY, target.VERSION, system,
    )
    return conn


@pytest.mark.parametrize("field", ["host", "hostaddr", "port", "dbname", "user"])
def test_client_mismatch_closes_connection(inspected, monkeypatch, field):
    conn = session(target.APP_ROLE, "123")
    setattr(conn.info, field, "unexpected")
    monkeypatch.setattr(target.psycopg, "connect", Mock(return_value=conn))
    with pytest.raises(RuntimeError, match="client identity"):
        target.connect()
    conn.close.assert_called_once()
    conn.execute.assert_not_called()


def test_changed_cluster_blocks_cleanup(inspected, monkeypatch):
    creation = session(target.ADMIN_ROLE, "123")
    replacement = session(target.ADMIN_ROLE, "456")
    monkeypatch.setattr(target.psycopg, "connect", Mock(side_effect=[creation, replacement]))
    with pytest.raises(RuntimeError, match="server identity"):
        with shared.isolated_schema() as schema:
            assert schema.startswith("integration_")
    assert creation.execute.call_count == 2
    replacement.execute.assert_called_once()
    assert replacement.execute.call_args.args[0].startswith("SELECT ")
    replacement.close.assert_called_once()


def test_invalid_password_is_final(inspected, monkeypatch):
    driver = Mock(side_effect=psycopg.errors.InvalidPassword("rejected"))
    monkeypatch.setattr(target.psycopg, "connect", driver)
    with pytest.raises(psycopg.errors.InvalidPassword):
        target.connect(password="wrong")
    driver.assert_called_once()
