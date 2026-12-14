import React from "react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { act, cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";

import { BudyAPI, Order } from "../../../../api/budy";
import { APIContext } from "../../../../contexts";
import { Home, RECENT_SIZE } from "../../../../components/templates/home/home";

const NOW = new Date(2026, 9, 15, 14, 33, 12).getTime() / 1000;

describe("HomeTest", () => {
    let api: BudyAPI;

    const renderHome = async () => {
        const result = render(
            <APIContext.Provider value={api}>
                <MemoryRouter>
                    <Home />
                </MemoryRouter>
            </APIContext.Provider>
        );
        await act(async () => {});
        return result;
    };

    const queues = (container: HTMLElement) =>
        Array.from(container.querySelectorAll(".home-queue")).map((queue) => [
            queue.querySelector(".home-queue-count")?.textContent,
            queue.querySelector(".home-queue-title")?.textContent,
            queue.querySelector("a")?.getAttribute("href")
        ]);

    beforeEach(() => {
        vi.useFakeTimers({ toFake: ["Date"] });
        vi.setSystemTime(NOW * 1000);
        api = {
            countOrders: vi
                .fn()
                .mockImplementation(async (options) =>
                    options.filters.includes("status:equals:paid") ? 4 : 0
                ),
            listOrders: vi.fn().mockResolvedValue([
                {
                    id: 2,
                    reference: "BD-000002",
                    status: "paid",
                    paid: true,
                    created: NOW - 60,
                    total: 10,
                    store: 1
                } as Order
            ]),
            listStores: vi
                .fn()
                .mockResolvedValue([{ id: 1, name: "Loja Norte" }])
        } as unknown as BudyAPI;
    });

    afterEach(() => {
        cleanup();
        vi.useRealTimers();
    });

    test("test_render", async () => {
        const { container } = await renderHome();
        expect(screen.getByRole("heading", { name: "Home" })).toBeTruthy();
        expect(
            screen.getByText(
                new Date(NOW * 1000).toLocaleDateString(undefined, {
                    weekday: "long",
                    day: "numeric",
                    month: "long",
                    year: "numeric"
                })
            )
        ).toBeTruthy();

        // each queue counts the orders of a tab of the orders list
        // and links to it, the ones with orders being highlighted
        expect(queues(container)).toEqual([
            ["0", "Payments waiting", "/orders?tab=unpaid"],
            ["4", "Paid orders to invoice", "/orders?tab=invoice"],
            ["0", "Orders to ship", "/orders?tab=ship"],
            ["0", "Store pickup orders", "/orders?tab=pickup"],
            ["0", "Paid orders not in Omni", "/orders?tab=omni"]
        ]);
        expect(
            container.querySelectorAll(".home-queue-count-active").length
        ).toBe(1);
        expect(
            screen.getByRole("link", { name: "View paid orders to invoice" })
        ).toBeTruthy();

        // the most recent orders are listed with the columns of the
        // orders list, the stores being named
        expect(api.listOrders).toHaveBeenCalledWith({ limit: RECENT_SIZE });
        const rows = container.querySelectorAll("tbody tr");
        expect(rows.length).toBe(1);
        expect(rows[0].textContent).toContain("BD-000002");
        expect(rows[0].textContent).toContain("Loja Norte");
        expect(
            screen
                .getByRole("link", { name: "All orders" })
                .getAttribute("href")
        ).toBe("/orders");
    });

    test("test_render_errors", async () => {
        // the counts that can't be retrieved are not shown as zero, and
        // the orders that can't be listed are shown as none
        api.countOrders = vi.fn().mockRejectedValue(new Error("Forbidden"));
        api.listOrders = vi.fn().mockRejectedValue(new Error("Forbidden"));
        api.listStores = vi.fn().mockRejectedValue(new Error("Forbidden"));
        const { container } = await renderHome();
        expect(queues(container).map((queue) => queue[0])).toEqual([
            "-",
            "-",
            "-",
            "-",
            "-"
        ]);
        expect(screen.getByText("No orders yet")).toBeTruthy();
    });

    test("test_render_loading", () => {
        api.listOrders = vi.fn().mockReturnValue(new Promise(() => {}));
        const { container } = render(
            <APIContext.Provider value={api}>
                <MemoryRouter>
                    <Home />
                </MemoryRouter>
            </APIContext.Provider>
        );
        expect(container.querySelector(".data-table-loading")).toBeTruthy();
    });
});
