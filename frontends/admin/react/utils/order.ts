import { Address, Order, Store } from "../api/budy";

export type Variant = "default" | "success" | "error" | "warning" | "info";

export type OrderTab =
    | "all"
    | "unpaid"
    | "invoice"
    | "ship"
    | "pickup"
    | "omni"
    | "sent"
    | "closed"
    | "canceled";

export interface OrderTabInfo {
    value: OrderTab;
    label: string;
    filters: string[];
}

/**
 * The tabs of the orders list, each with the filters of the admin
 * API (as name, operator and value) of the orders it lists, the
 * same filters being used to count them.
 */
export const ORDER_TABS: OrderTabInfo[] = [
    { value: "all", label: "All", filters: [] },
    {
        value: "unpaid",
        label: "Unpaid",
        filters: ["status:equals:waiting_payment"]
    },
    {
        value: "invoice",
        label: "To invoice",
        filters: ["status:equals:paid"]
    },
    {
        value: "ship",
        label: "To ship",
        filters: ["status:equals:invoiced", "store:is_null"]
    },
    {
        value: "pickup",
        label: "Store pickup",
        filters: ["status:in:invoiced;sent", "store:not_null"]
    },
    {
        value: "omni",
        label: "Not in Omni",
        filters: [
            "paid:equals:true",
            "status:not_equals:canceled",
            "meta.omni_timestamp:is_null"
        ]
    },
    { value: "sent", label: "Sent", filters: ["status:equals:sent"] },
    {
        value: "closed",
        label: "Closed",
        filters: ["status:in:received;completed"]
    },
    {
        value: "canceled",
        label: "Canceled or returned",
        filters: ["status:in:canceled;returned"]
    }
];

/**
 * The labels and the variants of the statuses of the orders.
 */
export const ORDER_STATUS = new Map<string, [string, Variant]>([
    ["created", ["Created", "default"]],
    ["waiting_payment", ["Waiting payment", "warning"]],
    ["paid", ["Paid", "info"]],
    ["invoiced", ["Invoiced", "info"]],
    ["sent", ["Sent", "info"]],
    ["received", ["Received", "success"]],
    ["completed", ["Completed", "success"]],
    ["returned", ["Returned", "error"]],
    ["canceled", ["Canceled", "error"]]
]);

/**
 * The labels of the payment methods, by the type of the payment
 * of budy (as named by its payment engines).
 */
export const PAYMENT_METHODS = new Map([
    ["visa", "Card"],
    ["mastercard", "Card"],
    ["american_express", "Card"],
    ["stripe_sca", "Card"],
    ["multibanco", "Multibanco"],
    ["mbway", "MB WAY"],
    ["paypal", "PayPal"]
]);

/**
 * The pattern of the tracking numbers of CTT (e.g. "RR123456789PT"),
 * searched in their own field instead of the reference.
 */
const TRACKING_PATTERN = /^[a-z]{2}\d{9}[a-z]{2}$/i;

/**
 * Finds the tab with the provided value, the first one (all the
 * orders) when there's none (e.g. an unknown value in the address).
 */
export const findOrderTab = (value: string | null): OrderTabInfo =>
    ORDER_TABS.find((tab) => tab.value === value) ?? ORDER_TABS[0];

/**
 * Formats the status of an order, its value with the underscores
 * replaced when it's not a known status.
 */
export const formatOrderStatus = (status: string): [string, Variant] =>
    ORDER_STATUS.get(status) ?? [status.replace(/_/g, " "), "default"];

/**
 * Retrieves the payment state of an order, refunded when a paid
 * order is canceled or returned.
 */
export const orderPayment = (order: Order): [string, Variant] => {
    if (!order.paid) {
        if (order.status === "waiting_payment") {
            return ["Waiting payment", "warning"];
        }
        return ["Not paid", "default"];
    }
    if (["canceled", "returned"].includes(order.status)) {
        return ["Refunded", "error"];
    }
    return ["Paid", "success"];
};

/**
 * Retrieves the fulfilment state of an order, its delivery being
 * a pickup at a store (instead of a parcel) when it has a store,
 * null when the order is not paid yet.
 */
export const orderFulfilment = (order: Order): [string, Variant] | null => {
    const pickup = Boolean(order.store);
    switch (order.status) {
        case "created":
        case "waiting_payment":
            return null;
        case "paid":
            return ["Unfulfilled", "warning"];
        case "sent":
            return [pickup ? "Ready for pickup" : "Sent", "info"];
        case "received":
            return [pickup ? "Picked up" : "Delivered", "success"];
        default:
            return formatOrderStatus(order.status);
    }
};

/**
 * Retrieves the moment (in seconds) at which the order was imported
 * into Omni, null when it was not imported.
 */
export const orderOmniTime = (order: Order): number | null => {
    const timestamp = order.meta?.omni_timestamp;
    return typeof timestamp === "number" ? timestamp : null;
};

/**
 * Retrieves the payment method of an order (e.g. "Card" or "MB WAY"),
 * as named by its payment engine when it's not a known one, null
 * when it has none.
 */
export const orderPaymentMethod = (order: Order): string | null => {
    const data = order.payment_data as Record<string, unknown> | undefined;
    const type = data?.type;
    if (typeof type !== "string" || !type) return null;
    return PAYMENT_METHODS.get(type) ?? type;
};

