package za.co.topprivateplug;

/** Maps an account's total usage to milestones without overflowing byte counters. */
final class UsageThresholds {
    static final int[] LEVELS = {25, 50, 75, 100};
    static int reached(long quota, long remaining) {
        if (quota <= 0 || remaining < 0) return 0;
        long used = quota - Math.min(quota, remaining);
        int mask = 0;
        for (int i = 0; i < LEVELS.length; i++) {
            long threshold = (quota / 100) * LEVELS[i] + ((quota % 100) * LEVELS[i] + 99) / 100;
            if (used >= threshold) mask |= 1 << i;
        }
        return mask;
    }
    static int newlyReached(long quota, long remaining, int delivered) {
        return reached(quota, remaining) & ~delivered;
    }
}
