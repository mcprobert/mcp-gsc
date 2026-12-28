"""What a client sees over stdio, pinned (platform STANDARDS §11.2).

* ``fixtures/tools_list.json``: the current ``tools/list``.
* ``fixtures/mcp_1_3_0_results.json``: results of the v1.9.0 tools recorded on
  mcp 1.3.0, before the move to 1.30.0. The SDK must not change them.

See ``stdio_harness.py`` for the cases and for how to refresh ``tools_list``.
"""
from __future__ import annotations

import inspect
import json
import re
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import pytest

from tests.stdio_harness import CASES, StdioClient

FIXTURES = Path(__file__).parent / "fixtures"
RECORDED = json.loads((FIXTURES / "mcp_1_3_0_results.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    client = StdioClient(tmp_path_factory.mktemp("state"))
    yield client
    client.close()


def _without_pydantic_version(result: dict) -> str:
    # Pydantic's validation errors end with a link that holds its own version.
    return re.sub(r"(errors\.pydantic\.dev/)\d+\.\d+/", r"\1X/", json.dumps(result, ensure_ascii=False))


def test_tools_list_matches_the_stored_contract(client):
    def normalise(tools):  # Python 3.13 strips docstring indentation; older ones don't.
        return [{**t, "description": inspect.cleandoc(t["description"])} for t in tools]

    stored = json.loads((FIXTURES / "tools_list.json").read_text(encoding="utf-8"))
    tools = client.tools()
    assert [t["name"] for t in tools] == [t["name"] for t in stored]
    assert len(tools) == 42
    for tool, expected in zip(normalise(tools), normalise(stored)):
        assert tool == expected


def test_every_case_was_recorded():
    assert set(RECORDED) == set(CASES)


@pytest.mark.parametrize("case", CASES)
def test_result_is_identical_to_mcp_1_3_0(client, case):
    result = client.call(*CASES[case])
    assert _without_pydantic_version(result) == _without_pydantic_version(RECORDED[case])


def test_no_output_schema_and_no_structured_content(client):
    for tool in client.tools():
        assert "outputSchema" not in tool, tool["name"]
    for case, call in CASES.items():
        assert set(client.call(*call)["result"]) == {"content", "isError"}, case


def test_handshake_reports_the_server_version(client):
    try:
        expected = version("mcp-gsc")
    except PackageNotFoundError:
        pytest.skip("mcp-gsc is not installed in this environment")
    info = client.handshake["result"]["serverInfo"]
    assert info == {"name": "gsc-server", "version": expected}
    assert expected != version("mcp")
