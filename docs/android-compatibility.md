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
