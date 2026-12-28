# Changelog

All notable changes to this fork are documented here.
Dates are ISO-8601. Pre-1.0 minor bumps may include behaviour-breaking
changes; see `audit/03-remediation-plan.md` for the multi-tranche plan
these releases are executing against.

## [1.9.0] — 2026-12-28 — account removal needs `confirm=true`; MCP SDK 1.30.0

### Changed (breaking)

- **`gsc_remove_account` now requires `confirm=true`.** It used to delete an
  account and its stored Google sign-in in one call, and getting it back needs
  a new sign-in. Without `confirm=true` it now changes nothing and returns the
  same `CONFIRMATION_REQUIRED` JSON error as the other delete tools, naming the
  account. Callers that remove accounts must add the flag. The messages for an
  invalid or unknown alias are unchanged.

### Fixed

- **Removing an account no longer leaves its token behind.** Only
  `accounts/<alias>/` was deleted, so an account whose token is stored
  elsewhere (alias `legacy`, renamed from `default` by the v1.2.0 migration,
  keeps `accounts/default/token.json`) was reported as removed while its token
  stayed on disk. The token named in the manifest is now removed too.
- A folder is deleted only if it is directly inside the accounts folder and no
  other account's token is in it. If the token has to stay for either reason,
  the result says so and gives its path.

### Dependencies

- **MCP SDK moved from 1.3.0 to 1.30.0** (`mcp>=1.30.0,<2`). Tool names,
  descriptions and result text are unchanged: the newer SDK's
  `outputSchema`, `structuredContent` and indented JSON are switched off in
  one place. The SDK also brings in `pydantic` 2.14.4 (from 2.10.6),
  `jsonschema`, `pyjwt`, `cryptography` and `python-multipart`, and what they
  need. What does differ:
  - A text argument that looks like JSON stays text. `"123"` or `"true"`
    used to be refused for a text parameter and now works. In the other
    direction, a number parameter no longer accepts `"true"`, `"false"` or
    (whole numbers) `"1e2"` sent as text, and a yes/no parameter no longer
    accepts `"1.0"` sent as text.
  - The `filter_groups` parameter of `gsc_query` and
    `gsc_get_advanced_search_analytics`, and `filter` of
    `gsc_query_sf_export`, now say `additionalProperties: true` in the input
    schema. That was already the meaning.
  - The help link at the end of an argument error names pydantic 2.14, not
    2.10.
- Added a stored copy of `tools/list` and of 1.3.0's results as contract
  tests over stdio.

## [1.8.0] — 2026-12-28 — sitemap deletion needs `confirm=true`

### Changed (breaking)

- **`gsc_delete_sitemap` and `gsc_manage_sitemaps(action="delete")` now
  require `confirm=true`.** Both used to remove a sitemap in one call. It can
  be submitted again, but its submission history is lost. Without
  `confirm=true` they now resolve the account, make no sitemap call, and
  return the same `CONFIRMATION_REQUIRED` JSON error as `gsc_delete_site`,
  naming the site, the sitemap and the account. Callers that delete sitemaps
  must add the flag. The other `gsc_manage_sitemaps` actions ignore it.
- After a 403, a sitemap delete also clears the refused account's cached
  property list, so the next call looks the account up afresh. As before, it
  never moves to another account.
- The success message now names the account that was used. The "Sitemap not
  found" message and the other errors are unchanged.

## [1.7.0] — 2026-12-28 — `gsc_delete_site` needs `confirm=true`

### Changed (breaking)

- **`gsc_delete_site` now requires `confirm=true`.** It used to remove a
  property in one call, with nothing to stop a mistaken or mis-targeted one,
  and a removed client property often has to be re-added and re-verified by
  the client. Without `confirm=true` it now resolves the account as a real
  call would, removes nothing, and returns a JSON error with
  `error_code: "CONFIRMATION_REQUIRED"` naming the site and the account, and
  asking for `confirm=true` with that `account_alias`. Callers that delete
  sites must add the flag.
- **A delete never moves to another account.** After a 403, `gsc_delete_site`
  used to look the property up again and could delete it through a different
  account. It now uses one account only and returns the 403. It also clears
  that account's cached property list, so the next call looks the account up
  afresh. Other tools keep their retry.
- The success message now names the account that was used. The 404 message and
  the other errors are unchanged.

## [1.6.2] — 2026-12-28 — bound the MCP SDK below 2.0

No behaviour change: the server code is identical to 1.6.1.

### Fixed

- **The `mcp` requirement had no upper bound.** The MCP Python SDK 2.x
  removed `mcp.server.fastmcp`, which `gsc_server.py` imports, so any install
  that did not use `uv.lock` could pick up 2.x and fail at import.
  `pyproject.toml` and `requirements.txt` now say `mcp>=1.3.0,<2`. The locked
  version stays 1.3.0, and no other pin changes.

## [1.6.1] — 2026-09-29 — packaging and documentation

No behaviour change: the server code is identical to 1.6.0.

### Fixed

- **`uv.lock` was stale.** It still recorded this package as 0.1.0 and
  predated `httpx` / `openpyxl`, so a frozen rebuild (`uv sync --frozen`)
  would have silently dropped `openpyxl` and broken XLSX UI-export import.
  Regenerated, keeping every pin production runs (`mcp` 1.3.0,
  `google-api-python-client` 2.163.0, `httpx` 0.28.1, `openpyxl` 3.1.5, …);
  a frozen sync now reproduces the production package set exactly, minus
  the unused `mcp[cli]` extras (`rich`, `typer`, `shellingham`,
  `markdown-it-py`, `mdurl`, `pygments`) the old lock carried.
- **The `mcp` floor was wrong.** `pyproject.toml` / `requirements.txt` said
  `mcp>=1.6.0` (since 1.3.0, with no recorded reason) while the server has
  always been deployed and tested on `mcp` 1.3.0 and relies on 1.3.0's
  FastMCP internals (the handshake-version fix). The floor is now
  `mcp>=1.3.0`, matching what runs.

### Documentation

- README: current version up front; the "Available Tools" table now lists
  all 42 tools (seven were missing: `gsc_get_advanced_search_analytics`,
  `gsc_compare_search_periods`, `gsc_list_sitemaps_enhanced`,
  `gsc_get_sitemap_details`, `gsc_delete_sitemap`, `gsc_manage_sitemaps`,
  `gsc_get_creator_info`); the feature list and example prompts cover the
  1.4–1.6 tools.

## [1.6.0] — 2026-09-29 — coverage everywhere, sitemap redirect classification

### Added

- **Coverage on every result that samples, caps, pages or skips.** A
  `coverage` block — `checked` N `of` M (null when the total is unknown),
  `unit`, `partial`, and a one-line `summary` — in `meta` of every analytics
  tool (from the engine: rows returned of rows that exist), the comparison
  tools (per period plus rows shown), movers (gainers/losers shown),
  cannibalisation and striking distance (shown vs qualifying), inspection
  status (inspected and shown), the recrawl worklist (URLs classified) and
  UI-export SQL (rows returned). Markdown output prints a `Coverage:` line
  when partial. Prompted by a sitemap check that reported "4 redirects" from
  40 of 591 URLs with nothing saying so.
