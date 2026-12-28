"""Tests for gsc_submit_sitemap / gsc_delete_sitemap / gsc_manage_sitemaps after
the B.4 envelope rollout.

gsc_delete_sitemap preserves its idempotent 404 short-circuit (same
pattern as gsc_delete_site). gsc_manage_sitemaps is a dispatcher — its own
envelope fires only on validation-layer programming errors since the
delegated tools already handle their own HttpError.
"""
from __future__ import annotations

import asyncio
import inspect
import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from googleapiclient.errors import HttpError

import gsc_server
from gsc_server import gsc_delete_sitemap, gsc_manage_sitemaps, gsc_submit_sitemap


def _http_error(status: int, message: str = "err") -> HttpError:
    resp = MagicMock()
    resp.status = status
    resp.reason = "Error"
    resp.get = MagicMock(return_value=None)
    return HttpError(resp=resp, content=f'{{"error": {{"message": "{message}"}}}}'.encode())


class TestSubmitSitemap:
    async def test_happy_path_with_details(self, monkeypatch):
        service = MagicMock()
        service.sitemaps.return_value.submit.return_value.execute.return_value = None
        service.sitemaps.return_value.get.return_value.execute.return_value = {
            "lastSubmitted": "2026-04-17T10:00:00Z",
            "isPending": True,
        }
        monkeypatch.setattr(gsc_server, "get_gsc_service", lambda: service)
        out = await gsc_submit_sitemap(
            "sc-domain:example.com", "https://example.com/sitemap.xml"
        )
        assert "Successfully submitted sitemap" in out
        assert "Pending processing" in out

    async def test_details_fetch_failure_falls_back_to_basic_success(self, monkeypatch):
        service = MagicMock()
        service.sitemaps.return_value.submit.return_value.execute.return_value = None
        # details() fetch raises, but submit already succeeded.
        service.sitemaps.return_value.get.return_value.execute.side_effect = RuntimeError("details hiccup")
        monkeypatch.setattr(gsc_server, "get_gsc_service", lambda: service)
        out = await gsc_submit_sitemap(
            "sc-domain:example.com", "https://example.com/sitemap.xml"
        )
        assert "Successfully submitted sitemap" in out
        assert "Google will queue it for processing" in out
        # Must NOT leak the details-fetch failure as an error envelope.
        assert "Error:" not in out

    async def test_http_error_on_submit_renders_envelope(self, monkeypatch):
        service = MagicMock()
        service.sitemaps.return_value.submit.return_value.execute.side_effect = _http_error(403)
        monkeypatch.setattr(gsc_server, "get_gsc_service", lambda: service)
        out = await gsc_submit_sitemap(
            "sc-domain:example.com", "https://example.com/sitemap.xml"
        )
        assert out.startswith("Error: HTTP 403")
        assert "sc-domain:example.com" in out

    async def test_generic_exception_envelope_has_hint(self, monkeypatch):
        def _explode():
            raise RuntimeError("network dead")
        monkeypatch.setattr(gsc_server, "get_gsc_service", _explode)
        out = await gsc_submit_sitemap(
            "sc-domain:example.com", "https://example.com/sitemap.xml"
        )
        assert "RuntimeError" in out
        assert "sitemap URL is reachable" in out


