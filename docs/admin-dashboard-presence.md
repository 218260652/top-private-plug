# Admin dashboard: usage and device visibility

The overview and account cards show trial and paid data usage, registered devices
and recently connected devices. Each card shows the shared or single-device
limit, remaining allowance, expiry, uploaded/downloaded totals and account status.
Trial and paid filters, status filtering and account-reference search are provided.
All existing import, activation-code creation, edit/renew, pause, suspend, resume
and delete controls are retained.

## Count definitions

- Registered devices: trial public-key registrations, or the current bound paid
  device (maximum one). Disconnecting does not remove registrations.
- Connected devices: distinct device keys with a recent app session report. The
  imported Xray window is 30 seconds; legacy gateway presence uses 10 seconds.
  Overlapping legacy/imported reports for one key count once. Trial sessions
  whose registration was reset are excluded. Non-active accounts show zero live.
- The app's initial connection lease and later heartbeat reports both update
  presence. This is recent app activity, not proof of an open upstream socket or
  successful browsing. Dropped connections can remain visible until lease expiry.
- Total data used comes from the account's shared used counter. Upload/download
  splits come from accounted usage rows, normalized to integers for PostgreSQL
  SUM(bigint) compatibility. Trial devices share one allowance and expiry.

The dashboard updates every 10 seconds while visible and signed in, with a manual
Refresh button and last-update timestamp. Stale updates are marked. Authentication
state generations reject late refresh results after sign-out. Polling preserves
search/filter controls, edit-form drafts and open account details.

No schema migration, new grants or account resets are required. Aggregate CTEs
avoid per-account database round trips. No raw public keys, code hashes, imported
server credentials or activation codes are added to the account response.

## Visual and functional verification

The gold/navy layout includes trial/paid summaries, responsive account cards,
subtle metric/live-state animation and reduced-motion support. Desktop and 320px/390px
mobile browser checks covered sign-in, summary counts, trial/paid/status/search
filters, escaping an HTML-like account label, preserving expanded details across
refresh, account editor opening, import-template controls, activity log,
reduced-motion styles, mobile overflow and sign-out with a delayed state response.

`python -m unittest discover -q`: 125 tests run, 14 optional checks skipped,
remaining checks pass. New telemetry tests cover trial/paid counts, usage splits,
heartbeat expiry, disconnect, device reset, paused accounts, duplicate reports and
orphaned trial leases. `node --check backend/static/admin.js` also passes.
The new aggregate query was executed read-only against PostgreSQL before deploy.

For local UI verification only, run tools/admin_preview.py (local sample database)
and then tools/verify_admin_ui.py with CHROME_BIN set to a compatible headless
browser when needed. Preview data is not used by production or deployment.
