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
    OrdersList,
    PAGE_SIZE,
    SEARCH_DELAY,
    parsePage
} from "../../../../components/templates/orders/orders-list";

const NOW = new Date(2026, 9, 15, 14, 33, 12).getTime() / 1000;

let search = "";
let pathname = "";
let state: unknown = null;

const MockLocation: FC = () => {
    const location = useLocation();
    search = location.search;
    pathname = location.pathname;
    state = location.state;
    return null;
};

const mockOrder = (values: Partial<Order>): Order =>
    ({
        status: "paid",
        paid: true,
        created: NOW - 60,
        date: NOW - 60,
        email: "ana@example.com",
        currency: null,
        total: 10,
        quantity: 1,
        store: null,
        meta: {},
        ...values
    }) as Order;

describe("OrdersListTest", () => {
    let api: BudyAPI;

    const renderList = async (path = "/orders") => {
        const result = render(
            <APIContext.Provider value={api}>
                <MemoryRouter initialEntries={[path]}>
                    <OrdersList />
                    <Routes>
                        <Route path="*" element={<MockLocation />} />
                    </Routes>
                </MemoryRouter>
            </APIContext.Provider>
        );
        await act(async () => {});
        return result;
    };

    const rows = (container: HTMLElement) =>
        Array.from(container.querySelectorAll("tbody tr"));

    const cells = (row: Element) =>
        Array.from(row.querySelectorAll("td")).map((cell) => cell.textContent);

    const footer = (container: HTMLElement) =>
        container.querySelector(".orders-list-footer")?.textContent;

    const filter = async (query: string) => {
        fireEvent.change(
            screen.getByRole("searchbox", { name: "Filter orders" }),
            {
                target: { value: query }
            }
        );
        await act(async () => {});
    };

    beforeEach(() => {
        // pins the clock to the middle of a day, so that all of the
        // orders are from today, shown by their time of day
        vi.useFakeTimers({ toFake: ["Date", "setTimeout", "clearTimeout"] });
        vi.setSystemTime(NOW * 1000);
        search = "";
        pathname = "";
        state = null;
        api = {
            listOrders: vi.fn().mockResolvedValue([
                mockOrder({
                    id: 2,
                    reference: "BD-000002",
                    status: "sent",
                    store: 1,
                    quantity: 3,
                    shipping_address: 6,
                    billing_address: 5,
                    payment_data: { engine: "easypay_v2", type: "multibanco" },
                    meta: { omni_timestamp: NOW - 2 * 3600 }
                }),
                mockOrder({
                    id: 1,
                    reference: "BD-000001",
                    status: "waiting_payment",
                    paid: false,
                    email: "rui@example.com",
                    notes: "Leave it at the door",
                    gift_wrap: true,
                    tracking_number: "AB123PT"
                })
            ]),
            countOrders: vi
                .fn()
                .mockImplementation(async (options) =>
                    options.query ? 1 : options.filters.length ? 1 : 2
                ),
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

    test("test_parse_page", () => {
        expect(parsePage("3")).toBe(3);
        expect(parsePage("1")).toBe(1);
        expect(parsePage(null)).toBe(1);
        expect(parsePage("")).toBe(1);
        expect(parsePage("0")).toBe(1);
        expect(parsePage("-2")).toBe(1);
        expect(parsePage("invalid")).toBe(1);

        // a page whose orders would be skipped by an amount that is not
        // a safe integer is not used, as the amount would be sent in the
        // exponent notation (e.g. "2.5e+21"), refused by the API
        expect(parsePage("99999999999999999999")).toBe(1);
        expect(
            parsePage(String(Math.floor(Number.MAX_SAFE_INTEGER / PAGE_SIZE)))
        ).toBe(Math.floor(Number.MAX_SAFE_INTEGER / PAGE_SIZE));
    });

    test("test_render", async () => {
        const { container } = await renderList();
        expect(screen.getByRole("heading", { name: "Orders" })).toBeTruthy();
        expect(screen.getByText("2 orders, newest first")).toBeTruthy();
        expect(api.listOrders).toHaveBeenCalledWith({
            filters: [],
            query: "",
            field: undefined,
            skip: 0,
            limit: PAGE_SIZE
        });
        expect(
            Array.from(container.querySelectorAll("thead th")).map(
                (header) => header.textContent
            )
        ).toEqual([
            "Order",
            "Date",
            "Customer",
            "Total",
            "Payment",
            "Fulfilment",
            "Items",
            "Delivery",
            "Omni"
        ]);
        const [first, second] = rows(container);

        // the customers are named by their addresses, loaded at once, the
        // shipping address of a pickup order (a copy of the one of its
        // store) left out, or by their email when they have no name
        expect(api.listAddresses).toHaveBeenCalledTimes(1);
        expect(api.listAddresses).toHaveBeenCalledWith([6, 5]);
        expect(cells(first)).toEqual([
            "BD-000002",
            "15 Oct, 14:32",
            "Ana Silvaana@example.com",
            "10.00",
            "PaidMultibanco",
            "Ready for pickup",
            "3",
            "Store pickupLoja Norte",
            "Imported2h ago"
        ]);
        expect(cells(second)).toEqual([
            "BD-000001",
            "15 Oct, 14:32",
            "rui@example.com",
            "10.00",
            "Waiting payment",
            "–",
            "1",
            "CTTAB123PT",
            "–"
        ]);

        // the amounts are right aligned, as are their headers
        expect(
            Array.from(first.querySelectorAll("td"))
                .filter((cell) => cell.className === "data-table-right")
                .map((cell) => cell.getAttribute("data-label"))
        ).toEqual(["Total", "Items"]);
        expect(
            screen.getByRole("link", { name: "BD-000002" }).getAttribute("href")
        ).toBe("/orders/2");
        expect(second.querySelector("[title='Has a note']")).toBeTruthy();
        expect(second.querySelector("[title='Gift wrap']")).toBeTruthy();
        expect(first.querySelector("[title='Has a note']")).toBe(null);
        expect(footer(container)).toBe("1–2 of 21 / 1");
    });

    test("test_render_counts", async () => {
        // the large counts are shown with the separator of the thousands
        api.countOrders = vi.fn().mockResolvedValue(3031);
        const { container } = await renderList();
        expect(screen.getByText("3,031 orders, newest first")).toBeTruthy();
        expect(screen.getByRole("button", { name: "All3,031" })).toBeTruthy();
        expect(footer(container)).toBe("1–2 of 3,0311 / 122");
    });

    test("test_row_click", async () => {
        // the order is opened with the list it was opened from (with its
        // filters), so that its page goes back to it
        const { container } = await renderList("/orders?tab=unpaid");
        await act(async () => {
            fireEvent.click(rows(container)[1].querySelector("td + td")!);
        });
        expect(pathname).toBe("/orders/1");
        expect(state).toEqual({ list: "/orders?tab=unpaid" });
    });

    test("test_link", async () => {
        await renderList("/orders?query=BD");
        await act(async () => {
            vi.advanceTimersByTime(SEARCH_DELAY);
        });
        await act(async () => {
            fireEvent.click(screen.getByRole("link", { name: "BD-000002" }));
        });
        expect(pathname).toBe("/orders/2");
        expect(state).toEqual({ list: "/orders?query=BD" });
    });

    test("test_render_tabs", async () => {
        // every tab shows the count of its orders, counted with the
        // same filters that list them
        await renderList();
        const tabs = screen.getAllByRole("button", { pressed: false });
        expect(
            [screen.getByRole("button", { pressed: true }), ...tabs]
                .filter((tab) => tab.className.startsWith("filter-tabs-tab"))
                .map((tab) => tab.textContent)
        ).toEqual([
            "All2",
            "Unpaid1",
            "To invoice1",
            "To ship1",
            "Store pickup1",
            "Not in Omni1",
            "Sent1",
            "Closed1",
            "Canceled or returned1"
        ]);
        expect(api.countOrders).toHaveBeenCalledWith({
            filters: [
                "paid:equals:true",
                "status:not_equals:canceled",
                "meta.omni_timestamp:is_null"
            ]
        });
    });

    test("test_render_errors", async () => {
        // the counts that can't be retrieved are not shown, instead of
        // being shown as zero, as are the names of the stores
        api.countOrders = vi.fn().mockRejectedValue(new Error("Forbidden"));
        api.listStores = vi.fn().mockRejectedValue(new Error("Forbidden"));
        api.listAddresses = vi.fn().mockRejectedValue(new Error("Forbidden"));
        const { container } = await renderList();
        expect(
            screen.getByText("Orders of the store, newest first")
        ).toBeTruthy();
        expect(container.querySelector(".filter-tabs-count")).toBe(null);
        expect(cells(rows(container)[0])[7]).toBe("Store pickupStore 1");
        expect(cells(rows(container)[0])[2]).toBe("ana@example.com");
        expect(footer(container)).toBe("1–21 / 1");
    });

    test("test_render_empty", async () => {
        api.listOrders = vi.fn().mockResolvedValue([]);
        const { container } = await renderList();
        expect(screen.getByText("Nothing matches these filters")).toBeTruthy();
        expect(container.querySelector(".error-box")).toBe(null);
        expect(footer(container)).toBe("0 of 21 / 1");
        expect(api.listAddresses).toHaveBeenCalledWith([]);
    });

    test("test_render_failure", async () => {
        // the orders that can't be listed are told so, instead of being
        // shown as a list with no orders (e.g. as nothing is to ship)
        api.listOrders = vi.fn().mockRejectedValue(new Error("Offline"));
        const { container } = await renderList();
        expect(container.querySelector(".error-box")?.textContent).toBe(
            "Couldn't load the orders: Offline"
        );
        expect(rows(container)[0].textContent).toBe(
            "Nothing matches these filters"
        );
    });

    test("test_render_total", async () => {
        // the total of the orders of a tab with no search is the count of
        // the tab, not counted once more, as the one of a search is
        await renderList("/orders?tab=ship");
        expect(api.countOrders).toHaveBeenCalledTimes(9);
        await filter("BD-00001");
        await act(async () => {
            vi.advanceTimersByTime(SEARCH_DELAY);
        });
        expect(api.countOrders).toHaveBeenCalledTimes(10);
        expect(api.countOrders).toHaveBeenLastCalledWith({
            filters: ["status:equals:invoiced", "store:is_null"],
            query: "BD-00001",
            field: undefined
        });
    });

    test("test_tab", async () => {
        await renderList("/orders?tab=ship&page=2");
        expect(screen.getByRole("button", { name: "To ship1" }).className).toBe(
            "filter-tabs-tab filter-tabs-tab-active"
        );
        expect(api.listOrders).toHaveBeenCalledWith({
            filters: ["status:equals:invoiced", "store:is_null"],
            query: "",
            field: undefined,
            skip: PAGE_SIZE,
            limit: PAGE_SIZE
        });

        // a page past the last one (the tab having a single page) is
        // replaced by the last one, once the total is known
        expect(search).toBe("?tab=ship");
        expect(api.listOrders).toHaveBeenLastCalledWith({
            filters: ["status:equals:invoiced", "store:is_null"],
            query: "",
            field: undefined,
            skip: 0,
            limit: PAGE_SIZE
        });

        // a new tab starts on its first page
        await act(async () => {
            fireEvent.click(screen.getByRole("button", { name: "Unpaid1" }));
        });
        expect(search).toBe("?tab=unpaid");
        expect(api.listOrders).toHaveBeenLastCalledWith({
            filters: ["status:equals:waiting_payment"],
            query: "",
            field: undefined,
            skip: 0,
            limit: PAGE_SIZE
        });

        await act(async () => {
            fireEvent.click(screen.getByRole("button", { name: "All2" }));
        });
        expect(search).toBe("");
    });

    test("test_tab_unknown", async () => {
        // an unknown tab (e.g. of an old link) lists all the orders,
        // from the first page when the page is not a valid one
        await renderList("/orders?tab=unknown&page=99999999999999999999");
        expect(screen.getByRole("button", { name: "All2" }).className).toBe(
            "filter-tabs-tab filter-tabs-tab-active"
        );
        expect(api.listOrders).toHaveBeenLastCalledWith({
            filters: [],
            query: "",
            field: undefined,
            skip: 0,
            limit: PAGE_SIZE
        });
    });

    test("test_filter", async () => {
        api.countOrders = vi
            .fn()
            .mockImplementation(async (options) => (options.query ? 1 : 100));
        const { container } = await renderList("/orders?tab=invoice&page=3");
        expect(api.listOrders).toHaveBeenCalledTimes(1);

        // the search is run once the typing stops, as a single search
        // of the whole query on the first page of the tab
        await filter("BD-0");
        await filter("BD-00001");
        expect(search).toBe("?tab=invoice&query=BD-00001");
        expect(api.listOrders).toHaveBeenCalledTimes(1);
        await act(async () => {
            vi.advanceTimersByTime(SEARCH_DELAY);
        });
        expect(api.listOrders).toHaveBeenCalledTimes(2);
        expect(api.listOrders).toHaveBeenLastCalledWith({
            filters: ["status:equals:paid"],
            query: "BD-00001",
            field: undefined,
            skip: 0,
            limit: PAGE_SIZE
        });
        expect(api.countOrders).toHaveBeenLastCalledWith({
            filters: ["status:equals:paid"],
            query: "BD-00001",
            field: undefined
        });
        expect(footer(container)).toBe("1–2 of 11 / 1");

        // clearing the search lists the orders right away
        await filter("");
        expect(search).toBe("?tab=invoice");
        expect(api.listOrders).toHaveBeenCalledTimes(3);
    });

    test("test_filter_trim", async () => {
        // the search is run without the spaces around it (e.g. of a
        // pasted reference or email), as typed in the field
        await renderList();
        await filter("  BD-00001 ");
        await act(async () => {
            vi.advanceTimersByTime(SEARCH_DELAY);
        });
        expect(
            (
                screen.getByRole("searchbox", {
                    name: "Filter orders"
                }) as HTMLInputElement
            ).value
        ).toBe("  BD-00001 ");
        expect(api.listOrders).toHaveBeenLastCalledWith(
            expect.objectContaining({ query: "BD-00001", field: undefined })
        );

        await filter(" ana@example.com ");
        await act(async () => {
            vi.advanceTimersByTime(SEARCH_DELAY);
        });
        expect(api.listOrders).toHaveBeenLastCalledWith(
            expect.objectContaining({
                query: "ana@example.com",
                field: "email"
            })
        );

        // a search of spaces only is no search, listing the orders at once
        const calls = (api.listOrders as ReturnType<typeof vi.fn>).mock.calls
            .length;
        await filter("   ");
        expect(api.listOrders).toHaveBeenCalledTimes(calls + 1);
        expect(api.listOrders).toHaveBeenLastCalledWith(
            expect.objectContaining({ query: "" })
        );
    });

    test("test_filter_field", async () => {
        // an email is searched in the emails of the orders, and a
        // tracking number of CTT in their tracking numbers
        await renderList();
        await filter("ana@example.com");
        await act(async () => {
            vi.advanceTimersByTime(SEARCH_DELAY);
        });
        expect(api.listOrders).toHaveBeenLastCalledWith(
            expect.objectContaining({
                query: "ana@example.com",
                field: "email"
            })
        );
        expect(api.countOrders).toHaveBeenLastCalledWith(
            expect.objectContaining({ field: "email" })
        );

        await filter("RR123456789PT");
        await act(async () => {
            vi.advanceTimersByTime(SEARCH_DELAY);
        });
        expect(api.listOrders).toHaveBeenLastCalledWith(
            expect.objectContaining({
                query: "RR123456789PT",
                field: "tracking_number"
            })
        );
    });

    test("test_filter_stale", async () => {
        // the orders of a search that is not the last one are ignored
        // once retrieved, instead of replacing the ones of the last one
        let resolve: (value: Order[]) => void = () => {};
        api.listOrders = vi
            .fn()
            .mockReturnValueOnce(new Promise((r) => (resolve = r)))
            .mockResolvedValue([mockOrder({ id: 3, reference: "BD-000003" })]);
        const { container } = await renderList();
        expect(container.querySelector(".data-table-loading")).toBeTruthy();
        await filter("BD-000003");
        await act(async () => {
            vi.advanceTimersByTime(SEARCH_DELAY);
        });
        expect(rows(container).map((row) => cells(row)[0])).toEqual([
            "BD-000003"
        ]);

        await act(async () => {
            resolve([mockOrder({ id: 1, reference: "BD-000001" })]);
        });
        expect(rows(container).map((row) => cells(row)[0])).toEqual([
            "BD-000003"
        ]);
    });

    test("test_pages", async () => {
        api.countOrders = vi.fn().mockResolvedValue(60);
        const { container } = await renderList();
        expect(footer(container)).toBe("1–2 of 601 / 3");
        const previous = screen.getByRole("button", { name: "Previous page" });
        const next = screen.getByRole("button", { name: "Next page" });
        expect((previous as HTMLButtonElement).disabled).toBe(true);
        expect((next as HTMLButtonElement).disabled).toBe(false);

        await act(async () => {
            fireEvent.click(next);
        });
        expect(search).toBe("?page=2");
        expect(api.listOrders).toHaveBeenLastCalledWith({
            filters: [],
            query: "",
            field: undefined,
            skip: PAGE_SIZE,
            limit: PAGE_SIZE
        });
        expect(footer(container)).toBe("26–27 of 602 / 3");

        // the footer is shown again once the page is loaded, so its
        // buttons are found again
        await act(async () => {
            fireEvent.click(screen.getByRole("button", { name: "Next page" }));
        });
        expect(search).toBe("?page=3");
        expect(
            (
                screen.getByRole("button", {
                    name: "Next page"
                }) as HTMLButtonElement
            ).disabled
        ).toBe(true);

        await act(async () => {
            fireEvent.click(
                screen.getByRole("button", { name: "Previous page" })
            );
        });
        expect(search).toBe("?page=2");
    });

    test("test_pages_unknown", async () => {
        // without the total the next page is offered while the page is
        // full, as there may be more orders after it
        api.countOrders = vi.fn().mockRejectedValue(new Error("Forbidden"));
        api.listOrders = vi
            .fn()
            .mockResolvedValue(
                Array.from({ length: PAGE_SIZE }, (_, index) =>
                    mockOrder({ id: index + 1, reference: `BD-${index + 1}` })
                )
            );
        const { container } = await renderList();
        expect(footer(container)).toBe(`1–${PAGE_SIZE}1 / 1`);
        const next = screen.getByRole("button", { name: "Next page" });
        expect((next as HTMLButtonElement).disabled).toBe(false);
        cleanup();

        api.listOrders = vi.fn().mockResolvedValue([mockOrder({ id: 1 })]);
        await renderList();
        expect(
            (
                screen.getByRole("button", {
                    name: "Next page"
                }) as HTMLButtonElement
            ).disabled
        ).toBe(true);
    });
});
