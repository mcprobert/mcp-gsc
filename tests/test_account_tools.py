"""Tests for the account-mutation cluster after the B.4 envelope rollout.

The account tools are all LOCAL (manifest + filesystem ops, no GSC API)
so there's no HttpError path to cover — only generic exceptions and
the `gsc_add_account` HeadlessOAuthError special-case.
"""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

import gsc_server
from gsc_server import (
    gsc_add_account,
    gsc_list_accounts,
    gsc_remove_account,
    gsc_switch_account,
)


@pytest.fixture
def fake_accounts_home(tmp_path, monkeypatch):
    """Isolate manifest + accounts dir per test.

    The autouse conftest shim already isolates SCRIPT_DIR/ACCOUNTS_DIR
    to a tmp_path + creates ``accounts/``. This fixture just hands
    back the effective tmp root so tests can write manifests into it.
    """
    return Path(gsc_server.ACCOUNTS_DIR).parent


class TestListAccounts:
    async def test_empty_manifest_explains_next_step(self, fake_accounts_home):
        out = await gsc_list_accounts()
        assert "No accounts configured" in out
        assert "gsc_add_account" in out

    async def test_populated_manifest_renders_both_accounts(self, fake_accounts_home):
        """v1.2.0: no more active-account marker. List renders all
        accounts alphabetically with email + scopes."""
        Path(fake_accounts_home / "accounts" / "accounts.json").write_text(json.dumps({
            "accounts": {
                "client-a": {"alias": "client-a", "email": "a@example.com", "added_at": "2026-04-17"},
                "client-b": {"alias": "client-b", "email": "b@example.com", "added_at": "2026-04-16"},
            },
        }))
        out = await gsc_list_accounts()
        assert "**client-a**" in out
        assert "**client-b**" in out
        # Active-account concept is gone; no marker should appear.
        assert "(active)" not in out

    async def test_exception_renders_envelope(self, monkeypatch):
        def _explode():
            raise RuntimeError("manifest locked")
        monkeypatch.setattr(gsc_server, "_load_manifest", _explode)
        out = await gsc_list_accounts()
        assert "RuntimeError" in out
        assert "manifest locked" in out
        assert "Hint:" in out


class TestAddAccount:
    async def test_invalid_alias_short_circuits_before_filesystem(self, fake_accounts_home):
        # `_validate_alias` lowercases first, so case alone doesn't
        # fail — use a genuinely invalid char. Underscore is rejected
        # by the regex ^[a-z0-9][a-z0-9-]*$.
        out = await gsc_add_account("has_underscore")
        assert "Invalid alias" in out
        # Alias validation error is NOT wrapped in an envelope — the
        # message is already actionable and includes the regex rule.
        assert "Error:" not in out

    async def test_alias_collision_returns_instructive_message(self, fake_accounts_home):
        Path(fake_accounts_home / "accounts" / "accounts.json").write_text(json.dumps({
            "active_account": "existing",
            "accounts": {"existing": {"alias": "existing", "email": "e@x.com"}},
        }))
        out = await gsc_add_account("existing")
        assert "already exists" in out
        assert "gsc_remove_account" in out

    async def test_headless_error_surfaces_verbatim(self, fake_accounts_home, monkeypatch):
        """HeadlessOAuthError already carries a detailed remediation
        message from _start_oauth_flow; B.4 preserves it verbatim rather
        than wrapping it in an envelope prefix."""
        Path(fake_accounts_home / "accounts" / "accounts.json").write_text("{}")

        # Ensure the client_secrets check passes so we reach the OAuth flow.
        monkeypatch.setattr(gsc_server, "OAUTH_CLIENT_SECRETS_FILE", str(fake_accounts_home / "client_secrets.json"))
        (fake_accounts_home / "client_secrets.json").write_text("{}")

        def _raise_headless(*args, **kwargs):
            raise gsc_server.HeadlessOAuthError(
                "OAuth required for gsc_add_account('new'), but GSC_MCP_HEADLESS=1 is set. "
                "Run `python gsc_server.py --login` from a desktop session..."
            )
        monkeypatch.setattr(gsc_server, "_start_oauth_flow", _raise_headless)
        # InstalledAppFlow.from_client_secrets_file must not fail.
        monkeypatch.setattr(
            gsc_server.InstalledAppFlow,
            "from_client_secrets_file",
            lambda *a, **kw: MagicMock(),
        )

        out = await gsc_add_account("new")
        assert "GSC_MCP_HEADLESS=1" in out
        # Envelope prefix must NOT be present — agent sees the raw
        # remediation message.
        assert not out.startswith("Error:")

    async def test_oauth_flow_failure_envelope_includes_cleanup_hint(self, fake_accounts_home, monkeypatch):
        Path(fake_accounts_home / "accounts" / "accounts.json").write_text("{}")
        monkeypatch.setattr(gsc_server, "OAUTH_CLIENT_SECRETS_FILE", str(fake_accounts_home / "client_secrets.json"))
        (fake_accounts_home / "client_secrets.json").write_text("{}")

        def _raise_runtime(*args, **kwargs):
            raise RuntimeError("port already in use")
        monkeypatch.setattr(gsc_server, "_start_oauth_flow", _raise_runtime)
        monkeypatch.setattr(
            gsc_server.InstalledAppFlow,
            "from_client_secrets_file",
            lambda *a, **kw: MagicMock(),
        )

        out = await gsc_add_account("new")
        assert out.startswith("Error: OAuth flow failed:")
        assert "RuntimeError" in out
        assert "port already in use" in out
        assert "Hint:" in out
        # Partial account dir must have been cleaned up.
        assert not (fake_accounts_home / "accounts" / "new").exists()


