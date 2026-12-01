# Salvation Mahumane VPN 1.0.6 — version code 106

Prepared and verified on 1 December 2026. Application ID `za.co.salvationmahumane.vpn`, Java package unchanged, minimum API 21, target API 35. Four native ABIs retained in the universal build and offered separately: arm64-v8a, armeabi-v7a, x86, x86_64. Every customer APK is owner-signed with SHA-256 certificate `faba19161223f5eca361ef3741c1f8ceb8a202ef72804dfbfb401baaa352fa51` and v1/v2/v3 signatures.

Install over the existing app without uninstalling. Saved access, device keys, expiry and account quota remain intact. The 1.0.5 reactivation fix is retained; revoked logins still require a valid activation code. No customer accounts, device registrations, carrier assignments or profile credentials were changed for this release.

## Customer changes

- Authenticated, bounded local HTTPS CONNECT sharing. It is off by default, binds a selected private local interface, allows only same-subnet clients, and accepts HTTPS on port 443. Its dedicated loopback SOCKS upstream is routed explicitly to the VPN outbound. Private destinations are blocked. Disconnect, reconnect and account failure stop sharing; re-enable manually after reconnecting. Native outbound counters include shared bytes. This remains app-reported accounting, not supplier-enforced billing.
- Assigned-server selection is separate from carrier selection. Country labels require stored exit evidence; legacy profiles remain usable with location unverified. Manual selection persists encrypted and is never silently replaced when unavailable. A one-shot Best measured option ranks recently successful, version-matched HTTPS measurements within the selected verified country, valid for 15 minutes; it does not continuously switch or benchmark all profiles. No measurements are fabricated.
- Dashboard controls attach a display name, country, verification date, public exit IP, two independent source references, provider information and conflict status to existing profiles. Replacing a profile clears its location evidence. A verified endpoint/exit cannot be advertised under two different names. Existing account assignment and enabled controls remain authoritative.
- Update cancellation, serialised transfers across activity recreation, interrupted download cleanup, re-verification before installation, architecture/minimum-API checks, and retained Android installation permission/confirmation. Downloads are HTTPS-only, path-restricted, size/hash/package/version/certificate-checked. No silent installation.
- Clearer server/sharing/update access, removed decorative blank space and visible Cell C plan options, larger metric labels, and honest recent-heartbeat wording on the dashboard. Black/gold and MTN + Telkom branding retained.

## Distribution

Primary manifests: `https://wfqsmsmozqvwuejpftfh.supabase.co/storage/v1/object/public/vpn-releases/updates/` followed by `latest.json`, `arm64-v8a.json`, `armeabi-v7a.json`, `x86.json`, or `x86_64.json`.

The same origin's `downloads/` contains the four version 1.0.6 APKs. Supabase Storage contains public release files only; no public write policy or customer-data grants were added. A short-lived, authenticated upload function with a separate random permit was used for release transfer and is closed after publication. No credentials or signing passwords are included in source or manifests.

The old chatgpt.site host returned Cloudflare error 1010 / HTTP 403 in this workspace. Its original release feed was still 1.0.0. New clients use the independently verified Storage feeds. Customers who cannot update through the legacy host must install the signed 1.0.6 APK manually once, over the existing app, then use Notifications → Check for updates for future releases. No claim is made that the old host's Cloudflare restriction is fixed.

## Country verification and connectivity investigation

All 16 enabled imported profiles were attempted using the Xray 25.3.6 desktop reference engine. The workspace requires an HTTP egress gateway; both direct attempts and a gateway-compatible chain produced no successful public HTTPS exit response. This does not diagnose supplier/carrier reachability on Android, and the desktop reference core is not the modified Android core. No public exit IP was obtained, so independent country/provider cross-checks could not be completed. No country, exact city or second South African endpoint was invented or assigned.

South Africa 1: **unavailable / not verified**. South Africa 2: **unavailable / not verified**. Other verified countries: **none established in this environment**. Existing assigned connections remain available under their real profile names with location unverified. Working supplier-authorised endpoints and successful tunneled HTTPS/exit tests are needed before publishing country labels. A second profile name using one endpoint is not a second server.

## Validation

- 135 automated tests passed, with no skips, including paid one-device and trial 50-device rules, saved-profile startup and reactivation, encrypted persistence, access denial and lease handling, update source trust and streaming byte validation, server metadata/migration compatibility, location evidence invalidation and duplicate-endpoint rejection, measured-server ranking, and real Java proxy sockets with authentication/capacity/shutdown checks. Loopback replaces private-interface discovery in the relay test because this workspace has no private LAN interface; Android hotspot binding is not claimed tested.
- Production Java TunnelConfig-generated sharing routes parsed and ran in a native Xray fixture. A verified local HTTPS response traversed the configured outbound tag; outbound quota counters recorded 1,909 uplink and 3,122 downlink bytes. Private-target attempts and arbitrary control-proxy destinations were blocked. This fixture checks routing/accounting, not a supplier tunnel or country.
- Existing backend `/health` returned HTTP 200. Supabase health and security/performance checks completed without warning/critical issues before and after the location migration. The new table has RLS and a backend-role-only policy; no public customer-data access was granted.
- APK package, version, SDK levels, native libraries and owner signatures verified. JavaScript and shell syntax checks passed. CI continues to build a debug pilot; customer release publishing remains disabled in CI. Java setup now precedes the full test suite so Java tests cannot be skipped there.

## Remaining phone tests

No Android emulator/adb or `/dev/kvm` was available. UI rendering, rotation, large text, Android installer handoff and notification permission have not been physically validated in this workspace. On Samsung A05s / Android 15, install over the existing app, verify saved access and tunnel-first startup, account reactivation if required, actual MTN/Telkom HTTPS browsing, background/foreground and mobile-network changes, prompt cancellation/disconnect, and trial/paid quota/expiry behaviour. Test sharing from another proxy-capable device; confirm its exit IP matches the phone, usage increases and traffic stops after disconnect or account rejection. Test Update permission and Android confirmation with a future newer signed release. Some Wi-Fi proxy settings cannot enter credentials; use a compatible authenticated proxy client. Plain HTTP, UDP and proxy-ignoring apps are unsupported.
