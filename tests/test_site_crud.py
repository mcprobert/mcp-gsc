"""Tests for the site CRUD cluster after the B.4 envelope rollout.

Covers the idempotent-edge-case preservation (409 on add, 404 on
delete), plus the status-aware envelope rendering for the remaining
HttpError codes and generic exceptions.
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from googleapiclient.errors import HttpError

import gsc_server
from gsc_server import gsc_add_site, gsc_delete_site, gsc_get_site_details


def _mock_http_error(status: int, message: str = "msg", reason: str = "") -> HttpError:
    resp = MagicMock()
    resp.status = status
    resp.reason = reason or "Error"
    resp.get = MagicMock(return_value=None)
    body = ('{"error": {"message": "' + message + '"}}').encode()
    return HttpError(resp=resp, content=body)


def _configure_one_account(monkeypatch, service=None):
    """Write a single-account manifest + patch the non-interactive auth
    helper to return ``service`` so ``gsc_add_site`` can route."""
    accounts_dir = Path(gsc_server.ACCOUNTS_DIR)
    accounts_dir.mkdir(parents=True, exist_ok=True)
    (accounts_dir / "accounts.json").write_text(json.dumps({
        "accounts": {"only": {"alias": "only", "token_file": "t"}},
    }))
    if service is None:
        service = MagicMock()
    monkeypatch.setattr(
        gsc_server, "_build_service_noninteractive",
        lambda alias: (service, None),
    )
    return service


class TestAddSite:
    async def test_happy_path(self, monkeypatch):
        service = MagicMock()
        service.sites.return_value.add.return_value.execute.return_value = {
            "permissionLevel": "siteOwner"
        }
        _configure_one_account(monkeypatch, service)
        out = await gsc_add_site("sc-domain:example.com")
        assert "has been added" in out
        assert "Permission level: siteOwner" in out

    async def test_409_idempotent_success_message(self, monkeypatch):
        """409 Conflict → site already added. Should surface as clean
        idempotent success, NOT a bare error envelope."""
        service = MagicMock()
        service.sites.return_value.add.return_value.execute.side_effect = _mock_http_error(409)
        _configure_one_account(monkeypatch, service)
        out = await gsc_add_site("sc-domain:example.com")
        assert "already added" in out
        assert "Error:" not in out  # Must not render as a B.4 error envelope

    async def test_403_renders_envelope_with_hint(self, monkeypatch):
        service = MagicMock()
        service.sites.return_value.add.return_value.execute.side_effect = _mock_http_error(
            403, message="no access"
        )
        _configure_one_account(monkeypatch, service)
        out = await gsc_add_site("sc-domain:example.com")
        assert out.startswith("Error: HTTP 403")
        assert "Hint:" in out
        assert "sc-domain:example.com" in out

    async def test_generic_exception_renders_envelope(self, monkeypatch):
        service = MagicMock()
        service.sites.return_value.add.side_effect = RuntimeError("boom")
        _configure_one_account(monkeypatch, service)
        out = await gsc_add_site("sc-domain:example.com")
        assert "RuntimeError" in out
        assert "Hint:" in out


class TestDeleteSite:
    async def test_happy_path(self, monkeypatch):
        service = MagicMock()
        service.sites.return_value.delete.return_value.execute.return_value = None
        monkeypatch.setattr(gsc_server, "get_gsc_service", lambda: service)
        out = await gsc_delete_site("sc-domain:example.com", confirm=True)
        assert out == "Site sc-domain:example.com has been removed from Search Console (account: test)."

    async def test_404_idempotent_not_found_message(self, monkeypatch):
        """404 → nothing to delete. Should NOT render as an envelope;
        this matches the pre-B.4 "Site X was not found" semantics."""
        service = MagicMock()
        service.sites.return_value.delete.return_value.execute.side_effect = _mock_http_error(404)
        monkeypatch.setattr(gsc_server, "get_gsc_service", lambda: service)
        out = await gsc_delete_site("sc-domain:example.com", confirm=True)
        assert "was not found" in out
        assert "Error:" not in out

    async def test_403_renders_envelope(self, monkeypatch):
        service = MagicMock()
        service.sites.return_value.delete.return_value.execute.side_effect = _mock_http_error(
            403, message="denied"
        )
        monkeypatch.setattr(gsc_server, "get_gsc_service", lambda: service)
        out = await gsc_delete_site("sc-domain:example.com", confirm=True)
        assert out.startswith("Error: HTTP 403")
        # v1.2.0: 403 hint points to gsc_whoami / gsc_list_accounts
        # (replacements for the deprecated gsc_get_active_account surface).
        assert "gsc_whoami" in out or "gsc_list_accounts" in out

    async def test_429_envelope_surfaces_retry_after(self, monkeypatch):
        resp = MagicMock()
        resp.status = 429
        resp.reason = "Too Many Requests"
        resp.get = MagicMock(side_effect=lambda k, d=None: "45" if k == "retry-after" else d)
        http_err = HttpError(resp=resp, content=b'{"error": {"message": "slow"}}')
        service = MagicMock()
        service.sites.return_value.delete.return_value.execute.side_effect = http_err
        monkeypatch.setattr(gsc_server, "get_gsc_service", lambda: service)
        out = await gsc_delete_site("sc-domain:example.com", confirm=True)
        assert "Retry-after: 45s" in out


def _configure_accounts(monkeypatch, **properties):
    """Manifest + warm property cache, so the real resolver runs without
    network. Returns one mock service per alias."""
    accounts_dir = Path(gsc_server.ACCOUNTS_DIR)
    (accounts_dir / "accounts.json").write_text(json.dumps({
        "accounts": {a: {"alias": a, "token_file": "t"} for a in properties},
    }))
    for alias, sites in properties.items():
        gsc_server._account_property_state[alias] = "ok"
        gsc_server._account_properties[alias] = set(sites)

    async def _no_discovery(alias, *, force_refresh=False):
        return None
    monkeypatch.setattr(gsc_server, "_ensure_property_cache", _no_discovery)
    services = {a: MagicMock() for a in properties}
    monkeypatch.setattr(
        gsc_server, "_build_service_noninteractive", lambda alias: (services[alias], None),
    )
    return services


class TestDeleteSiteConfirm:
    """v1.7.0: no delete without an explicit confirm=True."""

    SITE = "sc-domain:example.com"

    @pytest.mark.parametrize("kwargs", [{}, {"confirm": False}, {"confirm": None}, {"confirm": "true"}])
    async def test_without_confirm_refuses_and_names_the_target(self, monkeypatch, kwargs):
        services = _configure_accounts(monkeypatch, a=[self.SITE], b=["sc-domain:other.com"])
        out = await gsc_delete_site(self.SITE, **kwargs)
        assert out["ok"] is False
        assert out["tool"] == "gsc_delete_site"
        assert out["error_code"] == "CONFIRMATION_REQUIRED"
        assert out["category"] == "policy"
        assert out["message"] == (
            "This removes sc-domain:example.com from Search Console for account a. "
            "Re-run with confirm=true and account_alias=a to proceed."
        )
        assert "account_alias=a" in out["hint"]
        assert out["retryable"] is False
        assert out["details"] == {"site_url": self.SITE, "account_alias": "a"}
        for service in services.values():
            assert service.mock_calls == []  # no API call of any kind

    async def test_confirm_deletes_once_on_the_resolved_account(self, monkeypatch):
        services = _configure_accounts(monkeypatch, a=[self.SITE], b=["sc-domain:other.com"])
        out = await gsc_delete_site(self.SITE, confirm=True)
        services["a"].sites.return_value.delete.assert_called_once_with(siteUrl=self.SITE)
        services["a"].sites.return_value.delete.return_value.execute.assert_called_once_with()
        assert services["b"].mock_calls == []
        assert "has been removed" in out and "account: a" in out

    async def test_confirm_with_explicit_alias_deletes_once_on_that_account(self, monkeypatch):
        services = _configure_accounts(monkeypatch, a=[self.SITE], b=[self.SITE])
        out = await gsc_delete_site(self.SITE, account_alias="b", confirm=True)
        services["b"].sites.return_value.delete.assert_called_once_with(siteUrl=self.SITE)
        services["b"].sites.return_value.delete.return_value.execute.assert_called_once_with()
        assert services["a"].mock_calls == []
        assert "has been removed" in out and "account: b" in out

    @pytest.mark.parametrize("account_alias", [None, "a"])
    async def test_403_never_moves_the_delete_to_another_account(self, monkeypatch, account_alias):
        """Access moved from a to b after a's property list was cached. Runs
        the real resolver and discovery against mock services."""
        access = {"a": [self.SITE], "b": ["sc-domain:other.com"]}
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
        delete_a = services["a"].sites.return_value.delete
        delete_b = services["b"].sites.return_value.delete
        assert (await gsc_delete_site(self.SITE))["details"]["account_alias"] == "a"

        access["a"], access["b"] = [], ["sc-domain:other.com", self.SITE]
        error = _mock_http_error(403, message="denied")
        delete_a.return_value.execute.side_effect = error
        out = await gsc_delete_site(self.SITE, account_alias=account_alias, confirm=True)

        delete_b.assert_not_called()
        delete_a.assert_called_once_with(siteUrl=self.SITE)
        assert out.startswith("Error: HTTP 403")
        assert out == gsc_server._format_error(
            gsc_server._http_error_envelope(error, tool="gsc_delete_site", site_url=self.SITE))

        after = await gsc_delete_site(self.SITE)
        assert after["error_code"] == "CONFIRMATION_REQUIRED"
        assert after["details"]["account_alias"] == "b"
        delete_b.assert_not_called()

    @pytest.mark.parametrize("confirm", [False, True])
    @pytest.mark.parametrize("accounts", [
        {"a": ["sc-domain:other.com"]},
        {"a": ["sc-domain:example.com"], "b": ["sc-domain:example.com"]},
    ], ids=["no-account", "ambiguous"])
    async def test_unresolved_account_returns_resolver_error(self, monkeypatch, accounts, confirm):
        services = _configure_accounts(monkeypatch, **accounts)
        with pytest.raises(gsc_server.AccountResolverError) as exc:
            await gsc_server._resolve_account(self.SITE, None)
        expected = gsc_server._format_error(
            exc.value.to_envelope(tool="gsc_delete_site"), response_format="markdown")
        assert await gsc_delete_site(self.SITE, confirm=confirm) == expected
        for service in services.values():
            assert service.mock_calls == []

    async def test_over_mcp_refusal_is_flat_json_and_default_is_safe(self, monkeypatch):
        services = _configure_accounts(monkeypatch, a=[self.SITE])
        [content] = await gsc_server.mcp.call_tool("gsc_delete_site", {"site_url": self.SITE})
        assert json.loads(content.text)["error_code"] == "CONFIRMATION_REQUIRED"
        assert services["a"].mock_calls == []

    async def test_description_and_schema_state_the_guard(self):
        [tool] = [t for t in await gsc_server.mcp.list_tools() if t.name == "gsc_delete_site"]
        assert tool.description.startswith(
            "Destructive: removes a property from Search Console. Requires confirm=true; "
            "without it, returns what would be removed and changes nothing."
        )
        assert tool.inputSchema["properties"]["confirm"]["default"] is False
        assert tool.inputSchema["required"] == ["site_url"]


class TestGetSiteDetails:
    async def test_happy_path(self, monkeypatch):
        service = MagicMock()
        service.sites.return_value.get.return_value.execute.return_value = {
            "permissionLevel": "siteOwner",
            "siteVerificationInfo": {
                "verificationState": "VERIFIED",
                "verifiedUser": "user@example.com",
                "verificationMethod": "DNS",
            },
        }
        monkeypatch.setattr(gsc_server, "get_gsc_service", lambda: service)
        out = await gsc_get_site_details("sc-domain:example.com")
        assert "Permission level: siteOwner" in out
        assert "Verification state: VERIFIED" in out

    async def test_404_envelope(self, monkeypatch):
        service = MagicMock()
        service.sites.return_value.get.return_value.execute.side_effect = _mock_http_error(404)
        monkeypatch.setattr(gsc_server, "get_gsc_service", lambda: service)
        out = await gsc_get_site_details("sc-domain:example.com")
        assert "HTTP 404" in out
        assert "sc-domain:" in out  # hint names the property

    async def test_json_mode_with_full_metadata(self, monkeypatch):
        """F5: JSON mode emits a structured envelope with nullable
        verification / ownership sub-objects."""
        service = MagicMock()
        service.sites.return_value.get.return_value.execute.return_value = {
            "permissionLevel": "siteOwner",
            "siteVerificationInfo": {
                "verificationState": "VERIFIED",
                "verifiedUser": "user@example.com",
                "verificationMethod": "DNS",
            },
            "ownershipInfo": {
                "owner": "user@example.com",
                "verificationMethod": "DNS",
            },
        }
        monkeypatch.setattr(gsc_server, "get_gsc_service", lambda: service)
        out = await gsc_get_site_details(
            "sc-domain:example.com", response_format="json"
        )
        assert out["ok"] is True
        assert out["tool"] == "gsc_get_site_details"
        assert out["site_url"] == "sc-domain:example.com"
        assert out["permission_level"] == "siteOwner"
        assert out["verification"] == {
            "state": "VERIFIED",
            "verified_user": "user@example.com",
            "method": "DNS",
        }
        assert out["ownership"] == {"owner": "user@example.com", "method": "DNS"}

    async def test_json_mode_minimal_property(self, monkeypatch):
        """F5: many domain properties only carry permissionLevel. The
        verification / ownership blocks must be null (not absent)
        so consumers can branch on presence without KeyError."""
        service = MagicMock()
        service.sites.return_value.get.return_value.execute.return_value = {
            "permissionLevel": "siteFullUser",
        }
        monkeypatch.setattr(gsc_server, "get_gsc_service", lambda: service)
        out = await gsc_get_site_details(
            "sc-domain:example.com", response_format="json"
        )
        assert out["permission_level"] == "siteFullUser"
        assert out["verification"] is None
        assert out["ownership"] is None

    async def test_invalid_response_format_returns_error_string(self, monkeypatch):
        out = await gsc_get_site_details(
            "sc-domain:example.com", response_format="xml"
        )
        assert isinstance(out, str)
        assert "response_format" in out