class TestSwitchAccountDeprecated:
    """v1.2.0: gsc_switch_account is a behavioural no-op that returns
    ``ok:false`` with ``error_code: DEPRECATED_TOOL`` so old callers
    can't silently believe state was changed."""

    async def test_invalid_alias_still_validated(self, fake_accounts_home):
        # Underscore violates the regex. Even for a deprecated tool we
        # surface the validation failure distinctly, so a typo doesn't
        # get masked by the generic deprecation message.
        out = await gsc_switch_account("has_underscore")
        assert out["ok"] is False
        assert out["error_code"] == "DEPRECATED_TOOL"
        assert "invalid" in out["error"].lower()

    async def test_known_alias_returns_deprecation_envelope(self, fake_accounts_home):
        Path(fake_accounts_home / "accounts" / "accounts.json").write_text(json.dumps({
            "accounts": {"a": {"alias": "a"}, "b": {"alias": "b", "email": "b@example.com"}},
        }))
        out = await gsc_switch_account("b")
        assert out["ok"] is False
        assert out["error_code"] == "DEPRECATED_TOOL"
        assert out["retryable"] is False
        assert "account_alias" in out["hint"]
        # replacement info surfaces so agents can migrate their calls.
        # F15: nested key is ``suggested_tool`` (not ``tool``) to avoid
        # collision with the envelope-level ``tool`` field.
        assert "replacement" in out
        assert "suggested_tool" in out["replacement"]
        assert "tool" not in out["replacement"]  # old name must be gone

    async def test_unknown_alias_includes_alternatives(self, fake_accounts_home):
        Path(fake_accounts_home / "accounts" / "accounts.json").write_text(json.dumps({
            "accounts": {"a": {"alias": "a"}, "b": {"alias": "b"}},
        }))
        out = await gsc_switch_account("nonexistent")
        assert out["ok"] is False
        assert out["error_code"] == "DEPRECATED_TOOL"
        # Known aliases listed for discovery.
        assert set(out["alternatives"]) == {"a", "b"}


class TestRemoveAccount:
    async def test_unknown_alias_lists_available(self, fake_accounts_home):
        Path(fake_accounts_home / "accounts" / "accounts.json").write_text(json.dumps({
            "active_account": "a",
            "accounts": {"a": {"alias": "a"}},
        }))
        out = await gsc_remove_account("nonexistent")
        assert "not found" in out

    async def test_happy_path_returns_remaining_count(self, fake_accounts_home):
        """v1.2.2: no more active-account manipulation. Return message
        reports the remaining count; active_account field dropped from
        the manifest on save."""
        Path(fake_accounts_home / "accounts" / "accounts.json").write_text(json.dumps({
            "accounts": {"a": {"alias": "a"}, "b": {"alias": "b"}},
        }))
        # Create directories so shutil.rmtree has something to remove.
        (fake_accounts_home / "accounts" / "a").mkdir()
        (fake_accounts_home / "accounts" / "b").mkdir()

        out = await gsc_remove_account("a", confirm=True)
        assert "Account 'a' removed" in out
        assert "1 account(s) remaining" in out
        # v1.2.2: string must NOT resurrect the dead "active account" concept.
        assert "Active account" not in out
        # Directory gone.
        assert not (fake_accounts_home / "accounts" / "a").exists()
        # Manifest no longer carries active_account.
        manifest = json.loads((fake_accounts_home / "accounts" / "accounts.json").read_text())
        assert "active_account" not in manifest

    async def test_happy_path_strips_stale_active_account_field(self, fake_accounts_home):
        """If a pre-v1.2.2 manifest still carries active_account (e.g. from
        a v1.1.x snapshot whose migration hadn't run yet), remove_account
        must drop it on the write."""
        Path(fake_accounts_home / "accounts" / "accounts.json").write_text(json.dumps({
            "active_account": "a",  # stale field
            "accounts": {"a": {"alias": "a"}, "b": {"alias": "b"}},
        }))
        (fake_accounts_home / "accounts" / "a").mkdir()
        (fake_accounts_home / "accounts" / "b").mkdir()

        await gsc_remove_account("a", confirm=True)

        manifest = json.loads((fake_accounts_home / "accounts" / "accounts.json").read_text())
        assert "active_account" not in manifest

    async def test_last_account_removal_reports_zero_remaining(self, fake_accounts_home):
        """v1.2.2: the "fall back to legacy token.json" hint is gone —
        the resolver handles empty manifests with NO_ACCOUNTS_CONFIGURED
        on the next call. The return string now points users at
        gsc_add_account."""
        Path(fake_accounts_home / "accounts" / "accounts.json").write_text(json.dumps({
            "accounts": {"only": {"alias": "only"}},
        }))
        (fake_accounts_home / "accounts" / "only").mkdir()

        out = await gsc_remove_account("only", confirm=True)
        assert "Account 'only' removed" in out
        assert "No accounts configured" in out
        assert "gsc_add_account" in out

    async def test_exception_renders_envelope(self, fake_accounts_home, monkeypatch):
        def _explode():
            raise PermissionError("read only fs")
        monkeypatch.setattr(gsc_server, "_load_manifest", _explode)
        out = await gsc_remove_account("a", confirm=True)
        assert "PermissionError" in out
        assert "Hint:" in out


