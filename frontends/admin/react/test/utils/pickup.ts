import { describe, expect, test } from "vitest";

import { PickupDetail } from "../../api/budy";
import {
    BOARD_STAGES,
    PICKUP_TABS,
    findPickupTab,
    formatDuration,
    formatPickupStatus,
    formatShortDay,
    pickupDaysLeft,
    pickupMilestones,
    pickupNotices,
    pickupRoute,
    pickupWaiting
} from "../../utils";

const NOW = new Date(2026, 11, 15, 14, 0, 0).getTime() / 1000;

const mockPickup = (values: Partial<PickupDetail>): PickupDetail =>
    ({
        id: 1,
        status: "to_dispatch",
        stage: "to_dispatch",
        mode: "transfer",
        overdue: false,
        order: { id: 1, reference: "BD-000001", status: "paid", total: 10 },
        store: { id: 1, name: "Norte" },
        source: { id: 2, name: "Sul" },
        created: NOW - 2 * 3600,
        since: NOW - 3600,
        notifications: [],
        events: [{ status: "to_dispatch", timestamp: NOW - 2 * 3600 }],
        ...values
    }) as PickupDetail;

describe("PickupTest", () => {
    test("test_pickup_tabs", () => {
        expect(PICKUP_TABS.map((tab) => tab.label)).toEqual([
            "Board",
            "To source",
            "To dispatch",
            "In transit",
            "To prepare",
            "Ready",
            "Overdue",
            "Collected",
            "Expired or canceled",
            "All"
        ]);

        // the board shows the stages that need work, by their flow
        expect(findPickupTab("board").stage).toBe("active");
        expect(BOARD_STAGES.map((column) => column.stage)).toEqual([
            "to_source",
            "to_dispatch",
            "in_transit",
            "to_prepare",
            "ready"
        ]);
    });

    test("test_find_pickup_tab", () => {
        expect(findPickupTab("ready").label).toBe("Ready");
        expect(findPickupTab("closed").stage).toBe("closed");
        expect(findPickupTab("unknown").value).toBe("board");
        expect(findPickupTab(null).value).toBe("board");
    });

    test("test_format_pickup_status", () => {
        expect(formatPickupStatus(mockPickup({}))).toEqual([
            "To dispatch",
            "info"
        ]);
        expect(formatPickupStatus(mockPickup({ status: "ready" }))).toEqual([
            "Ready",
            "success"
        ]);

        // a ready pickup past its deadline is overdue, and an unknown
        // status is shown as it is, without its underscores
        expect(
            formatPickupStatus(mockPickup({ status: "ready", overdue: true }))
        ).toEqual(["Overdue", "error"]);
        expect(formatPickupStatus(mockPickup({ status: "on_hold" }))).toEqual([
            "on hold",
            "default"
        ]);
    });

    test("test_pickup_route", () => {
        expect(pickupRoute(mockPickup({}))).toBe("Sul → Norte");
        expect(pickupRoute(mockPickup({ source: null }))).toBe("to Norte");
        expect(
            pickupRoute(
                mockPickup({
                    mode: "reserve",
                    source: { id: 1, name: "Norte" }
                })
            )
        ).toBe("reserved at Norte");
    });

    test("test_format_duration", () => {
        expect(formatDuration(0)).toBe("1 min");
        expect(formatDuration(-60)).toBe("1 min");
        expect(formatDuration(150)).toBe("2 min");
        expect(formatDuration(3600 * 17 + 59)).toBe("17 h");
        expect(formatDuration(86400 * 3)).toBe("3 d");
    });

    test("test_pickup_waiting", () => {
        // the wait is the one in the status of the pickup, and not the
        // one since its creation
        expect(pickupWaiting(mockPickup({}), NOW)).toBe("1 h waiting");
        expect(
            pickupWaiting(
                mockPickup({
                    status: "in_transit",
                    dispatch_date: NOW - 3 * 3600
                }),
                NOW
            )
        ).toBe("sent 3 h ago");
        expect(
            pickupWaiting(
                mockPickup({ status: "ready", deadline: NOW + 10 * 86400 }),
                NOW
            )
        ).toBe("collect by 25 Dec");

        // the dates that are not known yet fall back to the waiting
        expect(pickupWaiting(mockPickup({ status: "in_transit" }), NOW)).toBe(
            "1 h waiting"
        );
    });

    test("test_format_short_day", () => {
        expect(formatShortDay(NOW)).toBe("15 Dec");
        expect(formatShortDay(NOW + 17 * 86400)).toBe("1 Jan");

        // the end of a day in UTC is that day, even where it's already the
        // following one (e.g. in Portugal, in the summer)
        const end = Date.UTC(2027, 6, 2, 23, 59, 59) / 1000;
        expect(formatShortDay(end)).toBe("2 Jul");
    });

    test("test_pickup_notices", () => {
        expect(pickupNotices([])).toEqual([]);

        // the messages of a notification are told together, by the names of
        // their channels, apart from the ones of the same one sent again
        expect(
            pickupNotices([
                { name: "pickup.ready", channel: "http", timestamp: NOW },
                { name: "pickup.ready", channel: "nexmo", timestamp: NOW },
                { name: "pickup.custom", channel: "kafka", timestamp: NOW },
                { name: "pickup.ready", channel: "http", timestamp: NOW + 60 },
                { name: "pickup.ready", channel: "mailme", timestamp: NOW + 60 }
            ])
        ).toEqual([
            {
                name: "pickup.ready",
                label: "Ready, with the code",
                channels: "email and SMS",
                time: NOW
            },
            {
                name: "pickup.custom",
                label: "pickup.custom",
                channels: "kafka",
                time: NOW
            },
            {
                name: "pickup.ready",
                label: "Ready, with the code",
                channels: "email",
                time: NOW + 60
            }
        ]);
    });

    test("test_pickup_milestones", () => {
        const milestones = pickupMilestones(
            mockPickup({
                status: "in_transit",
                dispatch_date: NOW - 600
            })
        );
        expect(
            milestones.map((milestone) => [
                milestone.label,
                milestone.done,
                milestone.current
            ])
        ).toEqual([
            ["Sourced", true, false],
            ["Dispatched", true, false],
            ["In transit", true, true],
            ["Received", false, false],
            ["Ready", false, false],
            ["Collected", false, false]
        ]);
        expect(milestones[1].time).toBe(NOW - 600);
        expect(milestones[3].time).toBe(null);

        expect(milestones[0].time).toBe(NOW - 2 * 3600);

        // the sourcing is the last one, as set by hand for the pickups
        // that waited for their source (or had it changed)
        const events = [
            { status: "to_source", timestamp: NOW - 9000 },
            { status: "to_dispatch", timestamp: NOW - 900 },
            { status: "to_dispatch", timestamp: NOW - 300 },
            { status: "in_transit", timestamp: NOW - 60 }
        ];
        expect(pickupMilestones(mockPickup({ events: events }))[0].time).toBe(
            NOW - 300
        );
        expect(pickupMilestones(mockPickup({ events: [] }))[0].time).toBe(
            NOW - 2 * 3600
        );

        // a pickup with no source has nothing done yet
        expect(
            pickupMilestones(mockPickup({ source: null })).some(
                (milestone) => milestone.done || milestone.current
            )
        ).toBe(false);
    });

    test("test_pickup_milestones_reserve", () => {
        // an in-store reservation is never sent, its items staying in
        // the store from their reservation to their collection
        const milestones = pickupMilestones(
            mockPickup({
                mode: "reserve",
                status: "ready",
                ready_date: NOW - 60,
                events: [
                    { status: "to_source", timestamp: NOW - 9000 },
                    { status: "reserved", timestamp: NOW - 120 },
                    { status: "ready", timestamp: NOW - 60 }
                ]
            })
        );
        expect(milestones[0].time).toBe(NOW - 120);
        expect(
            milestones.map((milestone) => [
                milestone.label,
                milestone.done,
                milestone.current
            ])
        ).toEqual([
            ["Reserved", true, false],
            ["Ready", true, true],
            ["Collected", false, false]
        ]);
    });

    test("test_pickup_days_left", () => {
        expect(pickupDaysLeft(mockPickup({}), NOW)).toBe(null);
        expect(
            pickupDaysLeft(mockPickup({ deadline: NOW + 10 * 86400 }), NOW)
        ).toBe(10);

        // the last day counts as none, whatever the hour of its deadline
        expect(pickupDaysLeft(mockPickup({ deadline: NOW + 3600 }), NOW)).toBe(
            0
        );
        const end = (Math.floor(NOW / 86400) + 11) * 86400 - 1;
        expect(pickupDaysLeft(mockPickup({ deadline: end }), NOW)).toBe(10);
        expect(pickupDaysLeft(mockPickup({ deadline: end }), end - 86400)).toBe(
            1
        );
        expect(
            pickupDaysLeft(mockPickup({ deadline: NOW - 2 * 86400 }), NOW)
        ).toBe(-2);

        // a deadline that just passed is already a negative one
        expect(pickupDaysLeft(mockPickup({ deadline: NOW - 3600 }), NOW)).toBe(
            -1
        );
        expect(pickupDaysLeft(mockPickup({ deadline: NOW }), NOW)).toBe(0);
    });
});