- **`gsc_sitemap_diff` states coverage up front** (`partial`, `coverage`
  before any counts; a warning naming the next `check_offset`), and
  **classifies each redirect** after following it hop by hop (≤ 5 hops,
  loops detected, paced): `equivalent`, `hub` (/, /blog, /events, /about,
  plus — not instead of — the site config's `hub_paths` / `hub_regex`),
  `chain` (more than one hop) or `unverified` (the destination could not be
  fetched, so it might redirect again). Coverage counts redirects with a
  verified destination, excludes refused and rate-limited URLs from
  "live-checked", and counts sitemap documents left unread. Rows carry `final_url`, `hops`, `chain` and `target_status`;
  `redirect_summary` counts each class.
- **`cms_state` hook** on `gsc_sitemap_diff`: a CMS-aware caller passes
  `{url: state}`; redirect rows gain `cms_state` and
  `published_but_redirected` (a published page behind a redirect rule stays
  in a CMS-generated sitemap).
- Site config keys `hub_paths` and `hub_regex`.

### Notes for agents (also in the README)

- `days=N` means the last N days of final data (Pacific Time), since 1.4.0.
- UI exports use the account's date locale — often day-first; periods are
  parsed from the column headers into `meta`.
- The Generative AI features export has pages only: no queries, no clicks.
- The Indexing API cannot request indexing for normal pages.
- Full-sitemap liveness sweeps go through `gsc_sitemap_diff` only; bursts
  against Cloudflare-fronted sites trigger bot challenges.

### Tests

- 578 passing (9 new).

## [1.5.1] — 2026-09-28 — live checks that survive a CDN

### Fixed

- **Rate-limited and bot-checked URLs were reported as broken.** A full
  `gsc_sitemap_diff` over a ~600-URL sitemap at 8 parallel fetches tripped the
  CDN: a third of the URLs came back 429 and were listed under "other", as if
  the pages were broken. Now:
  - a 429/503 is backed off and retried (Retry-After honoured up to 10 s);
  - a CDN bot-check page ("Checking browser", `cf-mitigated: challenge`) is
    detected and never read as the page's status, and is not retried;
  - URLs still limited or challenged are listed as
    `sitemap_urls_unchecked_rate_limited` (not checked, not broken), with a
    warning; the control request and sitemap fetches use the same logic.
- **The fetcher now connects in the OS's address order** (RFC 6724, usually
  IPv6 first), as a normal client does; it had sorted the validated addresses,
  which could pin every request to one flagged IPv4 edge.

### Changed

- Politer defaults: 3 workers with 0.3 s between requests per worker, and
  `gsc_sitemap_diff` checks 100 sitemap URLs per call (about 20 s) — page
  through a large sitemap with the new `check_offset`; `next_check_offset`
  says where to continue. `checked.blocked_by_bot_check` counts challenges.

### Tests

- 569 passing (4 new).

## [1.5.0] — 2026-09-28 — analysis tools, recrawl worklist, sitemap diff, UI-export SQL

### Added

- **`gsc_page_query_profile`** — one call per page brief: page total, every
  query sorted by impressions, unattributed (anonymised) share, non-English
  share from a per-query language guess (stopwords/diacritics; a flag, not an
  assertion), brand and login share, machine-query flags and the position
  distribution (1–3, 4–10, 11–20, 21+).
- **Machine-query flags** (shared helper, also in striking distance): a single
  query with more than 50% of the page's impressions at 0 clicks; operator
  strings (`site:`, `+site.`, `%site.`, `inurl:` …); long assistant-style
  prompts (flagged as an AEO signal, never removed); and 10× single-day spikes.
- **`gsc_brand_split`** — branded, non-branded and login clicks/impressions by
  month, ISO week or day. The split runs in the API
  (`includingRegex` / `excludingRegex` on query); `anonymised` is what neither
  pull can see, and shares are of the property total.
- **Per-site config** at `$GSC_STATE_DIR/site-config.json` (untracked; keyed
  by `site_url`): `brand_terms`, `login_terms` (RE2 regexes, OR-ed),
  `ctr_curve`, `exclude_urls`. Per-call arguments override it; the health
  check reports whether a site has one.
- **`gsc_striking_distance`** — pages at average position 4–20 (configurable)
  with enough impressions and, by default, CTR below the expected CTR for
  their position (from `ctr_curve`, else the site's own median CTR by
  position). Each candidate has the gap, the click upside and its top
  queries with flags; ordered by upside.
- **`gsc_movers`** — biggest gainers and losers between two periods (or
  `days=N`) by page or query, ranked by clicks, impressions or position, with
  each row's share of the net change. Both periods fetched in full.
- **`gsc_cannibalisation`** — queries where two or more URLs earn
  impressions, with each URL's position, impressions, clicks and share.
  Jump-link URLs (`page#section`) are merged into their page by default.
- **`gsc_recrawl_worklist`** — which changed URLs Google hasn't picked up:
  crawled before the change, not indexed, or "Page with redirect" while the
  live URL answers 200. Ordered by the last 28 days' clicks, capped at the
  daily manual allowance (default 10), with a paste-ready list. Uninspected
  URLs are inspected in a background job (first call returns `pending`);
  canonical mismatches are listed separately, since Request Indexing does not
  change Google's canonical choice; failed URLs land in `unresolved`, never a
  silent pending. States plainly that the API cannot request indexing.
- **`gsc_sitemap_diff`** — live 200 URLs missing from a sitemap, and sitemap
  URLs that redirect or 404. Reads sitemap indexes (depth ≤ 3, cycle-safe,
  ≤ 50k URLs; only each entry's own `<loc>`, not `image:loc`). URLs from a
  list or a Screaming Frog session. A control request to the home page first:
  if it fails, results are `inconclusive`.
- **Safe live fetcher** (sitemap diff and worklist): http(s) only, hosts
  inside the property only, every resolved address must be public and the
  connection is pinned to the validated address (Host/SNI/TLS keep the
  hostname), so DNS rebinding cannot redirect it; redirects are reported,
  never followed; 10 MB body cap (gzip expansion bounded too); browser user
  agent. An incompletely read sitemap only yields "possibly missing" URLs.
- **`gsc_load_ui_export` / `gsc_query_ui_export`** — load a Search Console UI
  export (`.zip` of CSVs, `.csv`, `.xlsx`), e.g. the Generative AI features
  report, and query it with SQL in the **SQLite dialect** (CTEs, window
  functions). One table per tab plus `meta` (source file, date range, search
  type, filters). Compare exports get `<metric>_a`/`_b` and month aliases
  (`impr_aug`, `clicks_sep`). Read-only by construction: in-memory database,
  `temp_store=MEMORY`, an authorizer allowing only SELECT/READ/FUNCTION,
  `query_only`, no extensions, size limits (20 MB file, 50 zip entries /
  50 MB expanded, 5,000 rows per table — rejected, not truncated), a 5 s
  query timeout. SQLite 3.25+ is required and checked.
  Tested on a real Generative AI features export (Pages, Countries, Devices,
  Filters; impressions only; no Queries tab). Compare-mode period ranges are
  parsed from the column headers — Search Console writes them in the
  account's locale, so day-first vs month-first is decided across all
  headers (`27/08` settles it; if every date is ambiguous only `_a`/`_b`
  aliases are made) — and written to `meta` as `period_a` / `period_b`,
  because the Filters tab records only the first range. Whole-number
  metrics from XLSX are stored as integers.

### Dependencies

- `openpyxl` (XLSX exports) and `httpx` (live fetches; previously only a
  transitive dependency of `mcp`) are now declared.

### Tests

- 565 passing (56 new).

## [1.4.0] — 2026-09-28 — full Search Analytics coverage, honest windows, inspection that finishes

### Added

- **`gsc_query`** — raw `searchanalytics.query` passthrough with every API
  parameter, validated: all seven dimensions (incl. `hour`,
  `searchAppearance`), `type` (incl. `googleNews`), several AND filters with
  all six operators (incl. `includingRegex` / `excludingRegex`, RE2 — so
  `\bsage\b` no longer matches "message"), `aggregation_type`,
  `data_state` (`final` / `all` / `hourly_all`), `fetch_all` pagination (25k
  per call, `max_rows` cap, default 100k), client-side `sort_by`, and
  `save_to_file`. Explicit dates are required. Documented invalid
  combinations (byProperty with page, byProperty for Discover/Google News,
  byNewsShowcasePanel rules, `hour` without `hourly_all`, RE2 lookarounds)
  are rejected up front as `BAD_REQUEST`.
- **Freshness in every analytics response.** `meta` now carries
  `start_date`, `end_date`, `window_days`, `data_state`,
  `latest_final_date` (+ `latest_final_date_source`), `non_final_days`,
  `timezone` (Pacific Time, the API convention), `aggregation_type` as
  returned, `row_count`, `truncated`, `warnings` and `server_version`. The
  latest final date comes from a `dataState=all` probe
  (`first_incomplete_date − 1`), cached for an hour. With `data_state=all`,
  rows on or after `first_incomplete_date` carry `preliminary: true`.
- **Totals honesty.** Any response grouped by `query` makes one extra
  query-less call (same window, filters and aggregation) and reports
  `meta.page_total`, `meta.query_rows_sum` and `meta.unattributed_share`
  (raw ratios; `null` on a zero denominator; a warning, not a clamp, when
  outside [0, 1]). The page-query markdown shows it under the TOTAL row.
- **`gsc_inspect_start` / `gsc_inspect_status`** — async URL-inspection jobs
  with no URL cap: `start` returns a `job_id` at once, `status` returns
  progress and partial results, so a client timeout never kills a batch.
  Bounded concurrency (default 4, max 8), one HTTP client per worker. Every
  result carries verdict, coverage, indexing/robots/fetch states,
  `last_crawl_time`, `crawled_as`, Google vs user canonical with
  `canonical_mismatch`, `sitemaps`, `referring_urls` and rich results.
- **Inspection cache and quota ledger** in `$GSC_STATE_DIR/gsc-state.sqlite`
  (rollback journal; 0666 when the state dir is world-writable). Results are
  cached per URL for 6 hours (`force=true` bypasses; all inspection tools
  share it). Every outbound attempt, retries included, first reserves a unit
  against Google's published per-property limits (2,000/day, 600/minute;
  overridable with `GSC_INSPECTION_DAILY_LIMIT` / `GSC_INSPECTION_MINUTE_LIMIT`)
  in one `BEGIN IMMEDIATE` transaction, so racing processes cannot overspend.
  A spent minute is waited out; a spent day stops cleanly with
  `QUOTA_EXHAUSTED`, keeping partial results.
