package za.co.topprivateplug;

/** Cached account details are display data; authorization stays on the server. */
final class StartupPolicy {
    static boolean autoRefresh(boolean hasToken,String tunnelState) {
        return hasToken && "Connected".equals(tunnelState);
    }
    static boolean blocksConnect(boolean busy,boolean refreshing,boolean hasSavedProfile) {
        return busy || (refreshing && !hasSavedProfile);
    }
}
