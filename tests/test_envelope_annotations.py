"""Regression guard for FastMCP's structured-output wrapping.

By default FastMCP gives a tool an `outputSchema`, and sends its result a
second time as `structuredContent`, whenever it can build a schema from the
return annotation. In mcp 1.30.0 that includes a plain `-> str`, wrapped as
`{"result": ...}`; only `-> Any` and no annotation escape it. The house
convention is flat JSON as text (see CLAUDE.md "Response envelope" section),
so `_TextFastMCP` in gsc_server.py turns structured output off for every tool.

This caught us out between v1.1.0 and v1.1.1: four tools still had
`-> Dict[str, Any]` after the F1 normalisation pass, and consumers saw
`{result: {ok, ...}}` instead of the flat `{ok, tool, ...}` that the
other 10+ tools emit. The existing 323 tests call tool functions
directly and bypass FastMCP, so they couldn't catch the drift.

The first test pins the result: no tool has an `outputSchema`, whatever its
annotation. `test_sdk_contract.py` checks the same over stdio. The second
keeps annotations simple (`Any`, `str`, or none), so that the convention
doesn't rest on `_TextFastMCP` alone.
"""
from __future__ import annotations

import inspect
from typing import Any

import gsc_server


# Return annotations allowed on @mcp.tool() functions. `str` is safe only
# because _TextFastMCP turns structured output off.
_SAFE_ANNOTATIONS = {Any, str, inspect.Signature.empty}


async def test_no_tool_has_an_output_schema():
    tools = await gsc_server.mcp.list_tools()
    assert len(tools) == 42
    assert [t.name for t in tools if t.outputSchema is not None] == []


async def test_new_str_and_dict_tools_stay_text_only():
    server = gsc_server._TextFastMCP("t")

    @server.tool()
    async def text() -> str:
        return "é"

    @server.tool()
    async def mapping() -> dict[str, str]:
        return {"a": "é"}

    assert [t.outputSchema for t in await server.list_tools()] == [None, None]
    assert [c.text for c in await server.call_tool("text", {})] == ["é"]
    assert [c.text for c in await server.call_tool("mapping", {})] == ['{"a": "\\u00e9"}']


def test_no_tool_uses_generic_return_annotation():
    tools = gsc_server.mcp._tool_manager.list_tools()
    assert tools, "no tools registered — test fixture broken"

    offenders: list[tuple[str, str]] = []
    for tool in tools:
        sig = inspect.signature(tool.fn)
        ann = sig.return_annotation
        if ann in _SAFE_ANNOTATIONS:
            continue
        offenders.append((tool.name, repr(ann)))

    assert not offenders, (
        "The following @mcp.tool() functions declare return annotations "
        "outside the house set. Change them to `-> Any` or remove the "
        "annotation. See CLAUDE.md 'FastMCP return-type gotcha'.\n\n"
        f"Offenders: {offenders}"
    )
