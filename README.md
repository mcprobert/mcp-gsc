# Google Search Console MCP server for SEOs

A tool that connects [Google Search Console](https://search.google.com/search-console/about) (GSC) with Claude AI, allowing you to analyze your SEO data through natural language conversations. This integration gives you access to property information, search analytics, URL inspection, and sitemap management—all through simple chat with Claude.

**Current version: 1.9.0** (42 tools). What changed and why is in [CHANGELOG.md](CHANGELOG.md); agents should read ["Read this first"](#read-this-first-notes-for-agents) below before quoting any number.

---

## What Can This Tool Do For SEO Professionals?

1. **Property Management**  
   - See all your GSC properties in one place
   - Get verification details and basic site information
   - Add new properties to your account
   - Remove properties from your account

2. **Search Analytics & Reporting**  
   - Discover which search queries bring visitors to your site
   - Track impressions, clicks, and click-through rates
   - Analyze performance trends over time
   - Compare different time periods to spot changes
   - Every Search Analytics option via `gsc_query`: regex and multiple
     filters, search appearance, fresh and hourly data, News/Discover,
     paging through every row, save to file
   - Honest numbers: exact date windows, freshness, and the share of
     traffic no query row accounts for (anonymised queries)
   - **Visualize your data** with charts and graphs created by Claude

   **Analysis tools** (v1.5.0): page query profiles, branded vs
   non-branded split, striking-distance pages, biggest movers,
   cannibalisation, and SQL over Search Console UI exports (e.g. the
   Generative AI features report, which the API does not have).

3. **URL Inspection & Indexing**  
   - Check if specific pages have indexing problems
   - See when Google last crawled your pages
   - Inspect any number of URLs as a background job (`gsc_inspect_start`)
     with a 6-hour cache and a quota ledger — no client timeouts
   - A ready-to-paste Request Indexing worklist for changed URLs
     (`gsc_recrawl_worklist`)
   - Get actionable insights on how to improve indexing

4. **Sitemap Management**
   - View all your sitemaps and their status
   - Submit new sitemaps directly through Claude
   - Check for errors or warnings in your sitemaps
   - Monitor sitemap processing status
   - Diff a sitemap against the live site (`gsc_sitemap_diff`): missing
     pages, and sitemap URLs that redirect (classified equivalent / hub /
     chain) or 404

5. **Multi-Account Management (v1.2.0 — agent-first routing)**
   - Manage multiple Google accounts for agency workflows
   - Add new accounts via browser OAuth; per-account token storage
   - **Per-call routing.** Every site_url-taking tool auto-resolves
     which account serves the request from the property itself. No
     stateful "active account" to get out of sync between concurrent
     calls or across MCP restarts.
   - **Optional override** — pass `account_alias=...` on any tool call
     when multiple accounts share access (`AMBIGUOUS_ACCOUNT` error).
   - **`gsc_whoami(site_url=...)`** pre-flights the routing decision
     without a real GSC call.
   - `gsc_list_accounts(include_properties=True)` shows coverage per
     account for audit and orchestration.

---

## Available Tools

Here's what you can ask Claude to do once you've set up this integration:

| **What You Can Ask For**        | **What It Does**                                            | **What You'll Need to Provide**                                 |
|---------------------------------|-------------------------------------------------------------|----------------------------------------------------------------|
| `gsc_list_properties`               | Shows all your GSC properties (now supports `name_contains`)| Nothing - just ask!                                             |
| `gsc_get_site_details`              | Shows details about a specific site                         | Your website URL                                                |
| `gsc_add_site`                      | Adds a new site to your GSC properties                      | Your website URL                                                |
| `gsc_delete_site`                   | **Destructive.** Removes a site from your GSC properties. Without `confirm=true` it removes nothing and returns `CONFIRMATION_REQUIRED`, naming the site and account | Your website URL and `confirm=true` |
| `gsc_get_search_analytics`          | Shows top queries and pages with metrics                    | Your website URL and time period                                |
| `gsc_query`                         | Raw Search Analytics: every API parameter (regex/multi filters, searchAppearance, fresh/hourly data, News/Discover), pagination, client-side sort, `save_to_file` | Your website URL and explicit dates |
| `gsc_get_advanced_search_analytics` | Search analytics with sorting, filters (incl. regex), pagination and save-to-file | Your website URL, dates and filters |
| `gsc_compare_search_periods`        | Query or page changes between two periods (or `days=N` vs the N days before) | Your website URL and two periods |
| `gsc_get_search_by_page_query`      | Per-page query breakdown with the page total and the unattributed (anonymised) share; `row_limit` up to 25000, `response_format="json"` | Your website URL and a page URL                                 |
| `gsc_page_query_profile`            | One page's queries: totals, unattributed share, language, brand/login share, machine-query flags, position mix | Your website URL and a page URL |
| `gsc_brand_split`                   | Branded / non-branded / login split by month, week or day   | Your website URL (brand terms from site config)                 |
| `gsc_striking_distance`             | Pages at positions 4–20 with CTR below expected, click upside and top queries | Your website URL                                   |
| `gsc_movers`                        | Biggest gainers and losers between two periods              | Your website URL and two periods (or `days`)                    |
| `gsc_cannibalisation`               | Queries where several of your URLs compete                  | Your website URL (optional query/page regex)                    |
| `gsc_recrawl_worklist`              | Changed URLs that need Request Indexing, with reasons and a paste-ready list | Your website URL and URLs with change dates         |
| `gsc_sitemap_diff`                  | Live pages missing from a sitemap; sitemap URLs that redirect or 404 | Your website URL, sitemap URL, URL list or SF session  |
| `gsc_load_ui_export` / `gsc_query_ui_export` | Load a Search Console UI export (e.g. Generative AI features) and query it with SQL | Path to the export; a SELECT |
| `gsc_get_landing_page_summary`  | Aggregated top-N landing pages with a configurable striking-distance band | Your website URL and time period                                |
| `gsc_compare_periods_landing_pages` | Period-vs-period deltas keyed by page, with decay_flag  | Your website URL and two date windows                           |
| `gsc_get_performance_overview`      | Gives a summary of site performance                         | Your website URL and time period                                |
| `gsc_health_check`              | One-shot audit diagnostic (verification, sitemaps, last data)| Your website URL                                               |
| `gsc_check_indexing_issues`         | Checks if pages have indexing problems                      | Your website URL and list of pages to check                     |
| `gsc_inspect_url_enhanced`          | Detailed inspection of a specific URL                       | Your website URL and the page to inspect                        |
| `gsc_batch_url_inspection`          | Inspect up to 10 URLs in one call (accepts URLs from an SF session); for more, use `gsc_inspect_start` | Your website URL and URL list (or an SF session id)             |
| `gsc_inspect_start`                 | Start a background inspection job for any number of URLs (cached, quota-aware) | Your website URL and URL list |
| `gsc_inspect_status`                | Progress and partial results of an inspection job           | The job id                                                      |
| `gsc_get_sitemaps`                  | Lists all sitemaps for your site                            | Your website URL                                                |
| `gsc_list_sitemaps_enhanced`        | Sitemaps with processing detail (optionally the children of an index) | Your website URL                                        |
| `gsc_get_sitemap_details`           | One sitemap's status, errors, warnings and indexed counts   | Your website URL and sitemap URL                                |
| `gsc_submit_sitemap`                | Submits a new sitemap to Google                             | Your website URL and sitemap URL                                |
| `gsc_delete_sitemap`                | **Destructive.** Removes a submitted sitemap from Search Console. Without `confirm=true` it removes nothing and returns `CONFIRMATION_REQUIRED`, naming the site, sitemap and account | Your website URL, sitemap URL and `confirm=true` |
| `gsc_manage_sitemaps`               | One entry point for list / details / submit / delete. Delete needs `confirm=true`, as `gsc_delete_sitemap` does | Your website URL and an action |
| `gsc_load_from_sf_export`       | Ingests a Screaming Frog export folder for offline querying | Path to the SF export folder and the site URL                   |
| `gsc_query_sf_export`           | Query a loaded SF export with filter/sort/pagination        | Session id and dataset name                                     |
| `gsc_list_accounts`                 | Lists configured Google accounts; pass `include_properties=True` for per-account coverage | Nothing — optional flag |
| `gsc_add_account`                   | Adds a new Google account via browser OAuth (alias `default` is reserved) | An alias (e.g., 'client-a')                                     |
| `gsc_whoami`                        | Shows which configured account auto-resolves for a given `site_url` | Your website URL |
| `gsc_switch_account`                | **DEPRECATED in v1.2.0.** Returns `ok:false, error_code:DEPRECATED_TOOL`; pass `account_alias` on each call instead. | — |
| `gsc_get_active_account`            | **DEPRECATED in v1.2.0.** No more "active account" — use `gsc_whoami(site_url=...)`. | — |
| `gsc_remove_account`                | **Destructive.** Removes a Google account and its stored sign-in. Without `confirm=true` it removes nothing and returns `CONFIRMATION_REQUIRED`, naming the account | The alias of the account to remove and `confirm=true` |
| `gsc_get_creator_info`              | Who built and maintains this server                         | Nothing                                                         |

*For a complete list of all available tools and their detailed descriptions, ask Claude to "list tools" after setup.*

### Read this first (notes for agents)

- **`days=N` means the last N days of *final* data**, ending on
  `meta.latest_final_date` (Pacific Time) — the window the GSC UI shows, not
  "N days ending today". Pass `data_state="all"` for preliminary days.
- **Check `coverage` before quoting a count.** Every tool that samples, caps,
  pages or skips returns `coverage` (`checked` N `of` M, `partial`,
  `summary`). When `partial` is true the numbers describe only what was
  checked — "4 redirects" from 40 of 591 URLs is not "the sitemap has 4
  redirects".
- **The API cannot request indexing for normal pages** (the Indexing API
  covers only JobPosting and BroadcastEvent). `gsc_recrawl_worklist` produces
  the list for a human to submit in Search Console.
- **UI exports use the account's date locale.** Compare-mode headers are
  often day-first (`01/08/2026 - 27/08/2026 Impressions`); the importer
  decides the order from all headers together and writes ISO ranges to the
  `meta` table (`period_a`, `period_b`) — the Filters tab records only the
  first range.
- **The Generative AI features export is pages only**: Pages, Countries,
  Devices and Filters tabs, impressions only — no queries and no clicks.
- **Live checks against CDN-fronted sites** (e.g. Cloudflare): bursts trigger
  bot challenges ("Checking browser"), after which every request from that
  address is refused for a while and results look like broken pages.
  `gsc_sitemap_diff` is the only approved route for a full-sitemap liveness
  sweep: it paces itself (3 workers, 0.3 s apart), backs off on 429/503,
  detects challenge pages and reports them as unchecked, and pages a large
  sitemap 100 URLs per call via `check_offset`. Don't raise `concurrency`
  against client sites, and don't script your own sweep.

### v1.6.0 — coverage everywhere, redirect classification

- `coverage` on every sampled, capped or paged result (see above);
  `gsc_sitemap_diff` puts `partial` and `coverage` at the top of its output.
- `gsc_sitemap_diff` follows each redirect hop by hop and classifies it:
  `equivalent` (a comparable page), `hub` (/, /blog, /events, /about, plus
  the site config's `hub_paths` / `hub_regex`), `chain` (more than one hop)
  or `unverified` (the destination could not be fetched).
  Pass `cms_state={url: "published", ...}` to flag published pages sitting
  behind a redirect (`published_but_redirected`) — a CMS keeps those in its
  sitemap.

### v1.5.0 — analysis tools

- **Per-site config** in `$GSC_STATE_DIR/site-config.json`:
  `{"sc-domain:example.com": {"brand_terms": ["example"], "login_terms": ["^(example login)$"]}}`
  (RE2 regexes; optional `ctr_curve` and `exclude_urls`).
- **Page briefs**: `gsc_page_query_profile` returns everything about one page's
  queries, including non-English share and machine-query flags.
- **Recrawl**: `gsc_recrawl_worklist` turns URLs + change dates into the list
  to paste into Request Indexing (the API cannot request indexing itself).
- **UI-only data** (Generative AI features): download the export, then
  `gsc_load_ui_export` + `gsc_query_ui_export` with SQLite SQL, e.g.
  `select top_pages, impr_aug, impr_sep from pages order by impr_aug - impr_sep desc limit 20`.

### v1.4.0 — full API coverage, honest windows, inspection that finishes

- **`days=N` is the last N days of final data** (Pacific Time), the same
  window the GSC UI shows. Every analytics response echoes the exact window
  in `meta`: `start_date`, `end_date`, `window_days`, `data_state`,
  `latest_final_date`, `non_final_days`. Pass `data_state="all"` for
  preliminary data; those rows carry `preliminary: true`.
- **`sort_by` works.** The API only orders by clicks, so other orders are
  applied client-side over the full result set.
- **Query-grouped responses state the anonymised-query gap**:
  `meta.page_total`, `meta.query_rows_sum`, `meta.unattributed_share`.
- **`gsc_query`** exposes the whole API, e.g. a word-boundary regex:
  `filter_groups=[{"dimension": "query", "operator": "includingRegex", "expression": "\\bsage\\b"}]`.
- **URL inspection**: `gsc_inspect_start` returns a job id at once; poll
  `gsc_inspect_status`. Results are cached for 6 hours per URL, and a
  shared quota ledger (Google: 2,000/day, 600/minute per property) stops a
  job cleanly with `QUOTA_EXHAUSTED` instead of timing out.
- **Reliability**: retries with backoff on 429/5xx/timeouts; errors name the
  step, Google's status and reason, and whether a retry is safe.
- **What the API cannot do** (reported by `gsc_health_check` under
  `api_limits`): Generative AI features data (UI only — import an export),
  Request Indexing for normal pages, a brand dimension, and anonymised
  queries. `unknown_values` flags new API values, the early warning for
  AI-features support.

### Screaming Frog CSV bridge (new in v0.4.0)

`gsc_load_from_sf_export` and `gsc_query_sf_export` let Claude read a Screaming
Frog export directly from disk instead of re-hitting the live Search Console
API for data that's already crawled. The loader:

- Auto-detects both flat and nested (`search_console/` subfolder) SF export layouts
- Streams rows from disk at query time so sessions stay memory-safe on 100MB+ `internal_all.csv` files
- Handles UTF-8-BOM (macOS/Linux) and UTF-16LE (Windows) SF exports automatically
- Normalizes column names to snake_case (e.g. `"Avg. Position"` → `"position"`)
- Auto-adapts to whichever columns SF exported — indexability-only crawls work today; crawls with GSC API integration enabled light up the full click/impression/CTR/position metrics automatically

`gsc_batch_url_inspection` accepts `from_session=<sf-session-id>` to pull URLs from
an SF dataset (e.g. `search_console_indexable_url_not_indexed`) with
`offset`/`limit` pagination — the 10-URL-per-call cap is preserved.

### Landing-page aggregation (new in v0.4.0)

`gsc_get_landing_page_summary` and `gsc_compare_periods_landing_pages` return
compact JSON dicts instead of markdown tables, so top-N page queries don't
overflow the caller's context window. The comparator returns landing-page-keyed
delta rows with a `decay_flag` that powers content-rot detection workflows.

The striking-distance band is configurable via `striking_distance_range=[lo, hi]`
(default `[11.0, 20.0]`) — tighten it to `[5.0, 10.0]` to find pages one position
away from the first page, or widen it for deeper opportunity analysis.
`gsc_compare_periods_landing_pages` exposes `sort_by` and `sort_direction` so
the same primitive serves both decay detection (`asc`) and top-riser discovery
(`desc`).

### v0.5.0 — `gsc_get_search_by_page_query` row-limit fix and opt-in structured mode

**The bug:** the previous implementation hardcoded `rowLimit: 20`, so any
page ranking for more than 20 queries produced dramatically undercounted
click/impression totals. A page ranking for 400+ queries would return
~5% of its real impression volume — wrong enough to break decay
detection and refresh-prioritisation workflows.

**Backward compatible.** The default return type is still a formatted
markdown string — pre-0.5 callers keep working without changes. The
`row_limit` fix applies to the markdown path too: just pass the new
parameter.

**What's new:**

- `row_limit: int = 20` parameter (clamped to `[1, 25000]`, the GSC API
  maximum). Pass `500` or `1000` on pages that rank for many queries to
  avoid silent impression undercounts. Works in both markdown and json
  modes.
- `response_format: str = "markdown"` parameter. Pass `"json"` to opt
  into a structured `Dict[str, Any]` with per-query rows and an
  impression-weighted summary block: `{ok, site_url, page_url, days,
  row_limit, total_rows_returned, possibly_truncated, queries[],
  summary{total_clicks, total_impressions, average_position,
  average_ctr}}`.
- `summary.average_position` is **impression-weighted** (not a simple
  mean), so it matches how GSC itself reports page-level average
  position.
- `possibly_truncated` flag (json mode only): `True` when
  `total_rows_returned >= row_limit`, signaling the data is still
  capped — raise `row_limit` and retry for full accuracy.
- `response_format` accepts either `"markdown"` or `"json"`
  (case-insensitive, whitespace-tolerant).

**Migration example:**

```python
# Pre-0.5 call — still works unchanged
response = await gsc_get_search_by_page_query(site_url, page_url)
# response is still a formatted markdown string

# Fix the undercount in markdown mode (no return-type change)
response = await gsc_get_search_by_page_query(site_url, page_url, row_limit=500)

# Opt into structured output for programmatic access
response = await gsc_get_search_by_page_query(
    site_url, page_url, row_limit=500, response_format="json"
)
if response["ok"]:
    total_impressions = response["summary"]["total_impressions"]
    if response["possibly_truncated"]:
        # Data is still capped — retry with a larger row_limit
        ...
    for q in response["queries"]:
        print(q["query"], q["clicks"])
```

The markdown default is not deprecated — both modes are first-class.

### v0.4.1 patch (validation + correctness)

- Restored the `striking_distance_range` parameter on
  `gsc_get_landing_page_summary` (accidentally dropped from v0.4.0).
- Stricter input validation across the new tools: `limit`, `sort_direction`,
  `offset`, `striking_distance_range`, and SF-session pagination all reject
  invalid values up front with clean errors.
- `gsc_batch_url_inspection` now fails fast on session/input errors BEFORE hitting
  OAuth, so session misconfigurations don't get masked behind auth failures.
- Filter equality on `gsc_query_sf_export` now coerces numerically when the
  caller supplies a Python numeric target, so `{"status_code": 200.0}` matches
  cell `"200"` without breaking leading-zero strings or `"nan"` cells.

---

## Getting Started (No Coding Experience Required!)

### 1. Set Up Google Search Console API Access

Before using this tool, you'll need to create API credentials that allow Claude to access your GSC data:

#### Authentication Options

The tool supports two authentication methods:

##### 1. OAuth Authentication (Recommended)

This method allows you to authenticate with your own Google account, which is often more convenient than using a service account. It will have access to the same resources you normally do.

Set `GSC_SKIP_OAUTH` to "true", "1", or "yes" to skip OAuth authentication and use only service account authentication

###### Setup Instructions:

1. Go to the [Google Cloud Console](https://console.cloud.google.com/) and create a Google Cloud account if you don't have one
2. Create a new project or select an existing one
3. [Enable the Search Console API](https://console.cloud.google.com/apis/library/searchconsole.googleapis.com) for your project
4. [Add scope](https://console.cloud.google.com/auth/scopes) `https://www.googleapis.com/auth/webmasters` to your project
5. Go to the ["Credentials" page](https://console.cloud.google.com/apis/credentials)
6. Click "Create Credentials" and select "OAuth client ID"
7. Configure the OAuth consent screen
8. For application type, select "Desktop app"
9. Give your OAuth client a name and click "Create"
10. Download the client secrets JSON file (it will be named something like `client_secrets.json`)
11. Place this file in the same directory as the script or set the `GSC_OAUTH_CLIENT_SECRETS_FILE` environment variable to point to its location

When you run the tool for the first time with OAuth authentication, it will open a browser window asking you to sign in to your Google account and authorize the application. After authorization, the tool will save the token for future use.

##### 2. Service Account Authentication

This method uses a service account, which is useful for automated scripts or when you don't want to use your personal Google account. This requires adding the service account as a user in Google Search Console.

###### Setup Instructions:

1. Go to the [Google Cloud Console](https://console.cloud.google.com/) and create a Google Cloud account if you don't have one
2. Create a new project or select an existing one
3. [Enable the Search Console API](https://console.cloud.google.com/apis/library/searchconsole.googleapis.com) for your project
4. Go to the ["Credentials" page](https://console.cloud.google.com/apis/credentials)
5. Click "Create Credentials" and select "Service Account"
6. Fill in the service account details and click "Create"
7. Click on the newly created service account
8. Go to the "Keys" tab and click "Add Key" > "Create new key"
9. Select JSON format and click "Create"
10. Download the key file and save it as `service_account_credentials.json` in the same directory as the script or set the `GSC_CREDENTIALS_PATH` environment variable to point to its location
11. Add your service account email address to appropriate Search Console properties

**🎬 Watch this beginner-friendly tutorial on Youtube:**

<div align="center">
  <a href="https://youtu.be/PCWsK5BgSd0">
    <img src="https://i.ytimg.com/vi/PCWsK5BgSd0/maxresdefault.jpg" alt="Google Search Console API Setup Tutorial" width="600" style="margin: 20px 0; border-radius: 8px;">
  </a>
</div>

*Click the image above to watch the step-by-step video tutorial*

### 2. Install Required Software

You'll need to install these tools on your computer:

- [Python](https://www.python.org/downloads/) (version 3.11 or newer) - This runs the connection between GSC and Claude
- [Node.js](https://nodejs.org/en) - Required for running the MCP inspector and certain MCP components
- [Claude Desktop](https://claude.ai/download) - The AI assistant you'll chat with

Make sure both Python and Node.js are properly installed and available in your system path before proceeding.

### 3. Download the Google Search Console MCP 

You need to download this tool to your computer. The easiest way is:

1. Click the green "Code" button at the top of this page
2. Select "Download ZIP"
3. Unzip the downloaded file to a location you can easily find (like your Documents folder)

Alternatively, if you're familiar with Git:

```bash
git clone https://github.com/AminForou/mcp-gsc.git
```

### 4. Install Required Components

Open your computer's Terminal (Mac) or Command Prompt (Windows):

1. Navigate to the folder where you unzipped the files:
   ```bash
   # Example (replace with your actual path):
   cd ~/Documents/mcp-gsc-main
   ```

2. Create a virtual environment (this keeps the project dependencies isolated):
   ```bash
   # Using uv (recommended):
   uv venv .venv
   
   # If uv is not installed, install it first:
   pip install uv
   # Then create the virtual environment:
   uv venv .venv

   # OR using standard Python:
   python -m venv .venv
   ```

   **Note:** If you get a "pip not found" error when trying to install uv, see the "If you get 'pip not found' error" section below.

3. Activate the virtual environment:
   ```bash
   # On Mac/Linux:
   source .venv/bin/activate
   
   # On Windows:
   .venv\Scripts\activate
   ```

4. Install the required dependencies:
   ```bash
   # Using uv:
   uv pip install -r requirements.txt

   # OR using standard pip:
   pip install -r requirements.txt
   ```

   **If you get "pip not found" error:**
   ```bash
   # First ensure pip is installed and updated:
   python3 -m ensurepip --upgrade
   python3 -m pip install --upgrade pip
   
   # Then try installing the requirements again:
   python3 -m pip install -r requirements.txt
   
   # Or to install uv:
   python3 -m pip install uv
   ```

When you see `(.venv)` at the beginning of your command prompt, it means the virtual environment is active and the dependencies will be installed there without affecting your system Python installation.

### Shared network volume (multi-user)

If the server lives on a shared network volume that different users (or
macOS sessions) mount under different names (e.g. `/Volumes/Whitehat` vs
`/Volumes/Whitehat-1`), **do not** bake any absolute `/Volumes/<name>/...`
path into a client config or venv — it breaks for whoever is on a
different mount name. Instead, install per-user into `$HOME`:

```bash
bash scripts/setup_user_env.sh
```

This creates a venv at `~/.venvs/gsc-mcp` with the package installed
**non-editable** (so the running server never reads code off the share),
copies `client_secrets.json` to `~/.config/gsc-mcp/`, migrates any
existing OAuth state (`token.json` / `accounts/`) into `~/.config/gsc-mcp/`
so you don't have to re-authenticate, and writes a portable `.mcp.json`
using `${HOME}` expansion:

```json
{
  "mcpServers": {
    "gsc": {
      "type": "stdio",
      "command": "${HOME}/.venvs/gsc-mcp/bin/gsc-mcp-server",
      "args": [],
      "env": {
        "GSC_STATE_DIR": "${HOME}/.config/gsc-mcp",
        "GSC_OAUTH_CLIENT_SECRETS_FILE": "${HOME}/.config/gsc-mcp/client_secrets.json"
      }
    }
  }
}
```

Notes:

- **Re-run `scripts/setup_user_env.sh` after pulling code changes** — the
  non-editable install holds a *copy* of the code, so the venv must be
  refreshed to pick up updates.
- **If MCP config is managed centrally at user scope** (one set of servers
  serving several logins via `~/.claude.json`), suppress this step — Claude Code
  gives project scope precedence over user scope, so the generated `.mcp.json`
  would shadow the central config, including a stale copy of it. Create an empty
  `.mcp.json.disabled-shared-tree` in the repo root (this checkout only — note
  it is git-ignored, so `git clean -fdx` removes it), or
  `.disable-mcp-project-configs` in the directory *containing* your checkouts
  (survives a re-clone and a `git clean`, and covers every checkout beside it
  whose own setup script honours the marker — this one does, but a sibling
  project's script may not, so check before relying on it). Either marker makes
  the step a no-op on every re-run; setting `GSC_SETUP_NO_MCP_JSON` to any
  non-empty value does the same for a single run.
- **OAuth/token state is relocatable** via `GSC_STATE_DIR` (defaults to
  `~/.config/gsc-mcp`). This is what lets credentials live off the share.
- **Claude Desktop does not expand `${HOME}`** — its config
  (`claude_desktop_config.json`) must use absolute home paths, e.g.
  `/Users/<you>/.venvs/gsc-mcp/bin/gsc-mcp-server`.
- **Set `git config core.fileMode false`** in the clone — SMB/AFP mounts
  report every file as mode `0755`, which otherwise shows every tracked
  file as modified.

### 5. Connect Claude to Google Search Console

1. Download and install [Claude Desktop](https://claude.ai/download) if you haven't already
2. Make sure you have your Google service account credentials file saved somewhere on your computer
3. Open your computer's Terminal (Mac) or Command Prompt (Windows) and type:

```bash
   # For Mac users:
   nano ~/Library/Application\ Support/Claude/claude_desktop_config.json
   
   # For Windows users:
   notepad %APPDATA%\Claude\claude_desktop_config.json
   ```

4. Add the following configuration text (this tells Claude how to connect to GSC):

#### OAuth authentication (using your own account)

   ```json
   {
     "mcpServers": {
       "gsc": {
         "command": "/FULL/PATH/TO/mcp-gsc/.venv/bin/gsc-mcp-server",
         "args": [],
         "env": {
           "GSC_OAUTH_CLIENT_SECRETS_FILE": "/FULL/PATH/TO/client_secrets.json"
         }
       }
     }
   }
   ```

#### Service account authentication

   ```json
   {
     "mcpServers": {
       "gsc": {
         "command": "/FULL/PATH/TO/mcp-gsc/.venv/bin/gsc-mcp-server",
         "args": [],
         "env": {
           "GSC_CREDENTIALS_PATH": "/FULL/PATH/TO/service_account_credentials.json",
           "GSC_SKIP_OAUTH": "true"
         }
       }
     }
   }
   ```

   **Important:** Replace all paths with the actual locations on your computer:

   - `command` points at the `gsc-mcp-server` console script inside your virtual
     environment. Since v1.3.0 the package installs this entry point, so there is
     no `gsc_server.py` path to pass — `args` stays empty. (Older instructions
     used `"command": ".../python"` with the script path in `args`; that still
     works, but the console script is preferred.)
   - The credentials path should point to your `client_secrets.json` (OAuth) or
     your service account JSON.

   Examples for `command`:
   - Mac: `/Users/yourname/Documents/mcp-gsc/.venv/bin/gsc-mcp-server`
   - Windows: `C:\\Users\\yourname\\Documents\\mcp-gsc\\.venv\\Scripts\\gsc-mcp-server.exe`

   **Optional — where credentials are stored.** OAuth tokens and the
   multi-account manifest live under `GSC_STATE_DIR`, which defaults to
   `~/.config/gsc-mcp`. Set it explicitly if you want them elsewhere:

   ```json
   "env": {
     "GSC_STATE_DIR": "/FULL/PATH/TO/state-dir",
     "GSC_OAUTH_CLIENT_SECRETS_FILE": "/FULL/PATH/TO/client_secrets.json"
   }
   ```

   **Note on the server name.** These examples name the server `gsc`. If you also
   have a `gsc` defined at another scope, Claude Code uses only the
   highest-precedence one (local, then project `.mcp.json`, then user) — see
   "Shared network volume (multi-user)" above if you manage config centrally.

5. Save the file:
   - Mac: Press Ctrl+O, then Enter, then Ctrl+X to exit
   - Windows: Click File > Save, then close Notepad

6. Restart Claude Desktop
7. When Claude opens, you should now see GSC tools available in the tools section

### 6. Start Analyzing Your SEO Data!

Now you can ask Claude questions about your GSC data! Claude can not only retrieve the data but also analyze it, explain trends, and create visualizations to help you understand your SEO performance better.

Here are some powerful prompts you can use with each tool:

| **Tool Name**                   | **Sample Prompt**                                                                                |
|---------------------------------|--------------------------------------------------------------------------------------------------|
| `gsc_list_properties`               | "List all my GSC properties and tell me which ones have the most pages indexed."                 |
| `gsc_get_site_details`              | "Analyze the verification status of mywebsite.com and explain what the ownership details mean."  |
| `gsc_add_site`                      | "Add my new website https://mywebsite.com to Search Console and verify its status."              |
| `gsc_delete_site`                   | "Remove the old test site https://test.mywebsite.com from Search Console."                       |
| `gsc_get_search_analytics`          | "Show me the top 20 search queries for mywebsite.com in the last 30 days, highlight any with CTR below 2%, and suggest title improvements." |
| `gsc_get_performance_overview`      | "Create a visual performance overview of mywebsite.com for the last 28 days, identify any unusual drops or spikes, and explain possible causes." |
| `gsc_check_indexing_issues`         | "Check these important pages for indexing issues and prioritize which ones need immediate attention: mywebsite.com/product, mywebsite.com/services, mywebsite.com/about" |
| `gsc_inspect_url_enhanced`          | "Do a comprehensive inspection of mywebsite.com/landing-page and give me actionable recommendations to improve its indexing status." |
| `gsc_batch_url_inspection`          | "Inspect my top 5 product pages, identify common crawling or indexing patterns, and suggest technical SEO improvements." |
| `gsc_get_sitemaps`                  | "List all sitemaps for mywebsite.com, identify any with errors, and recommend next steps." |
| `gsc_list_sitemaps_enhanced`        | "Analyze all my sitemaps for mywebsite.com, focusing on error patterns, and create a prioritized action plan." |
| `gsc_submit_sitemap`                | "Submit my new product sitemap at https://mywebsite.com/product-sitemap.xml and explain how long it typically takes for Google to process it." |
| `gsc_get_sitemap_details`           | "Check the status of my main sitemap at mywebsite.com/sitemap.xml and explain what the warnings mean for my SEO." |
| `gsc_get_search_by_page_query`      | "What search terms are driving traffic to my blog post at mywebsite.com/blog/post-title? Identify opportunities to optimize for related keywords." |
| `gsc_compare_search_periods`        | "Compare my site's performance between January and February. What queries improved the most, which declined, and what might explain these changes?" |
| `gsc_get_advanced_search_analytics` | "Analyze my mobile search performance for queries with high impressions but positions below 10, and suggest content improvements to help them rank better." |
| `gsc_query`                         | "Pull every query containing the word 'invoice' (regex `\binvoice\b`) for September, with fresh data, and save it to a CSV." |
| `gsc_page_query_profile`            | "Profile the queries behind mywebsite.com/blog/post-title: how much is branded, non-English, or machine-generated, and what share is anonymised?" |
| `gsc_brand_split`                   | "Show branded vs non-branded clicks by month since January." |
| `gsc_striking_distance`             | "Which pages rank 4–20 with a CTR below what their position should earn, and what are their top queries?" |
| `gsc_movers`                        | "What were the biggest gainers and losers over the last 28 days versus the 28 before?" |
| `gsc_cannibalisation`               | "Which queries are split across two or more of my pages?" |
| `gsc_inspect_start` / `gsc_inspect_status` | "Inspect these 40 URLs and tell me which have a canonical mismatch." |
| `gsc_recrawl_worklist`              | "These pages changed on 14 September — which still need Request Indexing?" |
| `gsc_sitemap_diff`                  | "Which sitemap URLs redirect, and which are hub redirects?" (checks 100 URLs per call; page with `check_offset`) |
| `gsc_load_ui_export` / `gsc_query_ui_export` | "Load my Generative AI features export and list the pages that lost the most impressions from August to September." |

You can also ask Claude to combine multiple tools and analyze the results. For example:

- "Find my top 20 landing pages by traffic, check their indexing status, and create a report highlighting any pages with both high traffic and indexing issues."

- "Analyze my site's performance trend over the last 90 days, identify my fastest-growing queries, and check if the corresponding landing pages have any technical issues."

- "Compare my desktop vs. mobile search performance, visualize the differences with charts, and recommend specific pages that need mobile optimization based on performance gaps."

- "Identify queries where I'm ranking on page 2 (positions 11-20) that have high impressions but low CTR, then inspect the corresponding URLs and suggest title and meta description improvements."

Claude will use the GSC tools to fetch the data, present it in an easy-to-understand format, create visualizations when helpful, and provide actionable insights based on the results.

---

## Data Visualization Capabilities

Claude can help you visualize your GSC data in various ways:

- **Trend Charts**: See how metrics change over time
- **Comparison Graphs**: Compare different time periods or dimensions
- **Performance Distributions**: Understand how your content performs across positions
- **Correlation Analysis**: Identify relationships between different metrics
- **Heatmaps**: Visualize complex datasets with color-coded representations

Simply ask Claude to "visualize" or "create a chart" when analyzing your data, and it will generate appropriate visualizations to help you understand the information better.

---

## Troubleshooting

### Python Command Not Found

On macOS, the default Python command is often `python3` rather than `python`, which can cause issues with some applications including Node.js integrations.

If you encounter errors related to Python not being found, you can create an alias:

1. Create a Python alias (one-time setup):
   ```bash
   # For macOS users:
   sudo ln -s $(which python3) /usr/local/bin/python
   
   # If that doesn't work, try finding your Python installation:
   sudo ln -s /Library/Frameworks/Python.framework/Versions/3.11/bin/python3 /usr/local/bin/python
   ```

2. Verify the alias works:
   ```bash
   python --version
   ```

This creates a symbolic link so that when applications call `python`, they'll actually use your `python3` installation.

### Claude Configuration Issues

If you're having trouble connecting:

1. Make sure all file paths in your configuration are correct and use the full path
2. Check that your service account has access to your GSC properties
3. Restart Claude Desktop after making any changes
4. Look for error messages in Claude's response when you try to use a tool
5. Ensure your virtual environment is activated when running the server manually

### Other Unexpected Issues

If you encounter any other unexpected issues during installation or usage:

1. Copy the exact error message you're receiving
2. Use ChatGPT or Claude and explain your problem in detail, including:
   - What you were trying to do
   - The exact error message
   - Your operating system
   - Any steps you've already tried
3. AI assistants can often help diagnose and resolve technical issues by suggesting specific solutions for your situation

Remember that most issues have been encountered by others before, and there's usually a straightforward solution available.

---

## Contributing

Found a bug or have an idea for improvement? We welcome your input! Open an issue or submit a pull request on GitHub.

---

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
