import { Pickup, PickupCounts, PickupDetail, PickupMessage } from "../api/budy";
import { Variant } from "./order";

export type PickupTab =
    | "board"
    | "to_source"
    | "to_dispatch"
    | "in_transit"
    | "to_prepare"
    | "ready"
    | "overdue"
    | "collected"
    | "closed"
    | "all";

export interface PickupTabInfo {
    value: PickupTab;
    label: string;
    stage: string;
    count: Exclude<keyof PickupCounts, "shop">;
}

/**
 * The tabs of the store pickups, the board of the stages that need
 * work (the default) and a list per stage, as the orders are.
 */
export const PICKUP_TABS: PickupTabInfo[] = [
    { value: "board", label: "Board", stage: "active", count: "active" },
    {
        value: "to_source",
        label: "To source",
        stage: "to_source",
        count: "to_source"
    },
    {
        value: "to_dispatch",
        label: "To dispatch",
        stage: "to_dispatch",
        count: "to_dispatch"
    },
    {
        value: "in_transit",
        label: "In transit",
        stage: "in_transit",
        count: "in_transit"
    },
    {
        value: "to_prepare",
        label: "To prepare",
        stage: "to_prepare",
        count: "to_prepare"
    },
    { value: "ready", label: "Ready", stage: "ready", count: "ready" },
    { value: "overdue", label: "Overdue", stage: "overdue", count: "overdue" },
    {
        value: "collected",
        label: "Collected",
        stage: "collected",
        count: "collected"
    },
    {
        value: "closed",
        label: "Expired or canceled",
        stage: "closed",
        count: "closed"
    },
    { value: "all", label: "All", stage: "all", count: "all" }
];

/**
 * The columns of the board, the stages of the pickups that need work,
 * by the order of their flow.
 */
export const BOARD_STAGES: {
    stage: string;
    label: string;
    variant: Variant;
}[] = [
    { stage: "to_source", label: "To source", variant: "warning" },
    { stage: "to_dispatch", label: "To dispatch", variant: "info" },
    { stage: "in_transit", label: "In transit", variant: "info" },
    { stage: "to_prepare", label: "To prepare", variant: "info" },
    { stage: "ready", label: "Ready", variant: "success" }
];

export const PICKUP_STATUS = new Map<string, [string, Variant]>([
    ["to_source", ["To source", "warning"]],
    ["to_dispatch", ["To dispatch", "info"]],
    ["in_transit", ["In transit", "info"]],
    ["at_store", ["At the store", "info"]],
    ["reserved", ["Reserved in store", "info"]],
    ["ready", ["Ready", "success"]],
    ["collected", ["Collected", "default"]],
    ["expired", ["Expired", "error"]],
    ["canceled", ["Canceled", "error"]]
]);

export const NOTIFICATIONS = new Map<string, string>([
    ["pickup.ready", "Ready, with the code"],
    ["pickup.reminder", "Reminder"],
    ["pickup.last_call", "Last call"],
    ["pickup.collected", "Collected"]
]);

/**
 * The names of the channels of the notifications, by the handler of
 * budy that sends them (the email being sent by the store or by Mailme).
 */
export const CHANNELS = new Map<string, string>([
    ["http", "email"],
    ["mailme", "email"],
    ["nexmo", "SMS"]
]);

export const findPickupTab = (value: string | null): PickupTabInfo =>
    PICKUP_TABS.find((tab) => tab.value === value) ?? PICKUP_TABS[0];

/**
 * Formats the status of a pickup, a ready pickup past its deadline
 * being shown as overdue.
 */
export const formatPickupStatus = (pickup: Pickup): [string, Variant] => {
    if (pickup.overdue) return ["Overdue", "error"];
    return (
        PICKUP_STATUS.get(pickup.status) ?? [
            pickup.status.replace(/_/g, " "),
            "default"
        ]
    );
};

/**
 * Describes the route of the items of a pickup, from the store that
 * sends them to the pickup store, or the store that holds them for an
 * in-store reservation (or that hosts the pickup to be sourced).
 */
export const pickupRoute = (pickup: Pickup): string => {
    if (!pickup.source) return `to ${pickup.store.name}`;
    if (pickup.mode === "reserve") return `reserved at ${pickup.store.name}`;
    return `${pickup.source.name} → ${pickup.store.name}`;
};