- **Health check** now also reports `server_version`, `latest_final_date`,
  per-account auth status, the inspection quota estimate, `api_limits` (what
  the API cannot do: AI-features data, request indexing, brand filter, all
  queries) and `unknown_values` — search appearances seen in the last 28 days
  and live discovery-doc enums this server doesn't know, with an
  `ai_features_signal` when a new value looks AI-related.
- **Retries.** Every Google call now goes through one executor that runs off
  the event loop and retries 429, 5xx, timeouts and connection resets with
  jittered exponential backoff (4 attempts). It honours `Retry-After` up to
  10 s and hands longer waits back in `retry_after` rather than sleeping
  through a client's timeout. A spent daily quota and caller errors are never
  retried.
- **Error envelopes** name the failing `step` and `attempts`, plus Google's
  `http_status` and `google_reason`. New codes: `QUOTA_EXHAUSTED` (daily
  quota; `retry_after` = seconds to PT midnight; not retryable), `TIMEOUT`
  (retryable), `JOB_NOT_FOUND`. 502/504 map to `SERVICE_UNAVAILABLE`.
- `save_to_file` (absolute `.csv` / `.json`, symlink-safe, atomic) on
  `gsc_query`, `gsc_get_search_analytics` and
  `gsc_get_advanced_search_analytics`: writes every row, returns row count,
  totals and the first 20 rows.
- New keyword-only parameters: `start_date` / `end_date` / `data_state` on
  every `days=` tool; `days` on both comparison tools; `filter_groups`,
  `aggregation_type`, `fetch_all`, `max_rows` on the advanced tool;
  `sort_by` / `fetch_all` on the page-query tool; `force` on the three
  inspection tools. Positional signatures are unchanged.

### Changed — behaviour (read before relying on `days=`)

- **`days=N` means the last N days of final data**, inclusive, ending on
  `latest_final_date` in Pacific Time — the window the GSC UI shows. It used
  to be N+1 days ending on the server's local "today", so the last 2–3 days
  were always empty. With `data_state=all` the window ends today PT and
  `meta.non_final_days` lists the preliminary days. Ad-hoc `days=N` figures
  shift slightly; explicit-date calls are unaffected. `'today'`,
  `'yesterday'` and `'Ndaysago'` resolve in Pacific Time too.
- **Comparison tools with `days=N`** compare the last N final days with the
  N days before them (equal length, both final); the earlier window keeps its
  existing role (`period1` / `period_a`), so delta signs are unchanged. A row
  missing from a period whose fetch hit its row cap is `null` with
  `absent_reason: "beyond_row_limit"`, not 0; `meta.coverage` says which side
  was truncated. `gsc_compare_periods_landing_pages` now pages through every
  page row (up to `max_rows`) instead of one 25k call.
- The landing-page summary defaults to the last 90 days of final data
  (was `90daysAgo` → `yesterday`).
- **CSV cells are raw values** (ratios as ratios, floats unrounded), and the
  formula-injection guard applies to string cells only, so `-0.53` is a
  number again. Markdown keeps its formatting. CSV gains a `# meta: {json}`
  line and markdown a footer with the unattributed share and any warnings.
- `gsc_get_search_by_page_query` markdown gains a `Window:` line and the
  page-total / unattributed-share lines (also when no query rows come back,
  i.e. every query is anonymised); JSON gains `tool` and `meta`.
- An empty result in `json` mode is now an empty table with `meta` (it was
  a plain "No data" string). Markdown and CSV keep the message.
- Comparison tools report `page_total` / `unattributed_share` per period
  (`meta.period1.totals`, `meta.period2.totals`). When all four explicit
  dates are given they win over `days` (with a warning); a partial set of
  dates is rejected as ambiguous.
- `save_to_file` fetches and writes the full result (every page up to
  `max_rows`), not just the displayed rows; `meta.saved_truncated` says
  whether even that hit the cap.
- The fixed-size inspection tools inspect concurrently and share the cache;
  a quota error now fails the call instead of being buried in one row.
  `gsc_check_indexing_issues` recognises the API's `DISALLOWED` robots state
  (it only matched a non-existent `BLOCKED`).
- `type` replaces the deprecated `searchType` request field.
- OAuth token writes are atomic and keep the file's existing mode (a new
  file is 0666 in a world-writable state dir, else 0600).

### Fixed

- **`sort_by` was ignored.** It was sent as `orderBy`, a field the API does
  not have, so rows came back in clicks order (ties at 0 clicks looked
  alphabetical) while the header claimed otherwise. Sorting is now
  client-side over the full result.
- Six of the seven analytics tools, the fixed-size inspection tools, the
  sitemap tools and the health check made blocking calls on the event loop.
  None do now.

### Tests

- 509 passing (84 new: engine, windows, freshness, totals, sorting,
  pagination, retries, envelopes, token writes, ledger races, cache,
  async jobs, health check). The eval-harness tests still need the
  `anthropic` package.

## [1.3.1] — 2026-09-03 — project-scope config no longer shadows user scope

### Fixed

