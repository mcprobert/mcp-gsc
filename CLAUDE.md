# GSC MCP Server

Google Search Console MCP server — forked from [AminForou/mcp-gsc](https://github.com/AminForou/mcp-gsc).

## Quick Start

```bash
uv venv .venv
uv pip install -r requirements.txt
.venv/bin/python gsc_server.py
```

## Architecture

Single-file FastMCP server (`gsc_server.py`) with 42 tools covering:

- **Properties**: `gsc_list_properties`, `gsc_add_site`, `gsc_delete_site`, `gsc_get_site_details`
- **Search Analytics**: `gsc_query` (raw passthrough), `gsc_get_search_analytics`, `gsc_get_advanced_search_analytics`, `gsc_compare_search_periods`, `gsc_get_search_by_page_query`, `gsc_get_performance_overview`
- **Landing pages**: `gsc_get_landing_page_summary`, `gsc_compare_periods_landing_pages`
- **Analysis (v1.5.0)**: `gsc_page_query_profile`, `gsc_brand_split`, `gsc_striking_distance`, `gsc_movers`, `gsc_cannibalisation`, `gsc_recrawl_worklist`
- **UI exports + sitemaps (v1.5.0)**: `gsc_load_ui_export`, `gsc_query_ui_export`, `gsc_sitemap_diff`
- **URL Inspection**: `gsc_inspect_start` + `gsc_inspect_status` (async jobs), `gsc_inspect_url_enhanced`, `gsc_batch_url_inspection`, `gsc_check_indexing_issues`
- **Sitemaps**: `gsc_get_sitemaps`, `gsc_list_sitemaps_enhanced`, `gsc_get_sitemap_details`, `gsc_submit_sitemap`, `gsc_delete_sitemap`, `gsc_manage_sitemaps`
- **Account Management**: `gsc_list_accounts`, `gsc_whoami`, `gsc_add_account`, `gsc_remove_account`, plus the deprecated `gsc_get_active_account` and `gsc_switch_account`
- **Screaming Frog bridge**: `gsc_load_from_sf_export`, `gsc_query_sf_export`
- **Meta**: `gsc_health_check`, `gsc_get_creator_info`

The count is asserted nowhere in code — if you add or remove a tool, update
this line and the README's "Available Tools" section together.

## Auth

Uses OAuth 2.0 (Desktop app flow). Set `GSC_OAUTH_CLIENT_SECRETS_FILE` env var to point at your `client_secrets.json`. On first run, opens browser for Google login; caches the token under `GSC_STATE_DIR` (see below) — since v1.3.0 it is *not* written next to the script.

Service-account auth is also supported: set `GSC_CREDENTIALS_PATH` and `GSC_SKIP_OAUTH=true`. Note that alias-routed calls never fall back to it (see Auth safety below).

### State location (`GSC_STATE_DIR`, v1.3.0)

OAuth tokens and the multi-account manifest live under `GSC_STATE_DIR`
(env var; defaults to `~/.config/gsc-mcp`), **not** next to the script.
This keeps per-user credentials off a shared code volume and survives a
non-editable install (where `SCRIPT_DIR` becomes the venv's
`site-packages`). `TOKEN_FILE` and `ACCOUNTS_DIR` derive from it; manifest
`token_file` entries are relative and resolve against `GSC_STATE_DIR`.

On first run, `_migrate_state_dir` copies legacy on-script-dir `accounts/`
or `token.json` into `GSC_STATE_DIR` if the state dir is empty (copy, not
move — preserves logins without forcing re-auth). It reads `SCRIPT_DIR` at
call time, so it is a no-op post-install and stays test-isolated.

### Multi-Account Support (v1.2.0 — agent-first)

Multiple Google accounts are supported for agency workflows. Tokens are stored per-account under `$GSC_STATE_DIR/accounts/`:

```
$GSC_STATE_DIR/accounts/          # default: ~/.config/gsc-mcp/accounts/
  accounts.json          # manifest: alias → token path, email, timestamps
  client-a/token.json
  client-b/token.json
```

**Routing is per-call, not stateful.** Every tool that takes `site_url`
auto-resolves which configured account serves that property. The
"active account" concept has been removed — it was the source of two
production incidents (silent reset on MCP restart; race between
concurrent agents). The server caches each alias's property set
in-memory (tri-state: `never | ok | error`), lazy-loaded with a
per-alias `asyncio.Lock` to avoid redundant discovery calls.

Resolution rules (see `_resolve_account` in `gsc_server.py`):

- **Explicit `account_alias`:** use it directly; raises
  `ACCOUNT_SITE_MISMATCH` if the alias lacks access to `site_url`.
- **No alias + 1 candidate:** use it (only when every other alias is
  `state=="ok"` and known-negative — a transient discovery failure
  surfaces `ACCOUNT_RESOLUTION_INCOMPLETE`, not a false unique match).
- **No alias + >1 candidates:** `AMBIGUOUS_ACCOUNT` + `alternatives`.
- **No alias + 0 candidates + no errors:** one force-refresh retry,
  then `NO_ACCOUNT_FOR_PROPERTY`.
- **Empty manifest:** `NO_ACCOUNTS_CONFIGURED`.

`gsc_add_site` uses a different code path (cannot verify a property
that isn't yet in GSC): explicit alias is used as-is; no alias + one
account auto-picks; no alias + multiple accounts returns
`AMBIGUOUS_ACCOUNT`.

**Stale-positive 403 recovery** (auto-resolved path only): if a tool
gets a 403 back from Google, the resolver invalidates that alias's
cache and re-resolves once — catching the case where a user revoked a
property's access after the cache was warmed. Explicit-alias callers
do NOT retry (caller chose that credential). `gsc_delete_site`
(v1.7.0) and the sitemap deletes (v1.8.0) never retry on another account:
they return the 403 and only invalidate the refused alias's cache.

**Account tools:**
- `gsc_list_accounts(include_properties=False)` — show configured
  accounts. `include_properties=True` also returns each account's
  `properties[]` list; default False for privacy + speed.
- `gsc_whoami(site_url)` — diagnostic: show which account auto-
  resolves for a property without making a real GSC call.
- `gsc_add_account(alias)` — authenticate a new Google account via
  browser OAuth. Alias `default` is reserved and will be rejected.
- `gsc_remove_account(alias, confirm=False)` — delete an account and the
  token its manifest entry names (which may not be in `accounts/<alias>/`).
  Needs `confirm=True` (v1.9.0).
- `gsc_switch_account(alias)` — **DEPRECATED (v1.2.0)**: returns
  `ok:false, error_code:DEPRECATED_TOOL`. Slated for removal in a
  future release.
- `gsc_get_active_account()` — **DEPRECATED (v1.2.0)**: use
  `gsc_whoami(site_url=...)` instead.

**Auth safety.** The resolver and every routed tool use
`_build_service_noninteractive`, which:

- NEVER launches browser OAuth (would wedge the stdio subprocess).
- NEVER deletes a token file on refresh failure.
- NEVER falls back to service-account credentials for an alias-routed
  call (would be a confused-deputy bug).

Interactive OAuth is only triggered by `gsc_add_account`.

**Migration (v1.1.x → v1.2.0):** On first start, if the manifest
contains alias `default`, it is renamed in-place to `legacy`
(`legacy_<timestamp>` on collision). The underlying token file path
stays put — only the user-visible alias changes. Legacy bare
`token.json` next to the script is copied to
`accounts/legacy/token.json` with alias `legacy`. The `active_account`
field is dropped on first save.

## Execution, windows and inspection (v1.4.0)

- **Every Google call goes through `_gsc_execute`** (async, in a worker
  thread) or `_gsc_execute_sync` (already in a thread): retries 429 / 5xx /
  timeouts / connection resets with jittered backoff, never a spent daily
  quota or a caller error, and sleeps a `Retry-After` only up to 10 s. Never
  call `.execute()` on the event loop — a blocked loop can't answer
  `gsc_inspect_status` or pings.
- **Search Analytics goes through `_sa_run`** (validation, window,
  pagination, client-side sort, freshness markers, totals honesty). The API
  orders rows by clicks (by date when grouped by date) and has no `orderBy`
  field; any other order must be sorted client-side over the full result.
- **Dates are Pacific Time** (`_today_pt`). `days=N` = the last N days of
  final data, ending on `_latest_final_date` (a cached `dataState=all`
  probe: `first_incomplete_date − 1`). The API reference names the
  metadata fields in snake_case; `_response_metadata` accepts both cases.
- **State store** `$GSC_STATE_DIR/gsc-state.sqlite`: the 6-hour inspection
  cache and the quota ledger, shared by every process and login. Rollback
  journal, not WAL. The ledger reserves before every outbound inspection
  attempt; Google's quota error is identical for every limit, so the ledger
  decides daily vs per-minute.
- **Per-site config** (v1.5.0) `$GSC_STATE_DIR/site-config.json`, keyed by
  `site_url`: `brand_terms`, `login_terms`, `ctr_curve`, `exclude_urls`.
  Client data — never commit it or put client terms in code or tests.
- **Live HTTP** (v1.5.0) only through `_safe_fetch`: in-property hosts,
  public addresses (resolved and connected peer), no redirect following,
  size caps. Callers make a control request (`_control_ok`) first.
- **UI-export SQL** (v1.5.0) is SQLite, read-only by construction (see
  `_build_ui_session`). Do not swap in DuckDB without locking off its file
  access (`read_csv`, `COPY`).
- **Test seams** (`tests/conftest.py`): `_retry_sleep` / `_async_retry_sleep`
  are no-ops, `_today_pt` is frozen at 2026-09-28, `_latest_final_date`
  returns 2026-09-25 without a call (opt out with
  `@pytest.mark.real_freshness`), `_state_db_path` is in `tmp_path`,
  `_clone_service` is the identity, and `_live_discovery_enums` never hits
  the network.

## Git Remotes

- `origin` — `mcprobert/mcp-gsc` (our fork, primary development)
- `upstream` — `AminForou/mcp-gsc` (original repo, for cherry-picking bug fixes)

## MCP Config

Claude Code resolves MCP servers with **local scope outranking project scope
(`.mcp.json` in the repo root), which outranks user scope (`~/.claude.json`).**
So a `.mcp.json` here will override any user-scope server of the same name —
e.g. a centrally managed `gsc` — for any session started in this repo **or in a
directory under it** (discovery walks up from the working directory), and it
wins even when the project file has gone stale. Claude Code normally asks before
enabling a project-scope server, but the approval is remembered per project, so
a file later rewritten under an already-approved name — or a checkout with
`enableAllProjectMcpServers` turned on — takes effect with no prompt at all.
Pick one of two deployment models rather than mixing them:

**(i) Centrally managed / user scope.** Keep no `.mcp.json` in the repo. Leave a
marker so `scripts/setup_user_env.sh` never recreates one:

- `.mcp.json.disabled-shared-tree` in the repo root — this checkout only.
  Create it **empty**: it is a flag, not a place to park a config. To keep a
  retired config for reference, archive it under some other name — renaming one
  onto the marker leaves a live config wearing a filename that reads "disabled",
  and the restore gesture (`mv` it back) then removes the opt-out at the same
  time. It is also git-ignored, so `git clean -fdx` removes it; prefer the
  marker below as the durable one.
- `.disable-mcp-project-configs` in the directory *containing* your checkouts —
  survives a re-clone and a `git clean` because it lives outside the repo, and
  covers every checkout beside it **whose setup script honours it** (this one
  does; a sibling project's may not).

`GSC_SETUP_NO_MCP_JSON=1` suppresses the step for a single run.

**(ii) Per-user portable.** Run `scripts/setup_user_env.sh`, which writes a
`${HOME}`-based `.mcp.json` (see README, "Shared network volume (multi-user)").
`claude-config-template.json` at the repo root is the same content by hand, for
this model only — copying it to `.mcp.json` bypasses the markers entirely, so do
not do that on a centrally managed host.

Claude Desktop reads `~/Library/Application Support/Claude/claude_desktop_config.json`
and does **not** expand `${HOME}` — use absolute home paths there.

Since v1.3.0 the generated config sets both `GSC_STATE_DIR` and
`GSC_OAUTH_CLIENT_SECRETS_FILE`, and OAuth state is resolved relative to
`GSC_STATE_DIR`, so neither normally needs hand-editing.

If either marker above is present, this checkout is deliberately running against
a centrally managed config — find out why before re-enabling anything.

## Dependencies

Python 3.11+ (pinned in `.python-version`). Key deps: `mcp`, `google-api-python-client`, `google-auth`, `google-auth-oauthlib` (`oauth2client` was dropped in v1.3.0). Everything added in v1.4.0 is stdlib (`sqlite3`, `zoneinfo`); v1.5.0 adds `httpx` (live fetches) and `openpyxl` (XLSX exports).

`uv.lock` is the source of truth for a rebuild and pins what production runs
(`mcp` 1.3.0 — the code relies on 1.3.0's FastMCP internals, see the
handshake-version note in `gsc_server.py`). After changing dependencies, run
`uv lock` and check that `uv sync --frozen --no-dev` into a scratch venv
reproduces the deployed package set before promoting. Moving `mcp` past 1.3.0
is a separate, tested change (FastMCP's structured-output wrapping changed
in later releases; `tests/test_envelope_annotations.py` guards one part of it).

## Response envelope convention

Every tool's JSON output follows a flat top-level envelope — no `result:`
wrapper. These invariants hold across the server:

1. **Success spine:** `{ok: true, tool: str, ..., meta: {...}}`.
2. **Error spine (v1.2.0):** `{ok: false, error: str, error_code: str,
   hint: str, retryable: bool, retry_after?: int, tool: str}`.
   Built via `_make_error_envelope` / `_http_error_envelope`.
   - `error_code`: stable enum from the `ErrorCode` class in
     `gsc_server.py`. Agents branch on this, not the `error` string.
   - `retryable`: "is retrying the identical request likely to
     succeed?" Derived from `_RETRYABLE_CODES` when omitted. Agents
     that auto-retry should key off this field.
   - Per-code extras may be present: `alternatives: [alias,...]` for
     `AMBIGUOUS_ACCOUNT` / `ACCOUNT_SITE_MISMATCH`, `site_url: str`
     for routing failures, `replacement: {tool, example}` for
     `DEPRECATED_TOOL`.
   - HTTP-derived envelopes (v1.4.0) add `http_status`, `google_reason`
     and, when the call went through `_gsc_execute`, `step` and
     `attempts`. v1.4.0 codes: `QUOTA_EXHAUSTED` (daily quota spent;
     `retry_after` = seconds to PT midnight; not retryable), `TIMEOUT`
     (retryable), `JOB_NOT_FOUND` (unknown/evicted inspection job).
   - `CONFIRMATION_REQUIRED` (v1.7.0, not retryable): `gsc_delete_site`,
     or since v1.8.0 `gsc_delete_sitemap` or
     `gsc_manage_sitemaps(action="delete")`, was called without
     `confirm=True`, so nothing was removed. Adds `category: "policy"`,
     `message` and `details: {site_url, account_alias}` (plus
     `sitemap_url` for a sitemap); the message asks for `confirm=true`
     with that `account_alias`. Since v1.9.0 `gsc_remove_account` does the
     same, with `details: {account_alias}`. Always JSON; these tools' other
     errors stay markdown.
3. **Tabular tools** (analytics family, `gsc_get_sitemaps`,
   `gsc_list_sitemaps_enhanced`, `gsc_compare_search_periods`,
   `gsc_batch_url_inspection`) use the
   `columns + rows + row_count + truncated + truncation_hint + meta`
   skeleton, emitted by `_format_table`.
4. **Domain-shaped tools** (landing pages, SF bridge, single-URL
   inspection, site details) return `{ok, tool, ...domain_fields, meta}`
   directly — the payload is tree-shaped, not a table.
5. **`response_format`** is `markdown` (default) | `json` on most tools,
   plus `csv` where tabular. Markdown / CSV return a `str`; JSON
   returns a `dict`.

House conventions for numeric fields:

- **Percentages** are raw float ratios (`-0.5353` = −53.53%). Callers
  format for display. `_format_table`'s `"pct"` column type formats them
  for markdown only; since v1.4.0 CSV cells are raw values, and the CSV
  formula guard applies to string columns only.
- **Positions** are 1-indexed floats. Absent data is `null`, never `0`
  — `0` would falsely imply "ranked first" (see compare_search_periods F4).
- **Counts** are ints. String coercion from the Google API is handled
  defensively at the tool boundary (see sitemap `indexed_urls` F7).

When you add a new tool, route JSON through `_format_table` when
tabular; otherwise emit a flat dict that satisfies the success spine
above. Always include `tool` and `meta` so downstream code can identify
the payload without inspecting keys.

**Coverage (v1.6.0).** A tool that samples, caps, pages or skips anything
must put `coverage` in `meta` — `_coverage(checked, of, unit)` (``of=None``
when the total is unknown) or `_coverage_rollup({...})` for several parts —
so a partial result can never read as the whole answer. Engine-based tools
get it from `_sa_meta` automatically.

**FastMCP return-type gotcha.** `@mcp.tool()` functions must declare
`-> Any` (or have no return annotation). Any generic type triggers
FastMCP's structured-output path, which wraps the payload in
`{result: {...}}` at the protocol boundary — breaking flat-envelope
consistency for consumers even though the source returns a flat dict.
Traps include `-> Dict[str, Any]`, `-> list[...]`, and `-> Optional[T]`
/ `-> Union[...]` (the FastMCP docstring at `func_metadata.py:212`
lists "list, dict, Union, etc." as the wrapping set). Safe annotations:
`-> Any`, `-> str`, `-> int`, `-> bool`, or no annotation. Verified
against `mcp/server/fastmcp/utilities/func_metadata.py:121-131`
(the `wrap_output` branch). `tests/test_envelope_annotations.py` pins
the rule — any generic annotation triggers a CI failure with a
pointer back to this section.

## Telemetry + stderr channel

Stdio transport reserves **stdout** for JSON-RPC. All telemetry
(`_log`, `_instrument`) writes JSONL to **stderr**. When you launch
`gsc_server.py` as a subprocess, capture stderr separately if you
want the telemetry stream; mixing stderr into stdout will corrupt
the MCP protocol.

Telemetry is opt-in via `GSC_MCP_TELEMETRY=1`. When enabled, the
`tool_enter` events include initial fields like `site_url` and
`page_url` so operators can correlate performance with the GSC
property being queried. These URLs are already in the API requests
being observed — treat them as business-sensitive but not secret.
**Never** pass OAuth tokens, client secrets, or API keys as
`initial_fields` to `_instrument` (they would be `repr()`-ed via
`default=str` in `json.dumps` and land in log aggregators).
