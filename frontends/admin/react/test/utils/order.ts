import { describe, expect, test } from "vitest";

import { Order } from "../../api/budy";
import {
    ORDER_TABS,
    findOrderTab,
    formatMoney,
    formatOrderStatus,
    formatQuantity,
    orderFulfilment,
    orderOmniTime,
    orderPayment,
    orderPaymentMethod,
    orderStore,
    orderTrackingUrl
} from "../../utils";

const mockOrder = (values: Partial<Order>): Order =>
    ({
        id: 1,
        reference: "BD-000001",
        status: "paid",
        paid: true,
        created: 100,
        total: 10,
        ...values
    }) as Order;

describe("OrderTest", () => {
    test("test_order_tabs", () => {
        expect(ORDER_TABS.map((tab) => tab.label)).toEqual([
            "All",
            "Unpaid",
            "To invoice",
            "To ship",
            "Store pickup",
            "Not in Omni",
            "Sent",
            "Closed",
            "Canceled or returned"
        ]);

        // every filter is made of a name, an operator and a value (left
        // out by the operators without one) as expected by the admin API
        for (const tab of ORDER_TABS) {
            for (const filter of tab.filters) {
                expect(filter).toMatch(/^[a-z_.]+:[a-z_]+(:[a-z_;]+)?$/);
            }
        }
    });

    test("test_find_order_tab", () => {
        expect(findOrderTab("ship").filters).toEqual([
            "status:equals:invoiced",
            "store:is_null"
        ]);
        expect(findOrderTab("pickup").filters).toEqual([
            "status:in:invoiced;sent",
            "store:not_null"
        ]);
        expect(findOrderTab(null).value).toBe("all");
        expect(findOrderTab("unknown").value).toBe("all");
        expect(findOrderTab("constructor").value).toBe("all");
    });

    test("test_format_order_status", () => {
        expect(formatOrderStatus("waiting_payment")).toEqual([
            "Waiting payment",
            "warning"
        ]);
        expect(formatOrderStatus("received")).toEqual(["Received", "success"]);
        expect(formatOrderStatus("canceled")).toEqual(["Canceled", "error"]);
        expect(formatOrderStatus("on_hold")).toEqual(["on hold", "default"]);
    });

    test("test_order_payment", () => {
        expect(
            orderPayment(mockOrder({ status: "waiting_payment", paid: false }))
        ).toEqual(["Waiting payment", "warning"]);
        expect(
            orderPayment(mockOrder({ status: "created", paid: false }))
        ).toEqual(["Not paid", "default"]);
        expect(
            orderPayment(mockOrder({ status: "canceled", paid: false }))
        ).toEqual(["Not paid", "default"]);
        expect(orderPayment(mockOrder({ status: "sent" }))).toEqual([
            "Paid",
            "success"
        ]);

        // a paid order that is canceled or returned is refunded
        expect(orderPayment(mockOrder({ status: "canceled" }))).toEqual([
            "Refunded",
            "error"
        ]);
        expect(orderPayment(mockOrder({ status: "returned" }))).toEqual([
            "Refunded",
            "error"
        ]);
    });

    test("test_order_fulfilment", () => {
        expect(orderFulfilment(mockOrder({ status: "created" }))).toBe(null);
        expect(orderFulfilment(mockOrder({ status: "waiting_payment" }))).toBe(
            null
        );
        expect(orderFulfilment(mockOrder({ status: "paid" }))).toEqual([
            "Unfulfilled",
            "warning"
        ]);
        expect(orderFulfilment(mockOrder({ status: "invoiced" }))).toEqual([
            "Invoiced",
            "info"
        ]);
        expect(orderFulfilment(mockOrder({ status: "sent" }))).toEqual([
            "Sent",
            "info"
        ]);
        expect(orderFulfilment(mockOrder({ status: "received" }))).toEqual([
            "Delivered",
            "success"
        ]);
        expect(orderFulfilment(mockOrder({ status: "completed" }))).toEqual([
            "Completed",
            "success"
        ]);
        expect(orderFulfilment(mockOrder({ status: "returned" }))).toEqual([
            "Returned",
            "error"
        ]);

        // the orders with a store are picked up at it, instead of
        // being sent and delivered as a parcel
        expect(
            orderFulfilment(mockOrder({ status: "sent", store: 1 }))
        ).toEqual(["Ready for pickup", "info"]);
        expect(
            orderFulfilment(mockOrder({ status: "received", store: 1 }))
        ).toEqual(["Picked up", "success"]);
    });

    test("test_order_omni_time", () => {
        expect(
            orderOmniTime(mockOrder({ meta: { omni_timestamp: 1700000000.5 } }))
        ).toBe(1700000000.5);
        expect(orderOmniTime(mockOrder({ meta: { omni_sale: 10 } }))).toBe(
            null
        );
        expect(
            orderOmniTime(mockOrder({ meta: { omni_timestamp: "invalid" } }))
        ).toBe(null);
        expect(orderOmniTime(mockOrder({}))).toBe(null);
    });

    test("test_order_payment_method", () => {
        expect(
            orderPaymentMethod(
                mockOrder({ payment_data: { engine: "stripe", type: "visa" } })
            )
        ).toBe("visa");
        expect(orderPaymentMethod(mockOrder({ payment_data: {} }))).toBe(null);
        expect(
            orderPaymentMethod(mockOrder({ payment_data: { type: "" } }))
        ).toBe(null);
        expect(
            orderPaymentMethod(mockOrder({ payment_data: { type: 1 } }))
        ).toBe(null);
        expect(orderPaymentMethod(mockOrder({}))).toBe(null);
    });

    test("test_order_tracking_url", () => {
        expect(
            orderTrackingUrl(
                mockOrder({ tracking_url: "https://ctt.pt/track?code=AB1" })
            )
        ).toBe("https://ctt.pt/track?code=AB1");
        expect(
            orderTrackingUrl(mockOrder({ tracking_url: "http://ctt.pt/AB1" }))
        ).toBe("http://ctt.pt/AB1");
        expect(orderTrackingUrl(mockOrder({ tracking_url: null }))).toBe(null);

        // no other kind of URL is linked, as a script one would run
        // in the admin once clicked
        expect(
            orderTrackingUrl(mockOrder({ tracking_url: "javascript:alert(1)" }))
        ).toBe(null);
        expect(
            orderTrackingUrl(
                mockOrder({ tracking_url: "data:text/html,<script></script>" })
            )
        ).toBe(null);
        expect(
            orderTrackingUrl(mockOrder({ tracking_url: "ctt.pt/AB1" }))
        ).toBe(null);
    });

    test("test_order_store", () => {
        const stores = new Map([[1, { id: 1, name: "Loja Norte" }]]);
        expect(orderStore(mockOrder({ store: 1 }), stores)).toBe("Loja Norte");
        expect(
            orderStore(
                mockOrder({ store: { id: 2, name: "Loja Sul" } }),
                stores
            )
        ).toBe("Loja Sul");
        expect(orderStore(mockOrder({ store: 3 }), stores)).toBe("Store 3");
        expect(orderStore(mockOrder({ store: 1 }))).toBe("Store 1");
        expect(orderStore(mockOrder({ store: null }), stores)).toBe(null);
        expect(orderStore(mockOrder({}), stores)).toBe(null);
    });

    test("test_format_money", () => {
        expect(formatMoney(1234.5, "EUR")).toBe(
            new Intl.NumberFormat(undefined, {
                style: "currency",
                currency: "EUR"
            }).format(1234.5)
        );
        expect(formatMoney(10, null)).toBe("10.00");
        expect(formatMoney(10, "INVALID")).toBe("10.00");
        expect(formatMoney(0, undefined)).toBe("0.00");
        expect(formatMoney(null, "EUR")).toBe("-");
        expect(formatMoney(undefined)).toBe("-");
    });

    test("test_format_quantity", () => {
        expect(formatQuantity(2)).toBe("2");
        expect(formatQuantity(1.5)).toBe("1.50");
        expect(formatQuantity(0)).toBe("0");
        expect(formatQuantity(null)).toBe("-");
        expect(formatQuantity(undefined)).toBe("-");
    });
});
