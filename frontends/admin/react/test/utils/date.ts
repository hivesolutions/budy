import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";

import {
    formatDate,
    formatDay,
    formatRelativeTime,
    formatTimestamp
} from "../../utils";

const NOW = new Date(2026, 9, 15, 14, 33, 12).getTime() / 1000;

describe("DateTest", () => {
    beforeEach(() => {
        vi.useFakeTimers();
        vi.setSystemTime(NOW * 1000);
    });

    afterEach(() => {
        vi.useRealTimers();
    });

    test("test_format_timestamp", () => {
        // the timestamps are shown in the conventions of the rest
        // of the admin, whatever the locale of the browser
        expect(formatTimestamp(NOW)).toBe("15/10/2026, 14:33:12");
        expect(formatTimestamp(undefined)).toBe("-");
    });

    test("test_format_date", () => {
        // the dates of the current year leave out their year, the
        // time of day being in 24 hours, as the rest of the admin
        expect(
            formatDate(new Date(2026, 10, 24, 23, 38).getTime() / 1000)
        ).toBe("24 Nov, 23:38");
        expect(formatDate(new Date(2026, 0, 3, 9, 5).getTime() / 1000)).toBe(
            "3 Jan, 09:05"
        );
        expect(formatDate(new Date(2025, 11, 31, 18, 0).getTime() / 1000)).toBe(
            "31 Dec 2025, 18:00"
        );
        expect(formatDate(undefined)).toBe("-");
        expect(formatDate(null)).toBe("-");
    });

    test("test_format_day", () => {
        expect(formatDay(NOW)).toBe("Thursday, 15 October 2026");
    });

    test("test_format_relative_time", () => {
        expect(formatRelativeTime(NOW - 10)).toBe("just now");
        expect(formatRelativeTime(NOW - 120)).toBe("2m ago");
        expect(formatRelativeTime(NOW - 3 * 3600)).toBe("3h ago");
        expect(formatRelativeTime(NOW - 2 * 86400)).toBe("2d ago");
        expect(formatRelativeTime(undefined)).toBe("-");
    });
});