- **The server reported the MCP SDK's version, not its own.** `FastMCP` does
  not forward a version to the lowlevel `Server` it builds, and that `Server`
  falls back to `pkg_version("mcp")` — so the handshake's `serverInfo.version`
  advertised the SDK version to every client. It read `1.3.0` purely because
  the SDK pin happened to match the old package version, which is why this went
  unnoticed. `gsc_server.py` now sets it from this package's own metadata, so
  `pyproject.toml` is the single source of truth. Best-effort: if the metadata
  is absent (a bare source checkout) startup is unaffected and the previous
  fallback applies.

### Changed

- **`scripts/setup_user_env.sh` no longer writes `.mcp.json` unconditionally.**
  Step 4 is now a no-op when `.mcp.json.disabled-shared-tree` exists in the repo
  root, when `.disable-mcp-project-configs` exists in the parent directory, or
  when `GSC_SETUP_NO_MCP_JSON` is set. Claude Code gives project scope
  precedence over user scope, so on a host where MCP config is managed centrally
  at user scope a re-run of this script would otherwise re-shadow that config
  with a per-user one — pointing at the non-editable venv and separate
  `GSC_STATE_DIR` that steps 2 and 3 maintain, which nothing then reads. Those
  steps are unchanged and still run; only the config that redirects clients to
  them is now suppressed. The parent-directory marker is resolved with `dirname`
  so it works through a symlinked checkout, and lives outside the repo, so it
  survives both a re-clone and `git clean -fdx`. The skip message names which of
  the three triggers fired, and the closing banner no longer suggests pointing
  Claude Desktop at the per-user venv when a marker is in force. No change for a
  checkout with no marker and the variable unset.

## [1.3.0] — 2026-07-06 — mount-independent, multi-user install

Supports running the server from a shared network volume that different
users (or macOS sessions) mount under different names (e.g.
`/Volumes/Whitehat` vs `/Volumes/Whitehat-1`, plus duplicate auto-mounts).
Any absolute `/Volumes/<name>/...` path baked into a client config or a
venv breaks for whoever is on a different mount name — and, uniquely for
this server, OAuth tokens and the multi-account manifest were stored
*next to the script* on the share, so config changes alone could not move
them.

### Added — relocatable state (`GSC_STATE_DIR`)

