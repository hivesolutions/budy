/**
 * Formats a Unix timestamp (seconds) into a human-readable
 * date and time string using the browser's locale.
 */
export const formatTimestamp = (timestamp?: number): string => {
    if (timestamp === undefined || timestamp === null) return "-";
    const date = new Date(timestamp * 1000);
    return date.toLocaleString();
};

/**
 * Formats a Unix timestamp (seconds) into a compact string, its
 * time of day when it's from today, its full date and time
 * otherwise, using the browser's locale.
 */
export const formatTime = (timestamp?: number): string => {
    if (timestamp === undefined || timestamp === null) return "-";
    const date = new Date(timestamp * 1000);
    if (date.toDateString() !== new Date().toDateString()) {
        return date.toLocaleString();
    }
    return date.toLocaleTimeString();
};

/**
 * Formats a Unix timestamp (seconds) as the day and month with the
 * time of day (e.g., "24 Nov, 23:38"), with the year as well when
 * it's not from the current year (e.g., "24 Nov 2025, 23:38").
 */
export const formatDate = (timestamp?: number | null): string => {
    if (timestamp === undefined || timestamp === null) return "-";
    const date = new Date(timestamp * 1000);
    const year = date.getFullYear() !== new Date().getFullYear();
    return new Intl.DateTimeFormat("en-GB", {
        day: "numeric",
        month: "short",
        ...(year ? { year: "numeric" } : {}),
        hour: "2-digit",
        minute: "2-digit"
    }).format(date);
};

/**
 * Formats a Unix timestamp (seconds) as its full day (e.g.,
 * "Tuesday, 25 November 2026").
 */
export const formatDay = (timestamp: number): string =>
    new Intl.DateTimeFormat("en-GB", {
        weekday: "long",
        day: "numeric",
        month: "long",
        year: "numeric"
    }).format(new Date(timestamp * 1000));

/**
 * Formats a duration in seconds into a human-readable
 * string (e.g., "2h 15m", "3d 4h").
 */
export const formatDuration = (seconds?: number | null): string => {
    if (seconds === undefined || seconds === null) return "-";
    if (seconds < 60) return `${Math.floor(seconds)}s`;
    if (seconds < 3600) return `${Math.floor(seconds / 60)}m`;
    if (seconds < 86400) {
        const h = Math.floor(seconds / 3600);
        const m = Math.floor((seconds % 3600) / 60);
        return m > 0 ? `${h}h ${m}m` : `${h}h`;
    }
    const d = Math.floor(seconds / 86400);
    const h = Math.floor((seconds % 86400) / 3600);
    return h > 0 ? `${d}d ${h}h` : `${d}d`;
};

/**
 * Formats a Unix timestamp (seconds) into a relative time
 * string (e.g., "2 minutes ago", "1 hour ago").
 */
export const formatRelativeTime = (timestamp?: number): string => {
    if (timestamp === undefined || timestamp === null) return "-";
    const now = Date.now() / 1000;
    const diff = now - timestamp;
    if (diff < 60) return "just now";
    if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
    if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
    return `${Math.floor(diff / 86400)}d ago`;
};
