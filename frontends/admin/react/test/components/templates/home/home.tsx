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

import { BudyAPI, Figures, Order } from "../../../../api/budy";
import { APIContext } from "../../../../contexts";
import {
    Home,
    LOW_STOCK_SIZE,
    RECENT_SIZE
} from "../../../../components/templates/home/home";

const NOW = new Date(2026, 9, 15, 14, 33, 12).getTime() / 1000;

const DAY = 86400;

let pathname = "";

const MockLocation: FC = () => {
    pathname = useLocation().pathname;
    return null;
};

describe("HomeTest", () => {
    let api: BudyAPI;

    const renderHome = async () => {
        const result = render(
            <APIContext.Provider value={api}>
                <MemoryRouter>
                    <Home />
                    <Routes>
                        <Route path="*" element={<MockLocation />} />
                    </Routes>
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

    const stats = (container: HTMLElement) =>
        Array.from(container.querySelectorAll(".home-stats .stat-card")).map(
            (card) => card.textContent
        );

    const mockFigures = (current: Figures, previous: Figures) =>
        vi
            .fn()
            .mockImplementation(async (_start: number, end: number) =>
                end > NOW - DAY ? current : previous
            );

    beforeEach(() => {
        vi.useFakeTimers({ toFake: ["Date"] });
        vi.setSystemTime(NOW * 1000);
        pathname = "";
        api = {
            countOrders: vi
                .fn()
                .mockImplementation(async (options) =>
                    options.filters.includes("status:equals:paid") ? 4 : 0
                ),
            countPickups: vi.fn().mockResolvedValue({ active: 3 }),
            figures: mockFigures(
                {
                    orders: 2,
                    units: 3,
                    sales: [{ currency: "EUR", total: 50, orders: 2 }]
                },
                {
                    orders: 1,
                    units: 1,
                    sales: [{ currency: "EUR", total: 40, orders: 1 }]
                }
            ),
            listOrders: vi.fn().mockResolvedValue([
                {
                    id: 2,
                    reference: "BD-000002",
                    status: "paid",
                    paid: true,
                    created: NOW - 60,
                    total: 10,
                    store: 1,
                    shipping_address: 6,
                    billing_address: 5
                } as Order
            ]),
            listProducts: vi.fn().mockResolvedValue([
                {
                    id: 1,
                    short_description: "Anel fino coracao",
                    sku: "0204ANE2472",
                    quantity_hand: 0
                },
                {
                    id: 2,
                    short_description: "Argolas finas prata",
                    product_id: "0204BRI4410",
                    thumbnail_url: "https://budy.example.com/argolas.png",
                    quantity_hand: 1
                }
            ]),
            listStores: vi
                .fn()
                .mockResolvedValue([{ id: 1, name: "Loja Norte" }]),
            listAddresses: vi.fn().mockResolvedValue([
                { id: 5, first_name: "Ana", last_name: "Silva" },
                { id: 6, first_name: "Loja", last_name: "Norte" }
            ])
        } as unknown as BudyAPI;
    });

    afterEach(() => {
        cleanup();
        vi.useRealTimers();
    });

    test("test_render", async () => {
        const { container } = await renderHome();
        expect(screen.getByRole("heading", { name: "Home" })).toBeTruthy();
        expect(screen.getByText("Thursday, 15 October 2026")).toBeTruthy();

        // each queue counts the orders of a tab of the orders list
        // and links to it, the ones with orders being highlighted
        expect(queues(container)).toEqual([
            ["0", "Payments waiting", "/orders?tab=unpaid"],
            ["4", "Paid orders to invoice", "/orders?tab=invoice"],
            ["0", "Orders to ship", "/orders?tab=ship"],
            ["0", "Store pickup orders", "/orders?tab=pickup"],
            ["0", "Paid orders not in Omni", "/orders?tab=omni"],
            ["3", "Store pickups to work", "/pickups"]
        ]);
        expect(
            container.querySelectorAll(".home-queue-count-active").length
        ).toBe(2);
        expect(api.countPickups).toHaveBeenCalledWith();
        expect(
            screen
                .getByRole("link", { name: "View paid orders to invoice" })
                .getAttribute("class")
        ).toBe("link button button-secondary button-sm home-queue-link");

        // the most recent orders are listed with the columns of the
        // orders list, the stores and the customers being named
        expect(api.listOrders).toHaveBeenCalledWith({ limit: RECENT_SIZE });
        const rows = container.querySelectorAll(".home > .card tbody tr");
        expect(rows.length).toBe(1);
        expect(rows[0].textContent).toContain("BD-000002");
        expect(rows[0].textContent).toContain("Loja Norte");
        expect(rows[0].textContent).toContain("Ana Silva");
        expect(api.listAddresses).toHaveBeenCalledWith([6, 5]);
        expect(
            screen
                .getByRole("link", { name: "All orders" })
                .getAttribute("href")
        ).toBe("/orders");
    });

    test("test_render_figures", async () => {
        // the figures are the ones of the orders paid in the last day,
        // compared with the ones of the day before, summed by the server
        const { container } = await renderHome();
        expect(api.figures).toHaveBeenCalledWith(NOW - DAY, NOW);
        expect(api.figures).toHaveBeenCalledWith(NOW - 2 * DAY, NOW - DAY);
        expect(stats(container)).toEqual([
            "Sales, last 24 h€50.00▲ 25.0%vs the day before",
            "Orders, last 24 h2▲ 100.0%vs the day before",
            "Average order, last 24 h€25.00▼ 37.5%vs the day before",
            "Units sold, last 24 h3▲ 200.0%vs the day before"
        ]);
        expect(container.querySelector(".home-change-up")).toBeTruthy();
        expect(container.querySelector(".home-change-down")).toBeTruthy();
    });

    test("test_render_figures_first", async () => {
        // the figures of a first day of sales are not compared, as
        // there's nothing to compare them with
        api.figures = mockFigures(
            {
                orders: 1,
                units: 1,
                sales: [{ currency: "EUR", total: 10, orders: 1 }]
            },
            { orders: 0, units: 0, sales: [] }
        );
        const { container } = await renderHome();
        expect(stats(container)).toEqual([
            "Sales, last 24 h€10.00–vs the day before",
            "Orders, last 24 h1–vs the day before",
            "Average order, last 24 h€10.00–vs the day before",
            "Units sold, last 24 h1–vs the day before"
        ]);
    });

    test("test_render_figures_currencies", async () => {
        // the sales of different currencies can't be added, so the ones
        // of the currency of the most orders are shown, and noted so
        api.figures = mockFigures(
            {
                orders: 3,
                units: 4,
                sales: [
                    { currency: "EUR", total: 50, orders: 2 },
                    { currency: "GBP", total: 5, orders: 1 }
                ]
            },
            {
                orders: 2,
                units: 2,
                sales: [
                    { currency: "GBP", total: 30, orders: 1 },
                    { currency: "EUR", total: 40, orders: 1 }
                ]
            }
        );
        const { container } = await renderHome();
        expect(stats(container)).toEqual([
            "Sales, last 24 h€50.00▲ 25.0%vs the day before · main currency",
            "Orders, last 24 h3▲ 50.0%vs the day before",
            "Average order, last 24 h€25.00▼ 37.5%vs the day before · main currency",
            "Units sold, last 24 h4▲ 100.0%vs the day before"
        ]);
    });

    test("test_render_figures_empty", async () => {
        // a day with no sales has no currency, its sales being zero
        api.figures = mockFigures(
            { orders: 0, units: 0, sales: [] },
            { orders: 0, units: 0, sales: [] }
        );
        const { container } = await renderHome();
        expect(stats(container)).toEqual([
            "Sales, last 24 h0.00–vs the day before",
            "Orders, last 24 h0–vs the day before",
            "Average order, last 24 h0.00–vs the day before",
            "Units sold, last 24 h0–vs the day before"
        ]);
    });

    test("test_render_low_stock", async () => {
        const { container } = await renderHome();
        expect(api.listProducts).toHaveBeenCalledWith({
            filters: ["quantity_hand:lte:2"],
            sort: "quantity_hand:ascending",
            limit: LOW_STOCK_SIZE
        });
        const products = Array.from(
            container.querySelectorAll(".home-columns tbody tr")
        );
        expect(products.map((product) => product.textContent)).toEqual([
            "Anel fino coracao0204ANE2472Out",
            "Argolas finas prata0204BRI44101"
        ]);

        // the products with a thumbnail show it, the other ones a
        // placeholder, and the ones out of stock are flagged as so
        expect(products[0].querySelector("img")).toBe(null);
        expect(products[1].querySelector("img")?.getAttribute("src")).toBe(
            "https://budy.example.com/argolas.png"
        );
        expect(products[0].querySelector(".status-error")?.textContent).toBe(
            "Out"
        );
    });

    test("test_render_errors", async () => {
        // the counts and the figures that can't be retrieved are not
        // shown as zero, and the lists that can't be retrieved are told
        // so, instead of being shown as lists with nothing in them
        api.countOrders = vi.fn().mockRejectedValue(new Error("Forbidden"));
        api.countPickups = vi.fn().mockRejectedValue(new Error("Forbidden"));
        api.figures = vi.fn().mockRejectedValue(new Error("Forbidden"));
        api.listOrders = vi.fn().mockRejectedValue(new Error("Forbidden"));
        api.listStores = vi.fn().mockRejectedValue(new Error("Forbidden"));
        api.listProducts = vi.fn().mockRejectedValue(new Error("Offline"));
        const { container } = await renderHome();
        expect(queues(container).map((queue) => queue[0])).toEqual([
            "-",
            "-",
            "-",
            "-",
            "-",
            "-"
        ]);
        expect(stats(container)).toEqual([
            "Sales, last 24 h-",
            "Orders, last 24 h-",
            "Average order, last 24 h-",
            "Units sold, last 24 h-"
        ]);
        expect(
            screen.getByText("Couldn't load the orders: Forbidden")
        ).toBeTruthy();
        expect(
            screen.getByText("Couldn't load the products: Offline")
        ).toBeTruthy();
        expect(api.listAddresses).toHaveBeenCalledWith([]);
    });

    test("test_render_errors_unknown", async () => {
        // a failure with no message (e.g. not an error) is told as so
        api.listOrders = vi.fn().mockRejectedValue("Offline");
        await renderHome();
        expect(
            screen.getByText("Couldn't load the orders: Request failed")
        ).toBeTruthy();
    });

    test("test_render_loading", () => {
        api.listOrders = vi.fn().mockReturnValue(new Promise(() => {}));
        api.listProducts = vi.fn().mockReturnValue(new Promise(() => {}));
        const { container } = render(
            <APIContext.Provider value={api}>
                <MemoryRouter>
                    <Home />
                </MemoryRouter>
            </APIContext.Provider>
        );
        expect(container.querySelectorAll(".data-table-loading").length).toBe(
            2
        );
    });

    test("test_row_click", async () => {
        const { container } = await renderHome();
        await act(async () => {
            fireEvent.click(
                container.querySelector(".home > .card tbody tr td + td")!
            );
        });
        expect(pathname).toBe("/orders/2");
    });
});
