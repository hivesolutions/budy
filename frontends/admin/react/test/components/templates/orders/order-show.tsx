import React, { FC } from "react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import {
    act,
    cleanup,
    fireEvent,
    render,
    screen
} from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";

import { BudyAPI, Order } from "../../../../api/budy";
import { APIContext } from "../../../../contexts";
import {
    OrderShow,
    formatAddress
} from "../../../../components/templates/orders/order-show";

const NOW = new Date(2026, 9, 15, 14, 33, 12).getTime() / 1000;

let location = "";

const MockLocation: FC = () => {
    location = useLocation().pathname;
    return null;
};

const mockOrder = (values: Partial<Order>): Order =>
    ({
        id: 12,
        reference: "BD-000012",
        status: "invoiced",
        paid: true,
        created: NOW - 3600,
        date: NOW - 3600,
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
        billing_address: null,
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
                    product_id: "123456789012"
                }
            },
            { id: 2, quantity: 1, price: 10, total: 10, product: 3 },
            4
        ],
        ...values
    }) as Order;

describe("OrderShowTest", () => {
    let api: BudyAPI;

    const renderShow = async (path = "/orders/12") => {
        const result = render(
            <APIContext.Provider value={api}>
                <MemoryRouter initialEntries={[path]}>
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

    const field = (container: HTMLElement, label: string) =>
        Array.from(container.querySelectorAll(".detail-grid-row"))
            .find(
                (row) =>
                    row.querySelector(".detail-grid-label")?.textContent ===
                    label
            )
            ?.querySelector(".detail-grid-value")?.textContent;

    beforeEach(() => {
        location = "";
        api = {
            getOrder: vi.fn().mockResolvedValue(mockOrder({}))
        } as unknown as BudyAPI;
    });

    afterEach(() => {
        cleanup();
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

    test("test_render", async () => {
        const { container } = await renderShow();
        expect(api.getOrder).toHaveBeenCalledWith("12");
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
            screen.getByText(
                `${new Date((NOW - 3600) * 1000).toLocaleString()} · ana@example.com · 33.00`
            )
        ).toBeTruthy();

        // the lines show the products that are loaded, the ones that
        // are not (only their identifiers) without their description
        expect(
            screen.getByRole("heading", { name: "Invoiced, to send" })
        ).toBeTruthy();
        const lines = Array.from(
            container.querySelectorAll(".order-show-main tbody tr")
        ).map((row) =>
            Array.from(row.querySelectorAll("td")).map(
                (cell) => cell.textContent
            )
        );
        expect(lines).toEqual([
            ["Silver ring123456789012 · M", "10.00", "2", "20.00"],
            ["-", "10.00", "1", "10.00"]
        ]);

        expect(screen.getByText("Paid by visa")).toBeTruthy();
        expect(field(container, "Subtotal · 3 items")).toBe("30.00");
        expect(field(container, "Discount")).toBe(undefined);
        expect(field(container, "Shipping")).toBe("3.00");
        expect(field(container, "Taxes")).toBe("6.17");
        expect(field(container, "Total")).toBe("33.00");

        expect(field(container, "Customer")).toBe("No notes from the customer");
        expect(field(container, "Gift")).toBe("-");
        expect(field(container, "Email")).toBe("ana@example.com");
        expect(field(container, "Account")).toBe("ana");
        expect(field(container, "Shipping address")).toBe(
            "Ana SilvaRua das Flores 12, 2 Esq4050-262 PortoPT"
        );
        expect(field(container, "Billing address")).toBe("-");
        expect(field(container, "Omni")).toBe(
            `ImportedFS 2026/1043 · ${new Date((NOW - 1800) * 1000).toLocaleString()}`
        );
        expect(field(container, "Delivery")).toBe("CTT");
        expect(field(container, "Tracking")).toBe("-");
    });

    test("test_render_pickup", async () => {
        // the orders with a store are picked up at it, with no
        // shipping address nor shipping costs
        api.getOrder = vi.fn().mockResolvedValue(
            mockOrder({
                status: "sent",
                shipping_cost: 0,
                store: { id: 1, name: "Loja Norte" }
            })
        );
        const { container } = await renderShow();
        expect(
            screen.getByRole("heading", { name: "Ready for pickup" })
        ).toBeTruthy();
        expect(screen.getByText("Store pickup at Loja Norte")).toBeTruthy();
        expect(field(container, "Shipping")).toBe("Free (store pickup)");
        expect(field(container, "Pickup")).toBe("Loja Norte");
        expect(field(container, "Shipping address")).toBe(undefined);
        expect(field(container, "Delivery")).toBe("Store pickup");
    });

    test("test_render_details", async () => {
        api.getOrder = vi.fn().mockResolvedValue(
            mockOrder({
                status: "waiting_payment",
                paid: false,
                discount: 5,
                shipping_cost: 0,
                notes: "Leave it at the door",
                gift_wrap: true,
                gift_slip: true,
                account: 1,
                payment_data: {},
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
        expect(screen.getByText("CTT · AB123PT")).toBeTruthy();
        expect(screen.getByText("No lines in this order")).toBeTruthy();
        expect(screen.getByText("Not paid")).toBeTruthy();
        expect(field(container, "Discount")).toBe("-5.00");
        expect(field(container, "Shipping")).toBe("Free");
        expect(field(container, "Customer")).toBe("Leave it at the door");
        expect(field(container, "Gift")).toBe("Gift wrapGift slip");
        expect(field(container, "Account")).toBe("Guest");
        expect(field(container, "Billing address")).toBe("RuiLisboa");
        expect(field(container, "Omni")).toBe("-");
        const tracking = screen.getByRole("link", { name: "AB123PT" });
        expect(tracking.getAttribute("href")).toBe(
            "https://ctt.pt/track?code=AB123PT"
        );
        expect(tracking.getAttribute("target")).toBe("_blank");
        expect(tracking.getAttribute("rel")).toBe("noopener noreferrer");
    });

    test("test_render_omni", async () => {
        // a paid order that is not in Omni is shown as so, and its
        // payment without a method when the engine names none
        api.getOrder = vi
            .fn()
            .mockResolvedValue(
                mockOrder({ status: "paid", payment_data: {}, meta: {} })
            );
        const { container } = await renderShow();
        expect(field(container, "Omni")).toBe("Not imported");
        expect(
            container.querySelector(".order-show-main .panel-actions")
                ?.textContent
        ).toBe("Paid");
        expect(
            screen.getByRole("heading", { name: "Unfulfilled" })
        ).toBeTruthy();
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
        expect(field(container, "Tracking")).toBe("AB123PT");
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

    test("test_back", async () => {
        await renderShow();
        await act(async () => {
            fireEvent.click(
                screen.getByRole("button", { name: "Back to Orders" })
            );
        });
        expect(location).toBe("/orders");
    });
});
