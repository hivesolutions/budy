import React, { FC, useEffect } from "react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import {
    act,
    cleanup,
    fireEvent,
    render,
    screen
} from "@testing-library/react";
import {
    MemoryRouter,
    NavigateFunction,
    Route,
    Routes,
    useLocation,
    useNavigate
} from "react-router-dom";

import { BudyAPI, Order } from "../../../../api/budy";
import { APIContext } from "../../../../contexts";
import {
    OrderShow,
    formatAddress,
    orderEvents
} from "../../../../components/templates/orders/order-show";

const NOW = new Date(2026, 9, 15, 14, 33, 12).getTime() / 1000;

let location = "";
let search = "";
let navigate: NavigateFunction = () => {};

const MockLocation: FC = () => {
    const current = useLocation();
    location = current.pathname;
    search = current.search;
    return null;
};

const MockNavigate: FC = () => {
    const _navigate = useNavigate();
    useEffect(() => {
        navigate = _navigate;
    }, [_navigate]);
    return null;
};

const mockOrder = (values: Partial<Order>): Order =>
    ({
        id: 12,
        reference: "BD-000012",
        status: "invoiced",
        paid: true,
        created: NOW - 3600,
        date: NOW - 3540,
        email: "ana@example.com",
        currency: null,
        quantity: 3,
        sub_total: 30,
        discount: 0,
        shipping_cost: 3,
        taxes: 6.17,
        total: 33,
        notes: null,
        gift_wrap: false,
        gift_slip: false,
        tracking_number: null,
        tracking_url: null,
        inventory_decremented: true,
        payment_data: { engine: "stripe", type: "visa" },
        meta: {
            omni_timestamp: NOW - 1800,
            omni_sale_identifier: "FS 2026/1043"
        },
        account: { id: 1, username: "ana" },
        store: null,
        shipping_address: {
            id: 1,
            first_name: "Ana",
            last_name: "Silva",
            address: "Rua das Flores 12",
            address_extra: "2 Esq",
            postal_code: "4050-262",
            city: "Porto",
            country: "PT"
        },
        billing_address: 1,
        lines: [
            {
                id: 1,
                quantity: 2,
                price: 10,
                total: 20,
                size_s: "M",
                product: {
                    id: 1,
                    short_description: "Silver ring",
                    sku: "0204ANE2472",
                    category_s: "Aneis",
                    thumbnail_url: "https://budy.example.com/ring.png",
                    price_compare: 12.5
                }
            },
            { id: 2, quantity: 1, price: 10, total: 10, product: 3 },
            4
        ],
        ...values
    }) as Order;

