# Data Saver prototype

A distinct Android application ID (`za.co.datasaver.vpn`) with a black and teal interface. This branch reuses the existing Android client's connection implementation and open-source engine; it is not a production release.

The default service and update hosts are deliberately non-routable `.invalid` domains, and the client fails closed when the service has not been configured. No production VPN configuration, supplier credentials, or customer data are bundled. Do not distribute this build as a working VPN.

Before release: provide a gateway controlled by the operator, keep the supplier outbound credentials on the gateway, issue independently revocable customer credentials, enforce access and quotas at the gateway, configure and test the new service and update feed, secure and back up a new release signing key, verify package installation and actual data traffic on devices, and validate the reseller workflow end to end. No system is guaranteed impenetrable.