def _write_accounts(home: Path, token_files: dict) -> None:
    """Write a manifest, plus a fake token file at each path it names."""
    (home / "accounts" / "accounts.json").write_text(json.dumps({"accounts": {
        alias: {"alias": alias, "token_file": path} for alias, path in token_files.items()
    }}))
    for alias, path in token_files.items():
        token = home / path
        token.parent.mkdir(parents=True, exist_ok=True)
        token.write_text(f"fake-token-{alias}")


def _snapshot(home: Path) -> dict:
    return {str(p.relative_to(home)): p.read_bytes() if p.is_file() else None
            for p in home.rglob("*")}


def _listed(home: Path) -> set:
    return set(json.loads((home / "accounts" / "accounts.json").read_text())["accounts"])


class TestRemoveAccountGuard:
    """v1.9.0: removal needs confirm=True and takes the named token with it."""

    @pytest.mark.parametrize("kwargs", [
        {}, {"confirm": False}, {"confirm": None}, {"confirm": "true"}, {"confirm": 1},
    ])
    async def test_without_confirm_changes_nothing(self, fake_accounts_home, kwargs):
        _write_accounts(fake_accounts_home, {
            "client-a": "accounts/client-a/token.json", "b": "accounts/b/token.json"})
        before = _snapshot(fake_accounts_home)
        out = await gsc_remove_account(" Client-A ", **kwargs)
        assert _snapshot(fake_accounts_home) == before
        assert out["ok"] is False
        assert out["tool"] == "gsc_remove_account"
        assert out["error_code"] == "CONFIRMATION_REQUIRED"
        assert out["category"] == "policy"
        assert out["retryable"] is False
        assert out["details"] == {"account_alias": "client-a"}
        assert "client-a" in out["message"]
        assert "needs a new Google sign-in" in out["message"]
        assert out["message"].endswith("Re-run with confirm=true to proceed.")

    async def test_confirm_removes_only_that_account(self, fake_accounts_home):
        _write_accounts(fake_accounts_home, {
            "a": "accounts/a/token.json", "b": "accounts/b/token.json"})
        others = {k: v for k, v in _snapshot(fake_accounts_home).items()
                  if k != "accounts/accounts.json" and not k.startswith("accounts/a/") and k != "accounts/a"}
        out = await gsc_remove_account("a", confirm=True)
        assert out == "Account 'a' removed. 1 account(s) remaining."
        after = _snapshot(fake_accounts_home)
        after.pop("accounts/accounts.json")
        assert after == others
        assert _listed(fake_accounts_home) == {"b"}

    @pytest.mark.parametrize("absolute", [False, True])
    async def test_legacy_alias_loses_its_default_folder_token(self, fake_accounts_home, absolute):
        path = "accounts/default/token.json"
        if absolute:
            path = str(fake_accounts_home / path)
        _write_accounts(fake_accounts_home, {"legacy": path, "b": "accounts/b/token.json"})
        out = await gsc_remove_account("legacy", confirm=True)
        assert out == "Account 'legacy' removed. 1 account(s) remaining."
        assert not (fake_accounts_home / "accounts" / "default").exists()
        assert (fake_accounts_home / "accounts" / "b" / "token.json").exists()
        assert _listed(fake_accounts_home) == {"b"}

    @pytest.mark.parametrize("path", [
        "elsewhere/token.json",
        "accounts/../elsewhere/token.json",
        "accounts/token.json",
        "accounts/group/a/token.json",
    ], ids=["outside", "dot-dot", "accounts-root", "nested"])
    async def test_token_not_in_its_own_account_folder_is_left_and_reported(self, fake_accounts_home, path):
        _write_accounts(fake_accounts_home, {"a": path, "b": "accounts/b/token.json"})
        out = await gsc_remove_account("a", confirm=True)
        token = (fake_accounts_home / path).resolve()
        assert token.read_text() == "fake-token-a"
        assert (fake_accounts_home / "accounts" / "b" / "token.json").exists()
        assert "NOT deleted" in out and str(token) in out
        assert "removed" not in out and "fake-token" not in out
        assert _listed(fake_accounts_home) == {"b"}

    @pytest.mark.parametrize("link", ["folder", "file"])
    async def test_symlink_never_leads_outside(self, fake_accounts_home, link):
        _write_accounts(fake_accounts_home, {"a": "elsewhere/token.json"})
        outside = fake_accounts_home / "elsewhere"
        folder = fake_accounts_home / "accounts" / "a"
        if link == "folder":
            folder.symlink_to(outside)
        else:
            folder.mkdir()
            (folder / "token.json").symlink_to(outside / "token.json")
        manifest = fake_accounts_home / "accounts" / "accounts.json"
        manifest.write_text(manifest.read_text().replace("elsewhere/", "accounts/a/"))
        out = await gsc_remove_account("a", confirm=True)
        assert (outside / "token.json").exists()
        assert "NOT deleted" in out and "removed" not in out

    @pytest.mark.parametrize("a,b", [
        ("accounts/shared/token.json", "accounts/shared/token.json"),
        ("accounts/shared/a.json", "accounts/shared/b.json"),
        ("accounts/a/token.json", "accounts/a/b/token.json"),
    ], ids=["same-file", "same-folder", "nested"])
    async def test_shared_token_is_left_and_reported(self, fake_accounts_home, a, b):
        _write_accounts(fake_accounts_home, {"a": a, "b": b})
        out = await gsc_remove_account("a", confirm=True)
        assert (fake_accounts_home / a).exists() and (fake_accounts_home / b).exists()
        assert "NOT deleted" in out and "also used by: b" in out and "removed" not in out
        assert _listed(fake_accounts_home) == {"b"}

    async def test_alias_folder_holding_another_accounts_token_is_kept(self, fake_accounts_home):
        _write_accounts(fake_accounts_home, {
            "a": "accounts/default/token.json", "b": "accounts/a/token.json"})
        out = await gsc_remove_account("a", confirm=True)
        assert out == "Account 'a' removed. 1 account(s) remaining."
        assert not (fake_accounts_home / "accounts" / "default").exists()
        assert (fake_accounts_home / "accounts" / "a" / "token.json").read_text() == "fake-token-b"

    async def test_failed_delete_keeps_the_entry(self, fake_accounts_home, monkeypatch):
        _write_accounts(fake_accounts_home, {"a": "accounts/a/token.json"})
        monkeypatch.setattr(gsc_server.shutil, "rmtree", MagicMock(side_effect=PermissionError("no")))
        out = await gsc_remove_account("a", confirm=True)
        assert out.startswith("Error: PermissionError")
        assert _listed(fake_accounts_home) == {"a"}

    @pytest.mark.parametrize("kwargs", [{}, {"confirm": True}])
    async def test_bad_aliases_answer_as_before(self, fake_accounts_home, kwargs):
        _write_accounts(fake_accounts_home, {"a": "accounts/a/token.json"})
        before = _snapshot(fake_accounts_home)
        assert await gsc_remove_account("../a", **kwargs) == (
            "Invalid alias: Alias must be lowercase alphanumeric and hyphens, "
            "starting with a letter or digit.")
        assert await gsc_remove_account("nope", **kwargs) == (
            "Account 'nope' not found. Available accounts: a")
        assert _snapshot(fake_accounts_home) == before

    async def test_description_and_schema_state_the_guard(self):
        tools = {t.name: t for t in await gsc_server.mcp.list_tools()}
        assert len(tools) == 42
        tool = tools["gsc_remove_account"]
        assert tool.description.startswith(
            "Destructive: removes a Google account and its stored sign-in. Requires confirm=true; "
            "without it, returns what would be removed and changes nothing.")
        assert tool.inputSchema["properties"]["confirm"]["default"] is False
        assert tool.inputSchema["required"] == ["alias"]
