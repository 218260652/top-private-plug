package za.co.topprivateplug;

/** Fail closed until a controlled gateway is implemented and validated. */
final class DataSaverSecurity {
    private DataSaverSecurity() {}
    static boolean gatewayReady() { return false; }
}
