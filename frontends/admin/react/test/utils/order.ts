import { describe, expect, test } from "vitest";

import { Order } from "../../api/budy";
import {
    ORDER_TABS,
    PAYMENT_METHODS,
    findOrderTab,
    formatChange,
    formatCount,
    formatMoney,
    formatName,
    formatOrderStatus,
    formatQuantity,
    orderAddressIds,
    orderCustomer,
    orderFigures,
    orderFulfilment,
    orderOmniTime,
    orderPayment,
    orderPaymentMethod,
    orderStore,
    orderTrackingUrl,
    searchField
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

    test("test_payment_methods", () => {
        // every payment method of the payment engines of budy is named
        for (const type of [
            "visa",
            "mastercard",
            "american_express",
            "stripe_sca",
            "multibanco",
            "mbway",
            "paypal"
        ]) {
            expect(PAYMENT_METHODS.has(type)).toBe(true);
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
        ).toBe("Card");
        expect(
            orderPaymentMethod(mockOrder({ payment_data: { type: "mbway" } }))
        ).toBe("MB WAY");
        expect(
            orderPaymentMethod(
                mockOrder({ payment_data: { type: "multibanco" } })
            )
        ).toBe("Multibanco");

        // an unknown method is named as its payment engine names it
        expect(
            orderPaymentMethod(mockOrder({ payment_data: { type: "klarna" } }))
        ).toBe("klarna");
        expect(orderPaymentMethod(mockOrder({ payment_data: {} }))).toBe(null);
        expect(
            orderPaymentMethod(mockOrder({ payment_data: { type: "" } }))
        ).toBe(null);
        expect(
            orderPaymentMethod(mockOrder({ payment_data: { type: 1 } }))
        ).toBe(null);
        expect(orderPaymentMethod(mockOrder({}))).toBe(null);
    });

    test("test_format_name", () => {
        expect(formatName({ first_name: "Ana", last_name: "Silva" })).toBe(
            "Ana Silva"
        );
        expect(formatName({ first_name: "Ana", last_name: null })).toBe("Ana");
        expect(formatName({ last_name: "Silva" })).toBe("Silva");
        expect(formatName({ first_name: " ", last_name: "" })).toBe(null);
        expect(formatName({})).toBe(null);
        expect(formatName(null)).toBe(null);
        expect(formatName(undefined)).toBe(null);
    });

    test("test_order_customer", () => {
        const addresses = new Map([
            [1, { id: 1, first_name: "Ana", last_name: "Silva" }],
            [2, { id: 2, first_name: "Rui", last_name: "Costa" }],
            [3, { id: 3 }]
        ]);
        expect(
            orderCustomer(mockOrder({ shipping_address: 1 }), addresses)
        ).toBe("Ana Silva");
        expect(
            orderCustomer(
                mockOrder({
                    shipping_address: { id: 4, first_name: "Marta" }
                })
            )
        ).toBe("Marta");

        // the billing address names the customer when the shipping one
        // doesn't, and the account when no address does
        expect(
            orderCustomer(
                mockOrder({ shipping_address: 3, billing_address: 2 }),
                addresses
            )
        ).toBe("Rui Costa");
        expect(
            orderCustomer(
                mockOrder({
                    shipping_address: 5,
                    account: { id: 1, username: "joao", first_name: "Joao" }
                }),
                addresses
            )
        ).toBe("Joao");
        expect(
            orderCustomer(
                mockOrder({ account: { id: 1, username: "joao" } }),
                addresses
            )
        ).toBe(null);
        expect(orderCustomer(mockOrder({ account: 1 }))).toBe(null);
        expect(orderCustomer(mockOrder({}))).toBe(null);
    });

    test("test_order_address_ids", () => {
        expect(
            orderAddressIds([
                mockOrder({ shipping_address: 1, billing_address: 1 }),
                mockOrder({ shipping_address: 2, billing_address: 3 }),
                mockOrder({
                    shipping_address: { id: 4 },
                    billing_address: null
                }),
                mockOrder({})
            ])
        ).toEqual([1, 2, 3]);
        expect(orderAddressIds([])).toEqual([]);
    });

    test("test_search_field", () => {
        expect(searchField("ana@example.com")).toBe("email");
        expect(searchField(" @gmail ")).toBe("email");
        expect(searchField("RR123456789PT")).toBe("tracking_number");
        expect(searchField("rr123456789pt")).toBe("tracking_number");
        expect(searchField("BD-000012")).toBe(undefined);
        expect(searchField("12")).toBe(undefined);
        expect(searchField("RR12345678PT")).toBe(undefined);
        expect(searchField("")).toBe(undefined);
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

    test("test_order_figures", () => {
        const now = 1000000;
        const orders = [
            mockOrder({ date: now - 60, total: 10, quantity: 1 }),
            mockOrder({ date: now - 86400, total: 30, quantity: 2 }),
            mockOrder({ date: now - 86401, total: 100, quantity: 5 }),
            mockOrder({ date: now + 60, total: 1000, quantity: 9 }),
            mockOrder({ date: null, total: 1000, quantity: 9 }),
            mockOrder({ total: 1000 })
        ];

        // the period is the one ending at the moment (included), from
        // its start (left out), so that an order paid exactly a day
        // before is in the day before, never in both of them, and the
        // orders paid after it or never paid are left out of it
        expect(orderFigures(orders, now, 86400)).toEqual({
            sales: 10,
            orders: 1,
            average: 10,
            units: 1
        });
        expect(orderFigures(orders, now - 86400, 86400)).toEqual({
            sales: 130,
            orders: 2,
            average: 65,
            units: 7
        });
        expect(orderFigures([], now, 86400)).toEqual({
            sales: 0,
            orders: 0,
            average: 0,
            units: 0
        });
        expect(
            orderFigures(
                [mockOrder({ date: now, total: 5, quantity: undefined })],
                now,
                86400
            ).units
        ).toBe(0);
    });

    test("test_format_change", () => {
        expect(formatChange(110, 100)).toEqual(["▲ 10.0%", "up"]);
        expect(formatChange(61, 100)).toEqual(["▼ 39.0%", "down"]);
        expect(formatChange(100, 100)).toEqual(["0.0%", "flat"]);
        expect(formatChange(100.01, 100)).toEqual(["0.0%", "flat"]);

        // nothing is compared with a day with no sales
        expect(formatChange(100, 0)).toBe(null);
        expect(formatChange(0, 0)).toBe(null);
    });

    test("test_format_count", () => {
        expect(formatCount(3031)).toBe("3,031");
        expect(formatCount(1234567)).toBe("1,234,567");
        expect(formatCount(0)).toBe("0");
    });

    test("test_format_quantity", () => {
        expect(formatQuantity(2)).toBe("2");
        expect(formatQuantity(1.5)).toBe("1.50");
        expect(formatQuantity(0)).toBe("0");
        expect(formatQuantity(null)).toBe("-");
        expect(formatQuantity(undefined)).toBe("-");
    });
});
