# Salvation Mahumane VPN 1.0.7 — version code 107

This maintenance update fixes update-controller lifecycle failures discovered after 1.0.6. It preserves the application ID, owner signing certificate, API 21 minimum / API 35 target, all four native ABIs, saved account identity, tunnel-first activation/recovery, quota rules and server assignments. No backend record or authentication rule needs to change.

## Fixes

- Closing an activity while its download task was queued could discard the task before its `finally` block released the process-wide transfer permit. Future downloads would remain blocked. Closing now stops new work, disconnects active requests and lets queued work run its cancellation/cleanup path.
- Cancelling during APK package verification previously allowed the verified file to be staged and the automatic installer path to continue. Cancellation and staging now share a short lock, with explicit cancellation checks after verification and before installer handoff.
- Installer verification stays gated until its UI callback completes, preventing repeated taps from scheduling duplicate handoffs. A destroyed activity cannot launch the installer. Automatic installation handoff is queued only after download cleanup releases its transfer reservation.

## Verification

136 automated tests pass with no skips. The new test executes production download/install/cancel/close orchestration with controlled verifier and Android/UI adapters. It reproduces the 1.0.6 transfer-permit leak and exercises queued destruction, cancellation during verification, normal byte-validated staging, duplicate install taps and destruction before installer handoff. Existing byte-validation and trust-boundary tests also pass.

Owner-signed universal and separate arm64-v8a, armeabi-v7a, x86 and x86_64 APKs are built and checked against certificate SHA-256 `faba19161223f5eca361ef3741c1f8ceb8a202ef72804dfbfb401baaa352fa51`. Public APK downloads are checked by downloading and comparing hashes. Per-ABI feeds retain package, size, checksum, version, architecture and minimum-SDK metadata. The release-upload function is closed after publication. CI remains a debug-pilot build with customer publication disabled.

Primary manifests remain at `https://wfqsmsmozqvwuejpftfh.supabase.co/storage/v1/object/public/vpn-releases/updates/`, with latest.json and the four ABI JSON files. A 1.0.6 client should offer 1.0.7 through Notifications → Check for updates. Android still requires the customer's installation permission and confirmation; this is not silent installation. Older clients affected by the legacy host's HTTP 403 can install the signed APK manually over the existing app.

## Limits and phone acceptance

Country endpoints are unchanged: South Africa 1 and South Africa 2 are still not verified, and no additional country has been established. Existing assigned profiles remain available with location unverified. No new endpoint, country or successful carrier connection is claimed.

Real MTN/Telkom browsing, hotspot interface binding, UI/rotation and Android's installer still need phone testing. The new lifecycle tests run orchestration through adapters rather than on an Android emulator. Proxy sharing still supports authenticated HTTPS CONNECT on port 443 only, with eight concurrent proxy connections; compatible proxy-aware apps are required. The 1.0.6 native routing/accounting fixture remains the relevant sharing evidence, not a real supplier exit verification.

Install over the existing application without uninstalling, preserving saved access and the device key. To test the update flow from 1.0.6: open Notifications, check for updates, download 1.0.7, grant Android installation permission if requested and approve installation. Confirm saved access remains present afterward.
