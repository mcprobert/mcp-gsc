"""Run the real server over stdio against a fake Google, and talk raw JSON-RPC.

``python tests/stdio_harness.py serve`` is the server process: gsc_server with
Google faked, plus a few ``probe_*`` tools for result shapes that need one.
``StdioClient`` starts it and returns each JSON-RPC result exactly as sent, so
nothing an MCP client library adds or drops can hide a difference.

After an intended change to a tool's name, description or parameters, refresh
the stored copy with::

    python tests/stdio_harness.py contract > tests/fixtures/tools_list.json
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SITE = "sc-domain:example.com"
DENIED = "https://denied.example.com/"
SITEMAP = "https://example.com/sitemap.xml"

# case name -> (tool, arguments)
CASES = {
    "dict_rows": ("gsc_query", {
        "site_url": SITE, "start_date": "2026-09-01", "end_date": "2026-09-25",
        "include_totals": False}),
    "markdown": ("gsc_query", {
        "site_url": SITE, "start_date": "2026-09-01", "end_date": "2026-09-25",
        "include_totals": False, "response_format": "markdown"}),
    "csv": ("gsc_query", {
        "site_url": SITE, "start_date": "2026-09-01", "end_date": "2026-09-25",
        "include_totals": False, "response_format": "csv"}),
    "dict_properties": ("gsc_list_properties", {"response_format": "json"}),
    "text_from_str_tool": ("gsc_get_sitemap_details", {"site_url": SITE, "sitemap_url": SITEMAP}),
    "long_text_from_str_tool": ("gsc_get_creator_info", {}),
    "error_envelope_dict": ("gsc_query", {
        "site_url": DENIED, "start_date": "2026-09-01", "end_date": "2026-09-25",
        "account_alias": "client-a"}),
    "error_envelope_text": ("gsc_submit_sitemap", {
        "site_url": DENIED, "sitemap_url": SITEMAP, "account_alias": "client-a"}),
    "error_envelope_refusal": ("gsc_remove_account", {"alias": "client-a"}),
    "error_envelope_deprecated": ("gsc_switch_account", {"alias": "client-a"}),
    "probe_list": ("probe_list", {}),
    "probe_json_text": ("probe_json_text", {}),
    "probe_odd_dict": ("probe_odd_dict", {}),
    "probe_unserialisable": ("probe_unserialisable", {}),
    "probe_none": ("probe_none", {}),
    "raises": ("probe_raises", {}),
    "missing_argument": ("gsc_whoami", {}),
    "wrong_type_number": ("gsc_query", {
        "site_url": SITE, "start_date": "2026-09-01", "end_date": "2026-09-25", "row_limit": "many"}),
    "wrong_type_list": ("gsc_recrawl_worklist", {"site_url": SITE, "items": 5}),
    "unknown_argument": ("gsc_switch_account", {"alias": "client-a", "nonsense": 1}),
    "unknown_tool": ("gsc_no_such_tool", {}),
}


def serve() -> None:
    from unittest.mock import MagicMock

    import httplib2
    from googleapiclient.errors import HttpError

    sys.path.insert(0, str(ROOT))
    import gsc_server as g

    def denied():
        return HttpError(httplib2.Response({"status": 403}), json.dumps(
            {"error": {"message": "Accès refusé"}}).encode())

    def query(siteUrl, body):
        call = MagicMock()
        call.execute.return_value = {"rows": [
            {"keys": ["café près de moi"], "clicks": 12, "impressions": 340, "ctr": 0.0353, "position": 4.25},
            {"keys": ["日本語 SEO 🚀"], "clicks": 3, "impressions": 90, "ctr": 0.0333, "position": 11.0},
        ], "responseAggregationType": "byProperty"}
        if siteUrl == DENIED:
            call.execute.side_effect = denied()
        return call

    service = MagicMock()
    service.sites().list().execute.return_value = {"siteEntry": [
        {"siteUrl": SITE, "permissionLevel": "siteOwner"},
        {"siteUrl": DENIED, "permissionLevel": "siteFullUser"},
    ]}
    service.searchanalytics().query.side_effect = query
    service.sitemaps().get().execute.return_value = {
        "path": SITEMAP, "lastSubmitted": "2026-04-17T10:00:00Z", "isPending": False,
        "errors": "0", "warnings": "2", "contents": [{"type": "web", "submitted": "10", "indexed": "9"}],
    }
    service.sitemaps().submit().execute.side_effect = denied()

    async def latest_final(ctx, search_type=None):
        return {"date": "2026-09-25", "source": "metadata", "warning": None}

    g._build_service_noninteractive = lambda alias: (service, None)
    g._clone_service = lambda service: service
    g._today_pt = lambda: date(2026, 9, 28)
    g._latest_final_date = latest_final
    g._migration_checked = True
    g._SERVER_VERSION = "test"  # shown in meta; the handshake keeps the real one
    Path(g.ACCOUNTS_DIR).mkdir()
    Path(g.ACCOUNTS_MANIFEST).write_text(json.dumps({"accounts": {
        "client-a": {"alias": "client-a", "token_file": "accounts/client-a/token.json"}}}))

    @g.mcp.tool()
    async def probe_list() -> Any:
        return ["naïve", {"a": 1, "b": "é"}, [{"c": [1, 2]}, "x"], None, 3]

    @g.mcp.tool()
    async def probe_json_text() -> str:
        return json.dumps({"q": "café"}, ensure_ascii=False, indent=2)

    @g.mcp.tool()
    async def probe_odd_dict() -> Any:
        return {"when": datetime(2026, 9, 1, 12, tzinfo=timezone.utc), "day": date(2026, 9, 1), 7: "int key",
                "tuple": (1, 2.0), "tiny": 1e-07, "big": 1e22, "none": None, "yes": True, "nan": float("nan"),
                "bytes": b"abc", "path": Path("/a/b"), "slash": "a/b", "ctl": "tab\t\u2028"}

    @g.mcp.tool()
    async def probe_unserialisable() -> Any:
        class Odd:
            def __repr__(self):
                return "<odd é>"
        return {"odd": Odd()}

    @g.mcp.tool()
    async def probe_none() -> Any:
        return None

    @g.mcp.tool()
    async def probe_raises() -> Any:
        raise ValueError("naïve failure: {'a': 1}")

    g.main()


class StdioClient:
    def __init__(self, state_dir, script=__file__):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GSC_")}
        env.update(GSC_STATE_DIR=str(state_dir), GSC_MCP_HEADLESS="1",
                   GSC_OAUTH_CLIENT_SECRETS_FILE=str(Path(state_dir) / "none.json"),
                   PYTHONDONTWRITEBYTECODE="1")
        self._proc = subprocess.Popen(
            [sys.executable, str(script), "serve"], env=env, cwd=str(state_dir),
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self._timer = threading.Timer(60, self._proc.kill)
        self._timer.start()
        self._id = 0
        self.handshake = self.request("initialize", {
            "protocolVersion": "2024-11-05", "capabilities": {},
            "clientInfo": {"name": "contract-test", "version": "0"}})
        self._send({"method": "notifications/initialized"})

    def _send(self, message: dict) -> None:
        self._proc.stdin.write(json.dumps({"jsonrpc": "2.0", **message}).encode() + b"\n")
        self._proc.stdin.flush()

    def request(self, method: str, params: dict | None = None) -> dict:
        """Send one request; return its whole response minus the envelope."""
        self._id += 1
        self._send({"id": self._id, "method": method, "params": params or {}})
        response = json.loads(self._proc.stdout.readline())
        assert response.pop("jsonrpc") == "2.0" and response.pop("id") == self._id, response
        return response

    def call(self, tool: str, arguments: dict) -> dict:
        return self.request("tools/call", {"name": tool, "arguments": arguments})

    def tools(self) -> list:
        return [t for t in self.request("tools/list")["result"]["tools"]
                if not t["name"].startswith("probe_")]

    def close(self) -> None:
        self._timer.cancel()
        self._proc.stdin.close()
        self._proc.kill()
        self._proc.wait()
        self._proc.stdout.close()


def contract() -> None:
    with tempfile.TemporaryDirectory() as state_dir:
        client = StdioClient(state_dir)
        print(json.dumps(client.tools(), ensure_ascii=False, indent=1))
        client.close()


if __name__ == "__main__":
    {"serve": serve, "contract": contract}[sys.argv[1]]()