describe("OrderShowTest", () => {
    let api: BudyAPI;

    const renderShow = async (
        path: string | { pathname: string; state: unknown } = "/orders/12"
    ) => {
        const result = render(
            <APIContext.Provider value={api}>
                <MemoryRouter initialEntries={[path]}>
                    <MockNavigate />
                    <Routes>
                        <Route path="/orders/:id" element={<OrderShow />} />
                        <Route path="/orders" element={<MockLocation />} />
                    </Routes>
                </MemoryRouter>
            </APIContext.Provider>
        );
        await act(async () => {});
        return result;
    };

    const section = (container: HTMLElement, title: string) =>
        Array.from(container.querySelectorAll(".order-show-section"))
            .find(
                (section) =>
                    section.querySelector(".order-show-section-title")
                        ?.textContent === title
            )
            ?.textContent?.slice(title.length);

    const summary = (container: HTMLElement) =>
        Array.from(container.querySelectorAll(".order-show-summary-row")).map(
            (row) => Array.from(row.children).map((cell) => cell.textContent)
        );

    beforeEach(() => {
        vi.useFakeTimers({ toFake: ["Date"] });
        vi.setSystemTime(NOW * 1000);
        location = "";
        api = {
            baseUrl: "",
            getOrder: vi.fn().mockResolvedValue(mockOrder({})),
            listOrders: vi
                .fn()
                .mockImplementation(async (options) =>
                    options.filters[0].startsWith("id:lt:")
                        ? [{ id: 11 }]
                        : [{ id: 13 }]
                ),
            listPickups: vi.fn().mockResolvedValue({ total: 0, pickups: [] })
        } as unknown as BudyAPI;
    });

    afterEach(() => {
        cleanup();
        vi.useRealTimers();
    });

    test("test_format_address", () => {
        expect(formatAddress(null)).toBe("-");
        expect(formatAddress(undefined)).toBe("-");
        expect(formatAddress(1)).toBe("-");
        expect(formatAddress({ id: 1 })).toBe("-");
        const { container } = render(
            <>{formatAddress({ id: 1, city: "Porto", state: "Porto" })}</>
        );
        expect(
            Array.from(container.querySelectorAll("span span")).map(
                (line) => line.textContent
            )
        ).toEqual(["Porto", "Porto"]);
    });

    test("test_order_events", () => {
        // the events are the moments the order records, newest first
        expect(orderEvents(mockOrder({}))).toEqual([
            {
                time: "15 Oct, 14:03",
                title: "Imported into Omni",
                detail: "Sale FS 2026/1043",
                variant: "info"
            },
            {
                time: "15 Oct, 13:34",
                title: "Paid",
                detail: "Card, 33.00",
                variant: "success"
            },
            {
                time: "15 Oct, 13:33",
                title: "Order placed",
                detail: "3 lines"
            }
        ]);

        // an order not paid (or paid with no date) has only been
        // placed, and an import into Omni may have no identifier
        expect(
            orderEvents(
                mockOrder({ paid: false, date: null, meta: {}, lines: [1] })
            )
        ).toEqual([
            {
                time: "15 Oct, 13:33",
                title: "Order placed",
                detail: "1 line"
            }
        ]);
        expect(
            orderEvents(
                mockOrder({
                    date: null,
                    lines: undefined,
                    payment_data: {},
                    meta: { omni_timestamp: NOW }
                })
            ).map((event) => [event.title, event.detail])
        ).toEqual([
            ["Imported into Omni", undefined],
            ["Order placed", "0 lines"]
        ]);
    });

    test("test_render", async () => {
        const { container } = await renderShow();
        expect(api.getOrder).toHaveBeenCalledWith("12");
        expect(
            screen.getByRole("link", { name: "Orders" }).getAttribute("href")
        ).toBe("/orders");
        expect(screen.getByRole("heading", { name: "BD-000012" }).tagName).toBe(
            "H1"
        );
        expect(
            Array.from(
                container.querySelectorAll(".order-show-statuses .status")
            ).map((status) => [status.textContent, status.className])
        ).toEqual([
            ["Paid", "status status-success"],
            ["Invoiced", "status status-info"]
        ]);
        expect(
            screen.getByText("15 Oct, 13:34 · Ana Silva · 33.00")
        ).toBeTruthy();

        // the previous and next orders are the closest older and newer
        // ones, and the report of the order is opened in a page of its own
        expect(api.listOrders).toHaveBeenCalledWith({
            filters: ["id:lt:12"],
            sort: "id:descending",
            limit: 1
        });
        expect(api.listOrders).toHaveBeenCalledWith({
            filters: ["id:gt:12"],
            sort: "id:ascending",
            limit: 1
        });
        expect(
            screen
                .getByRole("link", { name: "Previous order" })
                .getAttribute("href")
        ).toBe("/orders/11");
        expect(
            screen
                .getByRole("link", { name: "Next order" })
                .getAttribute("href")
        ).toBe("/orders/13");
        const report = screen.getByRole("link", { name: "Report" });
        expect(report.getAttribute("href")).toBe("/api/orders/12/report");
        expect(report.getAttribute("target")).toBe("_blank");
        expect(report.getAttribute("rel")).toBe("noopener noreferrer");

        // the lines show the products that are loaded, with their
        // thumbnail and their price before the discount, and the ones
        // that are not (only their identifiers) without them
        expect(
            screen.getByRole("heading", { name: "Invoiced, to send" })
        ).toBeTruthy();
        const lines = Array.from(
            container.querySelectorAll(".order-show-main tbody tr")
        );
        expect(
            lines.map((row) =>
                Array.from(row.querySelectorAll("td")).map(
                    (cell) => cell.textContent
                )
            )
        ).toEqual([
            [
                "Silver ring0204ANE2472 · Aneis · size M",
                "10.0012.50",
                "2",
                "20.00"
            ],
            ["-", "10.00", "1", "10.00"]
        ]);
        expect(lines[0].querySelector("img")?.getAttribute("src")).toBe(
            "https://budy.example.com/ring.png"
        );
        expect(lines[1].querySelector("img")).toBe(null);
        expect(
            container.querySelector(".order-show-price-was")?.textContent
        ).toBe("12.50");

        expect(screen.getByText("Paid 15 Oct, 13:34")).toBeTruthy();
        expect(summary(container)).toEqual([
            ["Subtotal · 3 items", "30.00"],
            ["Shipping", "3.00"],
            ["Taxes", "6.17"],
            ["Total", "33.00"],
            ["Paid by customer · Card", "33.00"]
        ]);
        expect(
            Array.from(container.querySelectorAll(".timeline-title")).map(
                (title) => title.textContent
            )
        ).toEqual(["Imported into Omni", "Paid", "Order placed"]);

        expect(screen.getByText("No notes from the customer")).toBeTruthy();
        expect(container.querySelector(".order-show-tags")).toBe(null);
        expect(section(container, "Contact")).toBe(
            "Ana Silvaana@example.comAccount ana"
        );
        expect(section(container, "Shipping address")).toBe(
            "Ana SilvaRua das Flores 12, 2 Esq4050-262 PortoPT"
        );
        expect(section(container, "Billing address")).toBe("Same as shipping");
        expect(section(container, "Pickup")).toBe(undefined);
        expect(section(container, "Omni")).toBe(
            "Imported15 Oct, 14:03FS 2026/1043"
        );
        expect(section(container, "Delivery")).toBe("CTT");
        expect(api.listPickups).not.toHaveBeenCalled();
        expect(section(container, "Inventory")).toBe("Decremented");
    });

    test("test_render_pickup", async () => {
        // the orders with a store are picked up at it, with no shipping
        // address (a copy of the one of the store) nor shipping costs,
        // their customer and billing address being the billing ones
        api.getOrder = vi.fn().mockResolvedValue(
            mockOrder({
                status: "sent",
                shipping_cost: 0,
                store: { id: 1, name: "Loja Norte" },
                shipping_address: {
                    id: 2,
                    first_name: "Loja",
                    last_name: "Norte",
                    city: "Porto"
                },
                billing_address: {
                    id: 3,
                    first_name: "Ana",
                    last_name: "Silva",
                    city: "Lisboa"
                }
            })
        );
        const { container } = await renderShow();
        expect(
            screen.getByText("15 Oct, 13:34 · Ana Silva · 33.00")
        ).toBeTruthy();
        expect(section(container, "Contact")).toBe(
            "Ana Silvaana@example.comAccount ana"
        );
        expect(section(container, "Billing address")).toBe("Ana SilvaLisboa");
        expect(
            screen.getByRole("heading", { name: "Ready for pickup" })
        ).toBeTruthy();
        expect(screen.getByText("Store pickup at Loja Norte")).toBeTruthy();
        expect(summary(container)[1]).toEqual([
            "Shipping",
            "Free (store pickup)"
        ]);
        expect(section(container, "Pickup")).toBe("Loja Norte");
        expect(section(container, "Shipping address")).toBe(undefined);
        expect(section(container, "Store pickup")).toBe("Loja Norte");
        expect(section(container, "Delivery")).toBe(undefined);
        expect(api.listPickups).toHaveBeenCalledWith({
            stage: "all",
            order: 12
        });
    });

    test("test_render_pickup_link", async () => {
        // the order of a store pickup run by budy links to its pickup,
        // with the status of the pickup
        api.getOrder = vi
            .fn()
            .mockResolvedValue(
                mockOrder({
                    status: "paid",
                    store: { id: 1, name: "Loja Norte" }
                })
            );
        api.listPickups = vi.fn().mockResolvedValue({
            total: 1,
            pickups: [{ id: 7, status: "in_transit", overdue: false }]
        });
        const { container } = await renderShow();
        expect(section(container, "Store pickup")).toBe(
            "Loja NorteIn transitOpen pickup"
        );
        expect(
            screen
                .getByRole("link", { name: "Open pickup" })
                .getAttribute("href")
        ).toBe("/pickups/7");
        cleanup();

        // a pickup that can't be retrieved is left out, as an order
        // whose pickup is not run by budy
        api.listPickups = vi.fn().mockRejectedValue(new Error("Forbidden"));
        const result = await renderShow();
        expect(section(result.container, "Store pickup")).toBe("Loja Norte");
    });

    test("test_render_details", async () => {
        api.getOrder = vi.fn().mockResolvedValue(
            mockOrder({
                status: "waiting_payment",
                paid: false,
                date: null,
                quantity: 1,
                discount: 5,
                shipping_cost: 0,
                notes: "Leave it at the door",
                gift_wrap: true,
                gift_slip: true,
                account: 1,
                inventory_decremented: false,
                payment_data: { type: "multibanco" },
                meta: {},
                tracking_number: "AB123PT",
                tracking_url: "https://ctt.pt/track?code=AB123PT",
                billing_address: {
                    id: 2,
                    first_name: "Rui",
                    city: "Lisboa"
                },
                lines: undefined
            })
        );
        const { container } = await renderShow();
        expect(
            Array.from(
                container.querySelectorAll(".order-show-statuses .status")
            ).map((status) => status.textContent)
        ).toEqual(["Waiting payment"]);
        expect(
            screen.getByRole("heading", { name: "Waiting payment" })
        ).toBeTruthy();
        expect(screen.getByText("No lines in this order")).toBeTruthy();
        expect(
            container.querySelector(".order-show-main .panel-description")
                ?.textContent
        ).toBe("CTT · AB123PT");
        expect(summary(container)).toEqual([
            ["Subtotal · 1 item", "30.00"],
            ["Discount", "-5.00"],
            ["Shipping", "Free"],
            ["Taxes", "6.17"],
            ["Total", "33.00"],
            ["Expected · Multibanco", "33.00"]
        ]);
        expect(screen.getByText("Leave it at the door").className).toBe(
            "order-show-note"
        );
        expect(container.querySelector(".order-show-tags")?.textContent).toBe(
            "Gift wrapGift slip"
        );
        expect(section(container, "Contact")).toBe(
            "Ana Silvaana@example.comGuest"
        );
        expect(section(container, "Billing address")).toBe("RuiLisboa");
        expect(section(container, "Omni")).toBe("Waiting payment");
        expect(section(container, "Delivery")).toBe("CTTAB123PT");
        expect(section(container, "Inventory")).toBe("Not decremented yet");

        // the tracking number links to its page, in a page of its own
        const tracking = screen.getAllByRole("link", { name: "AB123PT" });
        expect(tracking.length).toBe(2);
        expect(tracking[0].getAttribute("href")).toBe(
            "https://ctt.pt/track?code=AB123PT"
        );
        expect(tracking[0].getAttribute("target")).toBe("_blank");
        expect(tracking[0].getAttribute("rel")).toBe("noopener noreferrer");
    });

    test("test_render_omni", async () => {
        // a paid order that is not in Omni is shown as so, its payment
        // without a method when the engine names none
        api.getOrder = vi.fn().mockResolvedValue(
            mockOrder({
                status: "paid",
                date: null,
                payment_data: {},
                meta: {},
                shipping_address: null,
                billing_address: null,
                email: null
            })
        );
        const { container } = await renderShow();
        expect(section(container, "Omni")).toBe("Not imported");
        expect(
            Array.from(container.querySelectorAll(".panel-description")).map(
                (description) => description.textContent
            )
        ).toContain("Paid");
        expect(summary(container)[4]).toEqual(["Paid by customer", "33.00"]);
        expect(
            screen.getByRole("heading", { name: "Unfulfilled" })
        ).toBeTruthy();
        expect(section(container, "Contact")).toBe("-Account ana");
        expect(section(container, "Shipping address")).toBe("-");
        expect(section(container, "Billing address")).toBe("-");
    });

    test("test_render_pickup_billing", async () => {
        // a pickup order whose billing address is its shipping one (the
        // copy of the address of the store) shows it, as its shipping
        // address is not shown (instead of "Same as shipping")
        api.getOrder = vi.fn().mockResolvedValue(
            mockOrder({
                store: { id: 1, name: "Loja Norte" },
                shipping_address: { id: 2, first_name: "Loja", city: "Porto" },
                billing_address: 2
            })
        );
        const { container } = await renderShow();
        expect(section(container, "Billing address")).toBe("-");
        cleanup();

        api.getOrder = vi.fn().mockResolvedValue(
            mockOrder({
                store: { id: 1, name: "Loja Norte" },
                shipping_address: { id: 2, first_name: "Loja", city: "Porto" },
                billing_address: { id: 2, first_name: "Loja", city: "Porto" }
            })
        );
        const result = await renderShow();
        expect(section(result.container, "Billing address")).toBe("LojaPorto");
    });

    test("test_render_neighbours", async () => {
        // the closest orders are linked, even when the adjacent ids were
        // deleted (e.g. by the garbage collection of the unpaid orders)
        api.listOrders = vi
            .fn()
            .mockImplementation(async (options) =>
                options.filters[0].startsWith("id:lt:")
                    ? [{ id: 9 }]
                    : [{ id: 20 }]
            );
        await renderShow();
        expect(
            screen
                .getByRole("link", { name: "Previous order" })
                .getAttribute("href")
        ).toBe("/orders/9");
        expect(
            screen
                .getByRole("link", { name: "Next order" })
                .getAttribute("href")
        ).toBe("/orders/20");
    });

    test("test_render_neighbours_missing", async () => {
        // an order with no previous (or next) order doesn't link to it,
        // as when it can't be found out (e.g. as the request failed)
        api.listOrders = vi
            .fn()
            .mockResolvedValueOnce([])
            .mockRejectedValueOnce(new Error("Forbidden"));
        const { container } = await renderShow();
        expect(screen.queryByRole("link", { name: "Previous order" })).toBe(
            null
        );
        expect(screen.queryByRole("link", { name: "Next order" })).toBe(null);
        expect(
            container.querySelectorAll(".order-show-step-disabled").length
        ).toBe(2);
    });

    test("test_render_tracking_unsafe", async () => {
        // a tracking URL that is not a web one is not linked, as a
        // script one would run in the admin once clicked
        api.getOrder = vi.fn().mockResolvedValue(
            mockOrder({
                tracking_number: "AB123PT",
                tracking_url: "javascript:alert(document.cookie)"
            })
        );
        const { container } = await renderShow();
        expect(section(container, "Delivery")).toBe("CTTAB123PT");
        expect(screen.queryByRole("link", { name: "AB123PT" })).toBe(null);
        expect(container.querySelector("a[href^='javascript']")).toBe(null);
    });

    test("test_render_unknown_status", async () => {
        api.getOrder = vi
            .fn()
            .mockResolvedValue(mockOrder({ status: "on_hold" }));
        await renderShow();
        expect(screen.getByRole("heading", { name: "on_hold" })).toBeTruthy();
    });

    test("test_loading", () => {
        api.getOrder = vi.fn().mockReturnValue(new Promise(() => {}));
        const { container } = render(
            <APIContext.Provider value={api}>
                <MemoryRouter initialEntries={["/orders/12"]}>
                    <Routes>
                        <Route path="/orders/:id" element={<OrderShow />} />
                    </Routes>
                </MemoryRouter>
            </APIContext.Provider>
        );
        expect(screen.getByRole("heading", { name: "Order" })).toBeTruthy();
        expect(container.querySelector(".detail-grid-loading")).toBeTruthy();
    });

    test("test_error", async () => {
        api.getOrder = vi
            .fn()
            .mockRejectedValue(new Error("No entity found for the order"));
        const { container } = await renderShow("/orders/99");
        expect(screen.getByRole("heading", { name: "Order" })).toBeTruthy();
        expect(screen.getByText("No entity found for the order")).toBeTruthy();
        expect(container.querySelector(".detail-grid-loading")).toBe(null);
        cleanup();

        api.getOrder = vi.fn().mockRejectedValue("Offline");
        await renderShow("/orders/99");
        expect(screen.getByText("Order not found")).toBeTruthy();
    });

    test("test_stale", async () => {
        // the order of a navigation that is gone is ignored once it's
        // retrieved, instead of replacing the one of the current address,
        // the previous order not being shown while the next one loads
        let resolve: (value: Order) => void = () => {};
        api.getOrder = vi
            .fn()
            .mockImplementation(async (id: string) =>
                id === "13"
                    ? new Promise((r) => (resolve = r))
                    : mockOrder({ id: Number(id), reference: `BD-0000${id}` })
            );
        const { container } = await renderShow();
        expect(screen.getByRole("heading", { name: "BD-000012" })).toBeTruthy();

        await act(async () => {
            navigate("/orders/13");
        });
        expect(screen.queryByRole("heading", { name: "BD-000012" })).toBe(null);
        expect(screen.getByRole("heading", { name: "Order" })).toBeTruthy();
        expect(container.querySelector(".detail-grid-loading")).toBeTruthy();

        await act(async () => {
            navigate("/orders/14");
        });
        expect(screen.getByRole("heading", { name: "BD-000014" })).toBeTruthy();

        await act(async () => {
            resolve(mockOrder({ id: 13, reference: "BD-000013" }));
        });
        expect(screen.getByRole("heading", { name: "BD-000014" })).toBeTruthy();
        expect(screen.queryByRole("heading", { name: "BD-000013" })).toBe(null);
    });

    test("test_back", async () => {
        await renderShow();
        await act(async () => {
            fireEvent.click(screen.getByRole("link", { name: "Orders" }));
        });
        expect(location).toBe("/orders");
    });

    test("test_back_list", async () => {
        // an order opened from a list goes back to it, with its filters,
        // also once its previous or next order is opened
        await renderShow({
            pathname: "/orders/12",
            state: { list: "/orders?tab=unpaid&page=2" }
        });
        await act(async () => {
            fireEvent.click(screen.getByRole("link", { name: "Next order" }));
        });
        expect(api.getOrder).toHaveBeenLastCalledWith("13");
        await act(async () => {
            fireEvent.click(screen.getByRole("link", { name: "Orders" }));
        });
        expect(location).toBe("/orders");
        expect(search).toBe("?tab=unpaid&page=2");
    });
});