/**
 * Formats a duration (in seconds) as the largest unit that fits it,
 * from minutes to days (e.g. "17 h").
 */
export const formatDuration = (seconds: number): string => {
    const value = Math.max(seconds, 0);
    if (value < 3600) return `${Math.max(Math.floor(value / 60), 1)} min`;
    if (value < 86400) return `${Math.floor(value / 3600)} h`;
    return `${Math.floor(value / 86400)} d`;
};

/**
 * Describes the time a pickup waits at its stage, as shown in its card
 * (e.g. "17 h waiting" or "collect by 13 Dec"), with the time (in
 * seconds since the epoch) it's measured at.
 */
export const pickupWaiting = (pickup: Pickup, now: number): string => {
    if (pickup.status === "in_transit" && pickup.dispatch_date) {
        return `sent ${formatDuration(now - pickup.dispatch_date)} ago`;
    }
    if (pickup.status === "ready" && pickup.deadline) {
        return `collect by ${formatShortDay(pickup.deadline)}`;
    }
    return `${formatDuration(now - pickup.since)} waiting`;
};

/**
 * Formats the day of a deadline as its day of the month and month (e.g.
 * "13 Dec"), in UTC, as it's the one that the customer was told.
 */
export const formatShortDay = (timestamp: number): string =>
    new Date(timestamp * 1000).toLocaleDateString("en-GB", {
        day: "numeric",
        month: "short",
        timeZone: "UTC"
    });

export interface Notice {
    name: string;
    label: string;
    channels: string;
    time: number;
}

/**
 * The notifications sent to the customer of a pickup, oldest first, each
 * one with the channels it was sent through (e.g. "email and SMS"), as
 * the messages of a notification share its time.
 */
export const pickupNotices = (messages: PickupMessage[]): Notice[] => {
    const groups = new Map<string, PickupMessage[]>();
    for (const message of messages) {
        const key = `${message.name}:${message.timestamp}`;
        groups.set(key, [...(groups.get(key) ?? []), message]);
    }
    return Array.from(groups.values()).map((group) => ({
        name: group[0].name,
        label: NOTIFICATIONS.get(group[0].name) ?? group[0].name,
        channels: Array.from(
            new Set(
                group.map(({ channel }) => CHANNELS.get(channel) ?? channel)
            )
        ).join(" and "),
        time: group[0].timestamp
    }));
};

export interface Milestone {
    label: string;
    time: number | null;
    done: boolean;
    current: boolean;
}

/**
 * The milestones of a pickup, from its sourcing to its collection, an
 * in-store reservation skipping the dispatch, the transit and the
 * reception of its parcel (as the items never leave the store).
 *
 * The time of the sourcing is the one of the last time a source was
 * set (by hand, for the pickups that no single store holds).
 */
export const pickupMilestones = (
    pickup: Pickup & Pick<PickupDetail, "events">
): Milestone[] => {
    const status = pickup.mode === "reserve" ? "reserved" : "to_dispatch";
    const sourced =
        pickup.events.filter((event) => event.status === status).pop()
            ?.timestamp ?? pickup.created;
    const steps: [string, number | null | undefined][] =
        pickup.mode === "reserve"
            ? [
                  ["Reserved", sourced],
                  ["Ready", pickup.ready_date],
                  ["Collected", pickup.collect_date]
              ]
            : [
                  ["Sourced", pickup.source ? sourced : null],
                  ["Dispatched", pickup.dispatch_date],
                  ["In transit", pickup.dispatch_date],
                  ["Received", pickup.receive_date],
                  ["Ready", pickup.ready_date],
                  ["Collected", pickup.collect_date]
              ];
    const reached = steps.filter(([, time]) => Boolean(time)).length;
    return steps.map(([label, time], index) => ({
        label,
        time: time ?? null,
        done: Boolean(time),
        current: index === reached - 1
    }));
};

/**
 * The days left for a ready pickup to be collected, zero in its last
 * (UTC) day, negative once its deadline passed, none when it has no
 * deadline.
 */
export const pickupDaysLeft = (pickup: Pickup, now: number): number | null => {
    if (!pickup.deadline) return null;
    const days = Math.floor(pickup.deadline / 86400) - Math.floor(now / 86400);
    return pickup.deadline < now ? Math.min(days, -1) : days;
};