class TestDeleteSitemap:
    async def test_happy_path(self, monkeypatch):
        service = MagicMock()
        service.sitemaps.return_value.get.return_value.execute.return_value = {"path": "x"}
        service.sitemaps.return_value.delete.return_value.execute.return_value = None
        monkeypatch.setattr(gsc_server, "get_gsc_service", lambda: service)
        out = await gsc_delete_sitemap(
            "sc-domain:example.com", "https://example.com/sitemap.xml", confirm=True
        )
        assert out.startswith("Successfully deleted sitemap: https://example.com/sitemap.xml (account: test)\n")

    async def test_404_idempotent_short_circuit_via_http_error(self, monkeypatch):
        """When sitemaps().get() raises a 404 HttpError, gsc_delete_sitemap
        treats it as idempotent success — matches gsc_delete_site's
        404 behaviour from the site-CRUD rollout."""
        service = MagicMock()
        service.sitemaps.return_value.get.return_value.execute.side_effect = _http_error(404)
        monkeypatch.setattr(gsc_server, "get_gsc_service", lambda: service)
        out = await gsc_delete_sitemap(
            "sc-domain:example.com", "https://example.com/missing.xml", confirm=True
        )
        assert "Sitemap not found" in out
        assert "already been deleted" in out
        assert "Error:" not in out

    async def test_legacy_404_string_match_still_works(self, monkeypatch):
        """Defensive fallback — non-HttpError exceptions whose str()
        contains '404' are also treated as idempotent."""
        service = MagicMock()
        service.sitemaps.return_value.get.return_value.execute.side_effect = Exception(
            "something 404 something"
        )
        monkeypatch.setattr(gsc_server, "get_gsc_service", lambda: service)
        out = await gsc_delete_sitemap(
            "sc-domain:example.com", "https://example.com/x.xml", confirm=True
        )
        assert "Sitemap not found" in out

    async def test_403_on_delete_renders_envelope(self, monkeypatch):
        service = MagicMock()
        service.sitemaps.return_value.get.return_value.execute.return_value = {"path": "x"}
        service.sitemaps.return_value.delete.return_value.execute.side_effect = _http_error(403)
        monkeypatch.setattr(gsc_server, "get_gsc_service", lambda: service)
        out = await gsc_delete_sitemap(
            "sc-domain:example.com", "https://example.com/x.xml", confirm=True
        )
        assert out.startswith("Error: HTTP 403")

    async def test_generic_exception_envelope_mentions_list_tool(self, monkeypatch):
        def _explode():
            raise RuntimeError("boom")
        monkeypatch.setattr(gsc_server, "get_gsc_service", _explode)
        out = await gsc_delete_sitemap(
            "sc-domain:example.com", "https://example.com/x.xml"
        )
        assert "gsc_list_sitemaps_enhanced" in out


class TestManageSitemaps:
    async def test_unknown_action_returns_plain_validation_message(self, monkeypatch):
        out = await gsc_manage_sitemaps(
            "sc-domain:example.com", action="fetch-all"
        )
        assert "Invalid action" in out
        # Validation-level messages are NOT wrapped in envelopes.
        assert "Error:" not in out

    async def test_missing_sitemap_url_for_details(self, monkeypatch):
        out = await gsc_manage_sitemaps(
            "sc-domain:example.com", action="details"
        )
        assert "requires a sitemap_url parameter" in out
        assert "Error:" not in out

    async def test_list_action_delegates(self, monkeypatch):
        # The dispatcher must actually route — patch the delegate and
        # confirm it runs.
        called = {"n": 0}

        async def _fake_list(site_url, sitemap_index=None, response_format="markdown", *, account_alias=None):
            called["n"] += 1
            return "delegated-list-ok"

        monkeypatch.setattr(gsc_server, "gsc_list_sitemaps_enhanced", _fake_list)
        out = await gsc_manage_sitemaps(
            "sc-domain:example.com", action="list"
        )
        assert out == "delegated-list-ok"
        assert called["n"] == 1

    async def test_dispatcher_outer_envelope_fires_on_delegate_typeerror(self, monkeypatch):
        """The outer envelope is a safety net for programming errors
        that escape the delegate (e.g. a bad kwarg signature). It must
        not swallow routine HttpErrors — those are handled inside the
        delegated tools."""

        async def _fake_list_bad_signature(site_url, sitemap_index=None, response_format="markdown", *, account_alias=None):
            raise TypeError("unexpected argument xyz")

        monkeypatch.setattr(gsc_server, "gsc_list_sitemaps_enhanced", _fake_list_bad_signature)
        out = await gsc_manage_sitemaps(
            "sc-domain:example.com", action="list"
        )
        assert "TypeError" in out
        assert "list, details, submit, delete" in out


SITE = "sc-domain:example.com"
OTHER = "sc-domain:other.com"
SITEMAP = "https://example.com/sitemap.xml"


async def _via_delete(**kwargs):
    return await gsc_delete_sitemap(SITE, SITEMAP, **kwargs)


async def _via_manage(**kwargs):
    return await gsc_manage_sitemaps(SITE, "delete", SITEMAP, **kwargs)