- `token.json` and the `accounts/` manifest now live under
  `GSC_STATE_DIR` (env var; defaults to `~/.config/gsc-mcp`) instead of
  next to the script. This decouples per-user OAuth state from the shared
  code and survives a non-editable install (where the script itself moves
  into the venv's `site-packages`).
- **Backward-compatible migration.** On first run, if `GSC_STATE_DIR` has
  no state but the legacy on-script-dir `accounts/` or `token.json`
  exist, they are **copied** (never moved — the source may still back
  another user's bare-script install on a different mount). Existing
  logins are preserved; no re-authentication required. Relative
  `token_file` paths in the manifest now resolve against `GSC_STATE_DIR`.

### Added — packaging + per-user setup

- **Proper entry point.** `pyproject.toml` now ships `gsc_server` as a
  top-level module (`py-modules`) with a `gsc-mcp-server` console script
  (`[project.scripts]` → `gsc_server:main`). Launch commands no longer
  carry an on-share `.py` path argument. The prior `packages =
  ["mcp_gsc"]` referenced a directory that did not exist, so
  `pip install .` never produced a working install.
- **`scripts/setup_user_env.sh`** — one-command per-user setup that
  self-locates the repo regardless of mount name and installs everything
  into `$HOME`: a venv at `~/.venvs/gsc-mcp` with the package installed
  **non-editable**, `client_secrets.json` copied to `~/.config/gsc-mcp/`,
  on-share OAuth state migrated, and a portable `.mcp.json` written. It
  smoke-tests that `gsc_server` imports from the venv, not the share.
- **Portable `.mcp.json` / `claude-config-template.json`** — use
  `${HOME}` expansion (supported by Claude Code) plus the console script,
  so a single config resolves per-user with no hardcoded paths.

### Fixed

- `requirements.txt` synced with `pyproject.toml`. Both now list exactly
  the four runtime imports (`google-api-python-client`, `google-auth`,
  `google-auth-oauthlib`, `mcp`). `oauth2client` was dropped — it was
  listed but never imported.

### Note

When the source lives on a network share, set `git config core.fileMode
false` in the clone — SMB/AFP mounts report every file as mode `0755`,
which otherwise shows every tracked file as modified.

439 tests passing (unchanged; three test fixtures updated to pin the new
`GSC_STATE_DIR` alongside the other state-path globals).

## [1.2.2] — 2026-04-19 — gsc_remove_account cleanup + JSON-mode test coverage

Non-breaking patch that closes out the last vestigial active-account
code path and adds regression pins for three JSON-mode paths that the
v1.2.1 review verified by inspection only.

### Changed (behaviour)

- `gsc_remove_account` stripped of all active-account manipulation:
  - No longer checks `manifest["active_account"]` or picks a
    replacement.
  - No longer writes `active_account` back into the manifest
    (any stale field left by a pre-v1.2.2 run is dropped on save).
  - No longer updates the `_active_account` module global.
  - Now invalidates the resolver's property cache for the removed
    alias (belt-and-braces — previously implicit via the next
    resolve).
- Return string: `"Account '<alias>' removed. N account(s)
  remaining."` (or the zero-remaining variant pointing at
  `gsc_add_account`). Removes the misleading "Active account is
  now '<x>'." message that referenced a concept the v1.2.0 refactor
  had already deleted.

### Added (tests)

439 passing (up from 435 at v1.2.1 release; +4 net new).

- `tests/test_list_properties.py::TestJsonModeErrorPaths` — three
  regression pins for JSON-mode error-envelope paths:
  - `test_json_mode_unknown_alias_returns_mismatch_envelope`
  - `test_json_mode_invalid_alias_syntax_returns_bad_request`
  - `test_json_mode_truncated_rows_emit_hint`
- `tests/test_account_tools.py::TestRemoveAccount`:
  - `test_happy_path_sets_new_active` renamed to
    `test_happy_path_returns_remaining_count`; now asserts both the
    new return-string shape AND that the string does NOT resurface
    the dead "active account" concept.
  - `test_happy_path_strips_stale_active_account_field` (new) —
    pin that a pre-v1.2.2 manifest carrying `active_account` sees
    the field dropped on the write.
  - `test_last_account_removal_falls_back_to_legacy` renamed to
    `test_last_account_removal_reports_zero_remaining`; asserts the
    new zero-remaining return message points at `gsc_add_account`.

### Fixed (docs)

- v1.2.1 CHANGELOG entry's `meta` enumeration now lists `limit` and
  `name_contains` alongside the other fields — reviewer-flagged
  understatement corrected in place.

### Deferred

Still scheduled for v1.3.0 (gated on the skill library landing
`account_alias` per-call): hard-removal of `gsc_switch_account`,
`gsc_get_active_account`, the `_active_account` global, and the
legacy OAuth fallback path in `get_gsc_service_oauth`.

## [1.2.1] — 2026-04-19 — Post-analyst review residuals

Non-breaking patch closing out the two residuals the CMO analyst
flagged while verifying v1.2.0 against its acceptance criteria
(nine-for-nine pass; verdict "ship"). The same sweep surfaced a
live production finding — `sc-domain:chaserhq.com` was accessible
from two accounts, and the pre-refactor server silently routed to
whichever won the global-state race. The new `AMBIGUOUS_ACCOUNT`
error caught it on first probe. That's the v1.2.0 refactor's
safety value made real; this patch is cleanup alongside.

### Added

- `gsc_list_properties(response_format="markdown"|"json")`. JSON
  mode emits the standard `_format_table` envelope — `{ok, columns,
  rows, row_count, truncated, truncation_hint, meta}` — with columns
  `account`, `site_url`, `permission` and meta including
  `total_available`, `limit`, `name_contains`, `accounts_queried`,
  `partial_failures`. Every
  other tabular tool already had this; `gsc_list_properties` had
  lagged. Markdown remains the default (back-compat).
- JSON mode always tags rows with `account` for machine-readability,
  even when only one account is queried. Markdown drops the tag in
  the single-account case for human compactness.

### Changed

- `gsc_list_properties` return annotation `-> str` → `-> Any` to
  support the dual-format return. Safe per the FastMCP return-type
  pin in `tests/test_envelope_annotations.py`.
- `gsc_add_account` docstring: removed stale "becomes the active
  account" copy that survived the v1.2.0 refactor; replaced with a
  description of per-call routing and a note that `default` is a
  reserved alias.
- `get_gsc_service_oauth` docstring: removed "active account →
  legacy fallback" wording; clarified this path is now only for the
  interactive `gsc_add_account` OAuth flow (routed tool calls go via
  `_build_service_noninteractive`).

### Out of scope (flagged for later)

- `gsc_remove_account` still contains runtime strings referencing
  "Active account is now '{_active_account}'". That's functional
  code, not docstring cleanup — defer to a targeted modernisation
  pass. The user-facing footprint is zero (no production skill
  reads that string to branch).
- The `_active_account` module global stays. It's still consulted by
  the legacy OAuth fallback in `get_gsc_service_oauth` for
  back-compat reads of older manifests. Removal is a v1.3.0 concern
  alongside the deprecated `gsc_switch_account` /
  `gsc_get_active_account` hard-removal.

### Tests

435 passing (up from 426 at v1.2.0 release; +9 new in
`tests/test_list_properties.py`).

- `tests/test_list_properties.py` (new) — pins R1:
  - `test_json_mode_returns_table_envelope`
  - `test_json_mode_rows_tagged_with_account`
  - `test_json_mode_respects_name_contains_filter`
  - `test_json_mode_single_account_still_tags_rows_for_machine_readability`
  - `test_json_mode_partial_failures_surface_in_meta`
  - `test_json_mode_empty_manifest_returns_no_accounts_configured_envelope`
  - `test_markdown_mode_is_default_and_unchanged` (regression pin)
  - `test_invalid_response_format_returns_validation_string`

## [1.2.0] — 2026-04-19 — Agent-first account resolution (BREAKING)

**Breaking change.** The "active account" concept has been removed.
Every tool that takes `site_url` now auto-resolves which configured
account serves the request from the property itself. Callers that
relied on `gsc_switch_account` sticking across calls will break —
that was the root cause of two production incidents (silent reset on
MCP restart producing 403s; race between concurrent agents
stomping each other's routing decision). The fix is to remove the
state, not to add discipline around managing it.

### New

- `gsc_whoami(site_url=...)` — diagnostic that returns which
  configured account will serve a given property, without making a
  real GSC call. Emits `{resolved_account, alternatives}`; on
  ambiguity, `resolved_account: null` and `alternatives` lists
  candidates.
- `account_alias` keyword-only argument on 19 routed tools
  (search-analytics family, URL inspection family, sitemap CRUD,
  `gsc_health_check`, etc.). Omit for auto-resolve; pass explicitly
  to disambiguate or force a specific account.
- `gsc_list_accounts(include_properties=True)` enriches the listing
  with each account's `properties[]` list and `property_count`.
  Default remains False for privacy + speed.
- `ErrorCode` taxonomy: stable string enum
  (`ACCOUNT_SITE_MISMATCH`, `AMBIGUOUS_ACCOUNT`,
  `NO_ACCOUNT_FOR_PROPERTY`, `ACCOUNT_RESOLUTION_INCOMPLETE`,
  `AUTH_EXPIRED`, `PERMISSION_DENIED`, `QUOTA_EXCEEDED`,
  `DEPRECATED_TOOL`, etc.). Error envelopes gain `error_code: str`
  and `retryable: bool` fields; the stable codes are the canonical
  decision pivot for agents (don't regex the `error` string).
- `_build_service_noninteractive(alias)`: no browser OAuth, no token
  deletion on refresh failure, no service-account fallback. Used by
  the resolver and every routed tool.

### Changed

- `gsc_list_properties(account_alias=None)`: when omitted, lists
  properties across every configured account and tags each row with
  its source account. Pass `account_alias="..."` to restrict.
- `gsc_add_site` uses a different code path (the resolver can't verify
  a property that isn't yet in GSC): explicit alias → used as-is; no
  alias + one account → auto-picks; no alias + multiple accounts →
  `AMBIGUOUS_ACCOUNT`. On success, invalidates that alias's property
  cache so the next read tool sees the new property.
- Error envelope `hint` strings updated to reference `gsc_whoami` /
  `gsc_list_accounts` rather than the deprecated
  `gsc_get_active_account`.
- `gsc_list_accounts` no longer renders an "active" marker.

### Deprecated (removed in v1.3.0)

- `gsc_switch_account(alias)` — returns `{ok:false,
  error_code:"DEPRECATED_TOOL"}`. Still validates `alias` so a typo
  surfaces distinctly. Mutates no state.
- `gsc_get_active_account()` — returns `{ok:false,
  error_code:"DEPRECATED_TOOL"}`. Use `gsc_whoami(site_url=...)`.

### Migration (v1.1.x → v1.2.0)

- Manifest alias `default` → renamed in-place to `legacy` on first
  startup (`legacy_<timestamp>` on collision). Token file path is
  left untouched — no filesystem churn; the alias is a pure
  user-facing label.
- Bare legacy `token.json` next to the script → copied to
  `accounts/legacy/token.json` with alias `legacy` (previously was
  `accounts/default/token.json` with alias `default`). Original
  `token.json` preserved for rollback.
- `active_account` field dropped from the manifest on first save;
  silently ignored on read for back-compat.
- `gsc_add_account("default")` now rejected with `BAD_REQUEST`.

### Safety contract for routed calls

The resolver + `_build_service_noninteractive` enforce three
invariants that the review specifically flagged as regression risks:

1. No service-account fallback on the alias-routed path — would be
   a confused-deputy bug (silently satisfying an alias-routed call
   with different credentials).
2. No browser OAuth in the discovery / routed-call path — would
   wedge an MCP stdio subprocess indefinitely.
3. No token-file deletion on refresh failure — a transient network
   error must not force a full manual re-auth.

`gsc_add_account` keeps the interactive path it has always had; it's
the single tool where a browser prompt is legitimate.

### Resolver cache

In-memory tri-state per alias (`never | ok | error`) — transient
discovery failures do NOT get conflated with "known empty" (that
would convert a 500 into a false `NO_ACCOUNT_FOR_PROPERTY` or
`ACCOUNT_SITE_MISMATCH`). Per-alias `asyncio.Lock` keeps concurrent
refreshes from fighting each other. Stale-positive 403 on the
auto-resolved path triggers one invalidate-and-re-resolve retry.

### Tests

- `tests/test_account_resolution.py` — resolver unit tests (19)
- `tests/test_noninteractive_auth.py` — auth-safety contract (11)
- `tests/test_gsc_whoami.py` — diagnostic tool (4)
- `tests/test_list_accounts_enriched.py` — enrichment shape (8)
- `tests/test_positional_compatibility.py` — keyword-only
  `account_alias` can't clobber old positional args (30)
- `tests/test_403_reresolve.py` — stale-positive recovery (4)
- `tests/test_add_site_special_case.py` — add-site routing (5)
- `tests/test_migration_default_rename.py` — default→legacy (6)
- `tests/test_conftest_shim.py` — loud-failure gate on forgotten test setup (1)

Total: 426 tests passing.

### Pre-release review remediation (F11–F17)

The v1.2.0 diff went through two review passes before cutting the
release. The pre-implementation pass (open-gem `think_deeper`) caught
four regression risks baked into the plan — keyword-only placement,
`gsc_add_site` resolver bypass, error-state false-uniqueness,
service-account fallback — all addressed in the primary implementation.
The post-implementation review caught seven further issues:

- **F11 (High)** `AUTH_EXPIRED` no longer retryable by default. Four
  of five emission sites are strictly non-retryable (corrupt/missing
  token, missing refresh token, expired creds without refresh). Agents
  auto-retrying on these would spin. The one transient site — token
  race between discovery and use in `get_gsc_service_for_site` — opts
  in via `retryable=True` explicitly.
- **F12** `_make_error_envelope` now raises `TypeError` if
  `**extras` overlaps with core envelope fields. Prevents future
  caller bugs that would silently flip `ok=True` on error envelopes.
- **F13** Rewrote a stale comment in `_ensure_property_cache` that
  claimed we preserved a "last-known-good" snapshot on discovery
  failure; in fact we deliberately don't, to avoid confused-deputy
  risk from a revoked property reading as "reachable via stale alias".
- **F14** `_migrate_legacy_state` collision fallback now counter-loops
  (`legacy_<ts>_1`, `_2`, ...) instead of single-shotting the
  timestamp; closes a sub-second race window.
- **F15** `replacement.tool` → `replacement.suggested_tool` in both
  deprecation envelopes, removing the visual collision with the
  envelope-level `tool` field that names the deprecated caller.
- **F16** The conftest shim's legacy fallback now gates on
  identity-matching the original `get_gsc_service`. New tests that
  forget BOTH manifest setup AND the patch surface
  `NO_ACCOUNTS_CONFIGURED` loudly — previously limped through to a
  misleading OAuth-setup error.
- **F17** Two helper docstrings (`_invalidate_property_cache`,
  `_list_configured_aliases`) tightened to emphasise WHY over WHAT
  per the CLAUDE.md steer.

## [1.1.1] — 2026-04-19 — F1 completion + reviewer-note correction

Closes the gap the analyst flagged when re-verifying v1.1.0: six of
seven findings were fully resolved, but F1 (envelope normalisation)
was only partial. Four tools still emitted `{result: {...}}` wrapping
at the MCP protocol boundary while the other 10+ emitted flat JSON.

### Root cause (corrected)

FastMCP auto-detects structured output from the return-type annotation
(`mcp/server/fastmcp/utilities/func_metadata.py:121-131`). Generic
types like `Dict[str, Any]` trigger the `wrap_output` branch which
literally wraps the payload in `{"result": ...}` for structured-content
emission. Tools annotated `-> Any` take the unstructured path and emit
flat JSON via TextContent.

My v1.1.0 CHANGELOG had a reviewer note dismissing the analyst's
"wrapped in `result:`" framing as not reflecting the code. That was
factually right at source level (no `{"result": ...}` string in
`gsc_server.py`) but wrong in substance — FastMCP emits it at the
protocol layer based on return annotations. The analyst was right.
This release closes what F1 should have closed in v1.1.0.

### Fixed

- Flipped five tools from `-> Dict[str, Any]` to `-> Any`:
  `gsc_get_landing_page_summary` and `gsc_compare_periods_landing_pages`
  (analyst-flagged), `gsc_load_from_sf_export` and `gsc_query_sf_export`
  (analyst flagged as unverified; same pattern), plus `gsc_health_check`
  (preemptive — not in the analyst sweep but matches the pattern).
  Consumers of these five move from `{result: {ok, ...payload}}` to
  the flat `{ok, tool, ...payload, meta}` shape that matches every
  other tool.

  *Migration:* only affects consumers using MCP's structured-content
  capability. Consumers reading the text-content path (JSON-parsing
  the TextContent string) were never seeing the `result:` wrapper —
  FastMCP's `convert_result` emits the unwrapped form as text
  regardless. Structured-content consumers: if you were reading
  `out["result"]["ok"]` on any of these, drop the `["result"]` layer.
  Shape inside the payload is unchanged.

### Added

- `tests/test_envelope_annotations.py` — regression guard that
  introspects every `@mcp.tool()`-decorated function and fails if any
  declare a generic return annotation. The existing 323 tests call
  tool functions directly and bypass FastMCP, so they couldn't catch
  this class of bug.

### Docs

- `CLAUDE.md` "Response envelope" section now explicitly names the
  FastMCP return-type rule and links to the source line responsible.

## [1.1.0] — 2026-04-18 — post-refactor review remediation (F1–F7)

Resolves the seven findings from the 2026-04-18 analyst review of the
post-v1.0 token-reduction refactor. No functional regressions were
found in the refactor itself; all seven items were cosmetic or
shape-level drift in the older tools that the refactor hadn't touched.
Three of them are breaking field-type changes in niche fields of three
tools — the minor bump reflects that, with migration notes below.

### Breaking (opt-in: only affects `response_format="json"` consumers)

- **F3 — `gsc_compare_search_periods.rows[].click_pct` → `clicks_pct`**.
  Field renamed and type changed: was a pre-formatted string
  `"-58.3%"` (or `"N/A"`); is now a float ratio (e.g. `-0.583` =
  −58.3%) or `null` when p1 clicks is zero. Display formatting is
  handled by `_format_table`'s `"pct"` column type — markdown/CSV
  callers see the same shape. Brings this tool into alignment with
  `gsc_compare_periods_landing_pages.rows[].clicks_pct`, which was
  already a float ratio.

  *Migration:* if you were reading `click_pct`, rename to `clicks_pct`
  and multiply by 100 for display. `None` replaces the `"N/A"` string.

  *Note:* markdown rendering of `clicks_pct` now shows 2 decimal places
  (e.g. `-58.30%`) instead of 1 (`-58.3%`), since the unified
  `_format_table` `"pct"` column type already used 2 decimals for
  sibling CTR columns in three older tools. Changing it globally to
  1 decimal would regress that rendering; the drift is the lesser
  trade. Consumers reading the JSON float are unaffected.

- **F4 — `gsc_compare_search_periods.rows[].{p1,p2}_position` nullable**.
  When a query is present in one period but absent from the other,
  the missing side's position is now `null` instead of the sentinel
  `0`. GSC positions are 1-indexed — `0` was a lie that naive consumers
  read as "ranked first". `pos_diff` is also `null` when either side
  is null. Clicks and impressions for absent sides remain `0` (zero
  events is truthful; position is not).

  *Migration:* guard position reads with `is not None` before numeric
  comparison or arithmetic.

  *Note:* rows with a present `keys` entry but a missing `position`
  field also resolve to `null` now (previously `0`). In practice GSC
  always populates `position`, so this secondary path is unreachable
  — just aligns the two edge cases under the same null convention.

- **F7 — sitemap URL counts are int, not string**. Both
  `gsc_get_sitemaps.rows[].indexed_urls` and
  `gsc_list_sitemaps_enhanced.rows[].urls` now coerce the GSC API's
  string `submitted` value to an int (or `null` on parse failure /
  missing `web` contents entry), replacing the legacy `"N/A"` sentinel.
  The `errors` and `warnings` columns were already int-coerced;
  this drops the drift.

  *Migration:* numeric comparisons / sorts on these fields now work as
  expected; string comparisons (`x == "673"`) must be updated.

### Added

- **F2 — `response_format="json"` on the URL-inspection family**.
  `gsc_inspect_url_enhanced`, `gsc_batch_url_inspection`, and
  `gsc_check_indexing_issues` now accept `response_format="markdown"`
  (default, byte-equivalent to pre-F2) or `response_format="json"` with
  structured envelopes: nested single-URL payload for `inspect`,
  tabular `rows`+`row_count`+`next_offset` for `batch`, and
  `summary`+`buckets` (where canonical_conflict/fetch_failure carry
  structured entries) for `check`. Programmatic consumers no longer
  need to regex-parse markdown.

  *Incidental fix (not strictly part of F2):* `gsc_check_indexing_issues`
  no longer appends spurious entries to the `fetch_failure` bucket
  when the API omits `pageFetchState`. The pre-F2 guard
  (`if fetch_state != "SUCCESSFUL"`) fired for empty strings too,
  producing lines like `"{url} - "` with no state. The F2 refactor
  added a truthiness check to skip that case. Latent bug; low
  impact (GSC usually populates the field).

- **F5 — `response_format` on `gsc_get_site_details`**. JSON mode
  emits `{ok, tool, site_url, permission_level, verification|null,
  ownership|null, meta}`. The docstring was also trimmed to reflect
  what the Google `sites.get` API actually returns (most
  `sc-domain:` properties carry only `permissionLevel`).

- **F6 — `truncation_hint` on `gsc_get_search_by_page_query`**. An
  actionable one-sentence hint is now emitted when `possibly_truncated`
  is `true`, pointing at the `row_limit` lever (up to 25000). Matches
  the convention on the sibling analytics tools.

### Docs

- **F1 — response envelope convention documented** in `CLAUDE.md`.
  Flat top-level spine `{ok, tool, ...payload, meta}` with error
  envelopes via `_make_error_envelope`; analytics tools use the
  `columns+rows+truncation_hint` skeleton via `_format_table`;
  domain-shaped tools use flat dicts with the same spine. Percentages
  are raw float ratios, positions are 1-indexed with null for absent
  data, counts are int.

- Added `tool` field + minimal `meta` block to the four domain tools
  that were returning flat dicts without them: `gsc_get_landing_page_summary`,
  `gsc_compare_periods_landing_pages`, `gsc_load_from_sf_export`,
  `gsc_query_sf_export`. Additive; no behaviour change for consumers
  that weren't branching on these keys.

### Reviewer note

The analyst's "wrapped in `result:`" framing from the review turned out
not to reflect the code — there was no `result:` wrapper anywhere. The
real drift was `str`-vs-`dict` returns on the URL-inspection family
(addressed by F2) and missing spine fields on a handful of domain
tools (addressed by this release). F1 is therefore documentation +
light spine additions rather than a structural rewrite.

## [1.0.1] — 2026-04-17 — v1.0.0 post-release review cleanup

Addresses the `should-fix` items from the full codebase review after
v1.0.0 tagged. No behaviour changes agents can rely on — only
consistency polish.

- **b.1** Three outlier tools that still used the legacy
  `f"Error ...: {str(e)}"` error path now use the full B.4 envelope
  helpers: `gsc_list_properties`, `gsc_get_active_account`,
  `gsc_get_performance_overview`. `gsc_list_properties` also gained
  a dedicated `HttpError` branch. The pre-existing
  `FileNotFoundError` branch for missing service-account credentials
  is preserved as a plain string (environment-setup concern, not a
  tool failure).

- **b.2** Hoisted `_PAGE_QUERY_SUMMARY_MIN_ROWS` from mid-file
  (~line 2240) to the top-of-file tuning-constants block next to
  `URL_INSPECTION_PACING_SEC`. All module-scope tunables now live
  together and a single scroll covers them.

- **b.3** Harmonised URL-inspection telemetry. `gsc_batch_url_inspection`
  and `gsc_check_indexing_issues` now emit `tool_enter` / `tool_exit` /
  `tool_error` events as a single batch-level span (not per URL). The
  per-URL inner loop stays string-based — per-URL telemetry would
  drown out the batch-latency signal.

- **b.4** Migrated `gsc_get_performance_overview` to `_format_table`
  and added a `response_format` enum. Markdown output still shows
  totals + daily trend; csv and json now available. Meta includes
  totals for downstream code. B.4 envelopes apply on the error path.

- **b.5** `_detect_email`'s sync `urllib` GET (10s timeout) is now
  offloaded via `asyncio.to_thread` so it doesn't block the asyncio
  loop during `gsc_add_account`.

- **(c)** Added a load-bearing comment on the module-global cluster
  (`_active_account`, `_sf_sessions`, `_migration_checked`) noting
  that lock-free access is safe under FastMCP's stdio transport but
  would become racy under SSE/HTTP multi-tenant. Added a telemetry
  PII + stderr-channel section to `CLAUDE.md` explaining that
  `page_url` and `site_url` flow into `_instrument` on purpose and
  warning against passing credentials as initial fields.

Tests unchanged at 308 (no behaviour diff, only polish).

---

## [1.0.0] — 2026-04-17 — Namespace rename (A.4) + Tranche B complete

### Breaking — tool namespace rename

The deferred A.4 item from the original audit lands. Every one of the
24 previously-bare tools is now prefixed `gsc_`. The other 5 tools
already had the prefix and are unchanged. **Every client config that
pins old tool names MUST be updated.**

| Old name                       | New name                           |
|--------------------------------|------------------------------------|
| `list_properties`              | `gsc_list_properties`              |
| `add_site`                     | `gsc_add_site`                     |
| `delete_site`                  | `gsc_delete_site`                  |
| `get_site_details`             | `gsc_get_site_details`             |
| `get_search_analytics`         | `gsc_get_search_analytics`         |
| `get_advanced_search_analytics`| `gsc_get_advanced_search_analytics`|
| `compare_search_periods`       | `gsc_compare_search_periods`       |
| `get_search_by_page_query`     | `gsc_get_search_by_page_query`     |
| `get_performance_overview`     | `gsc_get_performance_overview`     |
| `inspect_url_enhanced`         | `gsc_inspect_url_enhanced`         |
| `batch_url_inspection`         | `gsc_batch_url_inspection`         |
| `check_indexing_issues`        | `gsc_check_indexing_issues`        |
| `get_sitemaps`                 | `gsc_get_sitemaps`                 |
| `list_sitemaps_enhanced`       | `gsc_list_sitemaps_enhanced`       |
| `get_sitemap_details`          | `gsc_get_sitemap_details`          |
| `submit_sitemap`               | `gsc_submit_sitemap`               |
| `delete_sitemap`               | `gsc_delete_sitemap`               |
| `manage_sitemaps`              | `gsc_manage_sitemaps`              |
| `list_accounts`                | `gsc_list_accounts`                |
| `get_active_account`           | `gsc_get_active_account`           |
| `add_account`                  | `gsc_add_account`                  |
| `switch_account`               | `gsc_switch_account`               |
| `remove_account`               | `gsc_remove_account`               |
| `get_creator_info`             | `gsc_get_creator_info`             |

**Why this matters.** The pre-1.0 tools had names generic enough to
collide with any other MCP server that exposes `list_properties`,
`inspect_url_enhanced`, `list_accounts`, etc. `gsc_*` prefix prevents
accidental cross-server tool routing and makes the server's namespace
discoverable via simple prefix filter.

**Rollout.** Hard cutover — no legacy-alias wrappers. The
remediation plan called out that dual-register would double the
schema tax for 24 tools. 397 substitutions across `gsc_server.py`,
tests, README, CLAUDE.md, and `audit/eval/prompts.json` applied via
`audit/_work/rename_tools_a4.py`. All 308 tests pass unchanged.

**Audit docs** (01/02/03/04 markdown) preserved with old names — they
are historical snapshots, not a running ledger.

### Tranche B — all items landed (shipped incrementally during v0.6.x)

The full Tranche B rollout from `audit/03-remediation-plan.md` is now
on main:

- **B.3** shared `_format_table` helper (markdown / csv / json
  renderer) — `3e3a5cd`.
- **B.6** opt-in structured telemetry behind `GSC_MCP_TELEMETRY=1`;
  hot-path tools (`gsc_list_properties`, `gsc_get_search_analytics`,
  `gsc_get_advanced_search_analytics`, `gsc_compare_search_periods`,
  `gsc_get_search_by_page_query`, `gsc_inspect_url_enhanced`,
  `gsc_get_performance_overview`, `gsc_compare_periods_landing_pages`,
  `gsc_get_active_account`) emit `tool_enter` / `tool_exit` /
  `tool_error` JSON lines on stderr — `0d74f83` + `4bcce20`.
- **B.1** consolidation — deferred as not-justified; A.5
  disambiguation already addressed the agent-confusion rationale
  (`8a56609`).
- **B.2** `response_format="markdown" | "csv" | "json"` enum on every
  tabular tool: the three analytics tools (`a9da902`), plus
  `gsc_get_sitemaps` and `gsc_list_sitemaps_enhanced` (`ab609f3`).
- **B.5** `get_search_by_page_query`'s JSON `summary` block now
  suppressed by default when `row_limit <= 50` — `cf34e93`.
- **B.4** structured error envelopes (`{ok, error, hint, retry_after,
  tool}`) with status-aware hints rolled out to every tool:
  analytics (`7a654ca`), sitemap reads (`ab609f3`), site CRUD
  (`51d8e7e`), URL inspection (`63b0880`), account mutation
  (`4cda1dc`), sitemap writes (`bdb3b0b`), composed + SF bridge
  (`fc3ef4c`).
- **B.7** MCP Inspector dev target via `make inspect` — `aa9e09d`.

Post-rollout review fixes for A.1/A.3-style blockers (truncation
placement, silent compare_periods truncation, CSV formula injection
guard, HTTP-date Retry-After parsing) landed in `6443199`.

### Notable idempotent edges preserved (NOT wrapped in envelopes)

- `gsc_add_site` on HTTP 409 → "already added" (idempotent success).
- `gsc_delete_site` on HTTP 404 → "was not found" (idempotent success).
- `gsc_delete_sitemap` on pre-check 404 → "already been deleted".
- Validation-layer errors (bad alias, invalid date, unknown session
  id, out-of-range numerics) stay as lightweight
  `{ok: False, error, tool}` dicts where the error string IS the hint.

### Tests

132 (pre-audit) → 308 (at this release). See individual v0.6.x
commits for per-cluster test breakdowns.

---

## [0.6.0] — 2026-04-17 — Tranche A remediation

Implements eight of the nine Tranche-A items from the MCP Optimal Design
audit (`audit/` directory). The ninth, a namespace rename (A.4), is
scoped to a separate release candidate because it renames every tool
and warrants its own migration path.

### Breaking changes

- **A.1 — `get_advanced_search_analytics` default `row_limit`: 1000 → 100.**
  At the old default a single call projected to ~25k response tokens
  (Claude Code's response cap). The new default is 100 rows. When a
  call hits the cap, the response now starts with a loud
  `⚠ TRUNCATED` warning on the first line plus a pagination cursor in
  the tail. Callers who want 1,000 rows must pass `row_limit=1000`
  explicitly.
- **A.2 — `get_search_analytics` silent 20-row cap → parameterised
  `row_limit` defaulting to 100.** The old code hardcoded `rowLimit=20`
  and had no way to override. Now accepts `row_limit` (1–25,000,
  default 100) and surfaces a truncation nudge when the cap is hit.
- **A.6 — `list_properties` now caps at 50 by default** and accepts a
  new `limit` parameter (1–1000). Agency accounts with hundreds of
  properties no longer blow up context on the first call; a nudge
  suggests `name_contains` or a higher `limit`.
- **A.8 — `compare_search_periods` now exposes `upstream_row_limit`
  (default 500).** Previously hardcoded 1,000 per period (2,000-row
  hidden upstream pull per call regardless of the agent's declared
  `limit`). Match rate on long-tail queries may drop slightly at the
  new default; pass `upstream_row_limit=1000` to restore old
  behaviour.

### Bug fixes

- **A.3 — `get_sitemaps` no longer crashes with
  `"'>' not supported between instances of 'str' and 'int'"`.** The GSC
  Sitemaps API returns `errors`/`warnings` as strings (e.g. `"0"`,
  `"7"`); the tool previously did `sitemap["errors"] > 0` without
  coercion. Now coerces via `int(...)` with a defensive fallback for
  non-numeric strings. Regression tested in `tests/test_sitemaps.py`.

- **A.7 — `batch_url_inspection` and `check_indexing_issues` now pace
  their per-URL API calls.** The old loops had a misleading comment
  promising a delay but no actual delay, firing up to 10
  `urlInspection.index.inspect` calls in a tight loop. Under realistic
  GSC quota this triggered 429 rate-limit errors. A 0.1s delay is now
  inserted between iterations; tunable via
  `URL_INSPECTION_PACING_SEC` at the top of `gsc_server.py`.

- **A.9 — OAuth flow no longer silently hangs in headless MCP
  contexts.** `flow.run_local_server(port=0)` at two sites would block
  indefinitely when no browser was available (Claude Desktop
  subprocess, CI, SSH). A new `_start_oauth_flow` helper checks the
  `GSC_MCP_HEADLESS` env var: when `1` it raises `HeadlessOAuthError`
  with remediation steps; when unset it still opens the browser but
  prints a stderr warning first.

### Improvements

- **A.5 — Top-5 tool descriptions tightened + disambiguation added.**
  The three analytics tools (`get_search_analytics`,
  `get_advanced_search_analytics`, `get_search_by_page_query`) and the
  three URL-inspection tools (`inspect_url_enhanced`,
  `batch_url_inspection`, `check_indexing_issues`) now each include a
  **Pick me when…** guidance sentence. Heaviest docstring
  (`get_search_by_page_query`) dropped 606 → 453 tokens.

### Audit deliverables

This release is governed by a four-document audit in `audit/`:

- `audit/01-discovery.md` — factual inventory of tools, response
  shapes, error patterns, observability gaps.
- `audit/02-scorecard.md` — 14-criterion rubric, overall maturity 2.4/5,
  top-3 token-bleed offenders, top-3 quick wins.
- `audit/03-remediation-plan.md` — three-tranche plan (A quick wins, B
  structural, C code-execution-not-justified).
- `audit/04-eval-harness.md` — proposed eval harness for measuring
  before/after impact.

### Deferred

- **A.4 — Namespace rename of all 24 bare tools to `gsc_*` prefix.**
  Deferred to v1.0.0 because it breaks every client config that pins
  tool names and warrants a migration window. See remediation plan §A.4
  for the three migration options (hard cutover, dual-register for one
  cycle, or FastMCP-internals spike for hidden aliasing).

### Testing

All 142 tests pass (up from 132 at v0.5.0 — 10 new regression tests
added for A.3 and A.9).

## [0.5.0] — earlier

See `git log` — `get_search_by_page_query` gained `row_limit` and
`response_format="json"` opt-in mode.

## [0.4.x] — earlier

See `git log` — v0.4.0 added SF CSV bridge, landing-page aggregators,
and health check; v0.4.1 was a validation patch.
