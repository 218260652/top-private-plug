# Android compatibility — version 1.0.2

The installable universal APK targets Android 5.0 (API 21) and newer. It contains
armeabi-v7a, arm64-v8a, x86, and x86_64 native engines. Devices must support one
of those processor ABIs; this is not a promise about every manufacturer or future
Android release.

The application still targets API 35. Newer notification, service, network and
PendingIntent APIs have platform-version guards. Android 5 uses its supported
keystore API for the device signing key and an RSA-wrapped AES-GCM storage key.
Android 6+ keeps the existing AES keystore storage. A phone upgraded from Android
5 continues to unwrap its existing key so stored access is retained. No plaintext
storage fallback is provided.

Rebuild the pinned engine using `tools/build_xray.sh` before building the APK.
The native minimum API is 21, not just the APK manifest minimum. Four processor
variants are built, with 16 KB ELF alignment to cover both 4 KB and 16 KB page
systems. `tools/build_android.py` defaults to a universal APK; its `--abi` option
also accepts individual processor variants. Supply the existing owner keystore
for updates. The release uses version code 102 and supports v1/v2/v3 signatures.
Do not publish the owner keystore or its password.

The saved-profile tunnel-first connection sequence and account/device policies
are retained. First activation/profile saving requires network reachability.
Carrier and device connectivity must be tested on the target phone.

Validation: Java compilation, release-signature verification, API 21 native
binary notes and packaged ABI inspection, plus 115 automated checks including
notification and PendingIntent branches for API levels 21 through 35. Physical
Android 5 device operation has not been verified in this workspace.


## Restart fix — version 1.0.3

Version code 103 keeps the API 21 native engines, four processor ABIs, 16 KB
alignment and the owner signing identity. The disconnected Activity does not
start background account requests. Connect uses the saved profile first; account
checks and usage refreshes then use a client that requires the tunnel route.
Losing that route cannot switch an in-flight refresh to direct HTTPS.

The last confirmed account details, selected profile and network are encrypted
and scoped to the saved token and service origin. They are restored for display
when the Activity is recreated. They do not grant offline browsing or bypass
server expiry, suspension, quota, device limits or fresh connection leases.
Existing installations without an account snapshot can still reconnect using
their already saved profile. The snapshot is filled after the next successful
account response. Logout and changing the service origin clear the scoped data.

Cached graphs can be viewed without a direct account request. Manual replacement
of connection settings remains an explicit action requiring reachability and
blocks overlapping Connect while those settings are being saved.

Regression checks cover encrypted cache recreation, token/origin changes,
corrupt cache isolation, omitted cached leases, disconnected refresh making no
requests, tunnel-only refresh routing, and reconnect cleanup on old Android.
Physical carrier/reopen testing is still required on the user's phone.
