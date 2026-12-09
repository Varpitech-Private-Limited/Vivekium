"""Secrets reach the functions from Parameter Store, never from Terraform.

`core/config._load_parameters` copies every SecureString under PARAMETER_PATH
into the process environment before `Settings` reads it (rebuild task 3.2).
Stubbed with botocore's Stubber: the decision under test is the mapping from
parameter name to variable and who wins a clash, not AWS itself.
"""
from __future__ import annotations

import boto3
import pytest
from botocore.stub import Stubber

from app.core import config


@pytest.fixture()
def ssm(monkeypatch: pytest.MonkeyPatch):
    client = boto3.client("ssm", region_name="ap-south-1")
    monkeypatch.setattr(boto3, "client", lambda *_a, **_k: client)
    with Stubber(client) as stubber:
        yield stubber
        stubber.assert_no_pending_responses()


def _page(*pairs: tuple[str, str]) -> dict:
    return {
        "Parameters": [
            {"Name": name, "Value": value, "Type": "SecureString"} for name, value in pairs
        ]
    }


def test_no_path_reads_nothing(monkeypatch: pytest.MonkeyPatch, ssm) -> None:
    monkeypatch.delenv("PARAMETER_PATH", raising=False)
    config._load_parameters()  # the stub would raise on any call


def test_each_parameter_lands_under_its_last_segment(
    monkeypatch: pytest.MonkeyPatch, ssm
) -> None:
    monkeypatch.setenv("PARAMETER_PATH", "/vivekium/production/")
    monkeypatch.delenv("LOADER_TEST_A", raising=False)
    monkeypatch.delenv("LOADER_TEST_B", raising=False)
    expected = {"Path": "/vivekium/production/", "WithDecryption": True, "Recursive": False}
    ssm.add_response(
        "get_parameters_by_path",
        {**_page(("/vivekium/production/LOADER_TEST_A", "a")), "NextToken": "t"},
        expected,
    )
    ssm.add_response(
        "get_parameters_by_path",
        _page(("/vivekium/production/LOADER_TEST_B", "b")),
        {**expected, "NextToken": "t"},
    )
    config._load_parameters()
    import os

    assert os.environ["LOADER_TEST_A"] == "a"
    assert os.environ["LOADER_TEST_B"] == "b", "the second page was not read"


def test_a_variable_already_set_wins(monkeypatch: pytest.MonkeyPatch, ssm) -> None:
    monkeypatch.setenv("PARAMETER_PATH", "/vivekium/production/")
    monkeypatch.setenv("LOADER_TEST_A", "from-environment")
    ssm.add_response(
        "get_parameters_by_path", _page(("/vivekium/production/LOADER_TEST_A", "from-store"))
    )
    config._load_parameters()
    import os

    assert os.environ["LOADER_TEST_A"] == "from-environment"


def test_a_failed_read_stops_the_boot(monkeypatch: pytest.MonkeyPatch, ssm) -> None:
    """A function that cannot read its secrets must not start on defaults."""
    monkeypatch.setenv("PARAMETER_PATH", "/vivekium/production/")
    ssm.add_client_error("get_parameters_by_path", "AccessDeniedException")
    with pytest.raises(Exception, match="AccessDenied"):
        config._load_parameters()