both_routes = pytest.mark.parametrize("tool,delete", [
    ("gsc_delete_sitemap", _via_delete),
    ("gsc_manage_sitemaps", _via_manage),
], ids=["delete_sitemap", "manage_sitemaps"])


def _accounts(monkeypatch, access):
    """One mock service per alias in ``access`` (alias -> sites it can see).
    The real resolver and discovery run against them, so changing ``access``
    later acts like a permission change in Search Console."""
    services = {alias: MagicMock() for alias in access}
    for alias, service in services.items():
        service.sites.return_value.list.return_value.execute.side_effect = (
            lambda alias=alias: {"siteEntry": [{"siteUrl": u} for u in access[alias]]})
    (Path(gsc_server.ACCOUNTS_DIR) / "accounts.json").write_text(json.dumps({
        "accounts": {a: {"alias": a, "token_file": "t"} for a in access},
    }))
    monkeypatch.setattr(gsc_server, "_alias_locks_mutex", asyncio.Lock())
    monkeypatch.setattr(
        gsc_server, "_build_service_noninteractive", lambda alias: (services[alias], None),
    )
    return services


def _assert_no_sitemap_calls(*services):
    for service in services:
        service.sitemaps.assert_not_called()


class TestDeleteSitemapConfirm:
    """v1.8.0: neither route deletes a sitemap without confirm=True."""

    @both_routes
    @pytest.mark.parametrize("kwargs", [{}, {"confirm": False}, {"confirm": None}, {"confirm": "true"}])
    async def test_without_confirm_refuses_and_names_the_target(self, monkeypatch, tool, delete, kwargs):
        services = _accounts(monkeypatch, {"a": [SITE], "b": [OTHER]})
        out = await delete(**kwargs)
        assert out["ok"] is False
        assert out["tool"] == tool
        assert out["error_code"] == "CONFIRMATION_REQUIRED"
        assert out["category"] == "policy"
        assert out["retryable"] is False
        assert out["details"] == {"site_url": SITE, "sitemap_url": SITEMAP, "account_alias": "a"}
        assert SITE in out["message"] and SITEMAP in out["message"] and "account a." in out["message"]
        assert out["message"].endswith("Re-run with confirm=true and account_alias=a to proceed.")
        assert "account_alias=a" in out["hint"]
        _assert_no_sitemap_calls(*services.values())

    @both_routes
    @pytest.mark.parametrize("access,account_alias,used", [
        ({"a": [SITE], "b": [OTHER]}, None, "a"),
        ({"a": [SITE], "b": [SITE]}, "b", "b"),
    ], ids=["auto", "explicit"])
    async def test_confirm_deletes_once_on_the_resolved_account(
        self, monkeypatch, tool, delete, access, account_alias, used,
    ):
        services = _accounts(monkeypatch, access)
        out = await delete(account_alias=account_alias, confirm=True)
        call = services[used].sitemaps.return_value.delete
        call.assert_called_once_with(siteUrl=SITE, feedpath=SITEMAP)
        call.return_value.execute.assert_called_once_with()
        _assert_no_sitemap_calls(*(s for a, s in services.items() if a != used))
        assert out.startswith(f"Successfully deleted sitemap: {SITEMAP} (account: {used})\n")

    @both_routes
    @pytest.mark.parametrize("account_alias", [None, "a"])
    @pytest.mark.parametrize("refused", ["get", "delete"])
    async def test_403_never_moves_to_another_account(self, monkeypatch, tool, delete, account_alias, refused):
        """Access moved from a to b after a's property list was cached. The
        403 can come from the existence check or from the delete itself."""
        access = {"a": [SITE], "b": [OTHER]}
        services = _accounts(monkeypatch, access)
        assert (await delete())["details"]["account_alias"] == "a"

        access["a"], access["b"] = [], [OTHER, SITE]
        error = _http_error(403, "denied")
        sitemaps_a = services["a"].sitemaps.return_value
        getattr(sitemaps_a, refused).return_value.execute.side_effect = error
        out = await delete(account_alias=account_alias, confirm=True)

        assert out == gsc_server._format_error(
            gsc_server._http_error_envelope(error, tool=tool, site_url=SITE))
        assert out.startswith("Error: HTTP 403")
        assert sitemaps_a.delete.call_count == (1 if refused == "delete" else 0)
        _assert_no_sitemap_calls(services["b"])

        after = await delete()
        assert after["error_code"] == "CONFIRMATION_REQUIRED"
        assert after["details"]["account_alias"] == "b"
        _assert_no_sitemap_calls(services["b"])

    @both_routes
    @pytest.mark.parametrize("confirm", [False, True])
    @pytest.mark.parametrize("access", [
        {"a": [OTHER]},
        {"a": [SITE], "b": [SITE]},
    ], ids=["no-account", "ambiguous"])
    async def test_unresolved_account_returns_resolver_error(self, monkeypatch, tool, delete, access, confirm):
        services = _accounts(monkeypatch, access)
        with pytest.raises(gsc_server.AccountResolverError) as exc:
            await gsc_server._resolve_account(SITE, None)
        expected = gsc_server._format_error(
            exc.value.to_envelope(tool=tool), response_format="markdown")
        assert await delete(confirm=confirm) == expected
        _assert_no_sitemap_calls(*services.values())

    @pytest.mark.parametrize("action,direct", [
        ("list", lambda: gsc_server.gsc_list_sitemaps_enhanced(SITE)),
        ("details", lambda: gsc_server.gsc_get_sitemap_details(SITE, SITEMAP)),
        ("submit", lambda: gsc_submit_sitemap(SITE, SITEMAP)),
    ], ids=["list", "details", "submit"])
    async def test_other_actions_ignore_confirm(self, monkeypatch, action, direct):
        sitemaps = _accounts(monkeypatch, {"a": [SITE]})["a"].sitemaps.return_value
        entry = {"path": SITEMAP, "lastSubmitted": "2026-04-17T10:00:00Z", "isPending": False}
        sitemaps.get.return_value.execute.return_value = entry
        sitemaps.list.return_value.execute.return_value = {"sitemap": [entry]}
        expected = await direct()
        assert SITEMAP in expected and not expected.startswith("Error")
        calls = list(sitemaps.mock_calls)
        for kwargs in ({}, {"confirm": False}, {"confirm": True}):
            sitemaps.reset_mock()
            assert await gsc_manage_sitemaps(SITE, action, SITEMAP, **kwargs) == expected
            assert sitemaps.mock_calls == calls
            sitemaps.delete.assert_not_called()

    @pytest.mark.parametrize("tool,arguments", [
        ("gsc_delete_sitemap", {"site_url": SITE, "sitemap_url": SITEMAP}),
        ("gsc_manage_sitemaps", {"site_url": SITE, "action": "delete", "sitemap_url": SITEMAP}),
    ])
    async def test_over_mcp_refusal_is_flat_json_and_default_is_safe(self, monkeypatch, tool, arguments):
        services = _accounts(monkeypatch, {"a": [SITE]})
        [content] = await gsc_server.mcp.call_tool(tool, arguments)
        out = json.loads(content.text)
        assert (out["tool"], out["error_code"]) == (tool, "CONFIRMATION_REQUIRED")
        _assert_no_sitemap_calls(services["a"])

    async def test_descriptions_and_schemas_state_the_guard(self):
        listed = await gsc_server.mcp.list_tools()
        assert len(listed) == 42
        tools = {t.name: t for t in listed}
        assert tools["gsc_delete_sitemap"].description.startswith(
            "Destructive: removes a sitemap from Search Console. Requires confirm=true; "
            "without it, returns what would be removed and changes nothing."
        )
        assert "delete action is destructive and requires confirm=true" in tools["gsc_manage_sitemaps"].description
        for name, required in (("gsc_delete_sitemap", ["site_url", "sitemap_url"]),
                               ("gsc_manage_sitemaps", ["site_url", "action"])):
            assert tools[name].inputSchema["properties"]["confirm"]["default"] is False
            assert tools[name].inputSchema["required"] == required
            confirm = inspect.signature(getattr(gsc_server, name)).parameters["confirm"]
            assert confirm.kind is inspect.Parameter.KEYWORD_ONLY