/**
 * Formats the name of a person (of an address or of an account), its
 * first and last names, null when it has neither.
 */
export const formatName = (
    person?: { first_name?: string | null; last_name?: string | null } | null
): string | null => {
    if (!person) return null;
    const name = [person.first_name, person.last_name]
        .filter(Boolean)
        .join(" ")
        .trim();
    return name || null;
};

/**
 * Retrieves the name of the customer of an order, the one of its
 * shipping (or billing) address, loaded in the order or among the
 * provided addresses (by their identifier), or of its account, null
 * when none of them has a name (e.g. a guest order with no address).
 */
export const orderCustomer = (
    order: Order,
    addresses?: Map<number, Address>
): string | null => {
    for (const reference of [order.shipping_address, order.billing_address]) {
        const address =
            reference && typeof reference === "object"
                ? reference
                : typeof reference === "number"
                  ? addresses?.get(reference)
                  : undefined;
        const name = formatName(address);
        if (name) return name;
    }
    if (order.account && typeof order.account === "object") {
        return formatName(order.account);
    }
    return null;
};

/**
 * Retrieves the identifiers of the (not loaded) addresses of the
 * provided orders, each one once, so that they're loaded at once.
 */
export const orderAddressIds = (orders: Order[]): number[] =>
    Array.from(
        new Set(
            orders.flatMap((order) =>
                [order.shipping_address, order.billing_address].filter(
                    (reference): reference is number =>
                        typeof reference === "number"
                )
            )
        )
    );

/**
 * Retrieves the field of the orders searched by the provided query,
 * the email for an email, the tracking number for a tracking number
 * of CTT and the reference (the default one) otherwise.
 */
export const searchField = (query: string): string | undefined => {
    const value = query.trim();
    if (value.includes("@")) return "email";
    if (TRACKING_PATTERN.test(value)) return "tracking_number";
    return undefined;
};

/**
 * Retrieves the URL of the tracking of the parcel of an order, only
 * when it's a web (HTTP or HTTPS) one, so that no other kind of URL
 * (e.g. a script one) is ever linked, null otherwise.
 */
export const orderTrackingUrl = (order: Order): string | null => {
    if (!order.tracking_url) return null;
    try {
        const url = new URL(order.tracking_url);
        if (!["http:", "https:"].includes(url.protocol)) return null;
        return order.tracking_url;
    } catch {
        return null;
    }
};

/**
 * Retrieves the name of the store of an order, from the order itself
 * when its store is loaded, otherwise from the provided stores (by
 * its identifier), null when it has no store.
 */
export const orderStore = (
    order: Order,
    stores?: Map<number, Store>
): string | null => {
    const store = order.store;
    if (store === null || store === undefined) return null;
    if (typeof store === "object") return store.name;
    return stores?.get(store)?.name ?? `Store ${store}`;
};

/**
 * Formats an amount in the provided currency (e.g. "€1,234.56"),
 * as a plain number with two decimals when the currency is not
 * known or not valid.
 */
export const formatMoney = (
    amount?: number | null,
    currency?: string | null
): string => {
    if (amount === undefined || amount === null) return "-";
    if (currency) {
        try {
            return new Intl.NumberFormat(undefined, {
                style: "currency",
                currency: currency
            }).format(amount);
        } catch {
            // falls back to the plain number, as the currency
            // is not a valid one (e.g. a legacy code)
        }
    }
    return amount.toFixed(2);
};

export interface OrderFigures {
    sales: number;
    orders: number;
    average: number;
    units: number;
}

/**
 * Sums the figures of the provided (paid) orders that were paid in
 * the period of the provided length (in seconds) ending at the
 * provided moment: their sales, their number, the average of their
 * totals and the units they sold.
 */
export const orderFigures = (
    orders: Order[],
    end: number,
    length: number
): OrderFigures => {
    const period = orders.filter(
        (order) =>
            order.date !== undefined &&
            order.date !== null &&
            order.date > end - length &&
            order.date <= end
    );
    const sales = period.reduce((total, order) => total + order.total, 0);
    return {
        sales: sales,
        orders: period.length,
        average: period.length ? sales / period.length : 0,
        units: period.reduce((total, order) => total + (order.quantity ?? 0), 0)
    };
};

/**
 * Formats the change of a figure from its previous value (e.g.
 * "▲ 12.5%"), with its direction, null when it can't be compared
 * (as there was no previous value).
 */
export const formatChange = (
    current: number,
    previous: number
): [string, "up" | "down" | "flat"] | null => {
    if (!previous) return null;
    const change = ((current - previous) / previous) * 100;
    if (Math.abs(change) < 0.05) return ["0.0%", "flat"];
    return [
        `${change > 0 ? "▲" : "▼"} ${Math.abs(change).toFixed(1)}%`,
        change > 0 ? "up" : "down"
    ];
};

/**
 * Formats a count with the separator of the thousands
 * (e.g. "3,031").
 */
export const formatCount = (count: number): string =>
    count.toLocaleString("en-GB");

/**
 * Formats a quantity, without decimals when it's a whole
 * number (as most of them are).
 */
export const formatQuantity = (quantity?: number | null): string => {
    if (quantity === undefined || quantity === null) return "-";
    return Number.isInteger(quantity) ? String(quantity) : quantity.toFixed(2);
};
