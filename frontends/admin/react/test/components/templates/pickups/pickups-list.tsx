import React, { FC } from "react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import {
    act,
    cleanup,
    fireEvent,
    render,
    screen
} from "@testing-library/react";
import {
    Link,
    MemoryRouter,
    Route,
    Routes,
    useLocation
} from "react-router-dom";

import { BudyAPI, Pickup, PickupCounts } from "../../../../api/budy";
import { APIContext } from "../../../../contexts";
import {
    BOARD_SIZE,
    PAGE_SIZE,
    PickupScanner,
    PickupsList,
    PrintNotice,
    printPickups,
    runAll
} from "../../../../components/templates/pickups/pickups-list";
import { SEARCH_DELAY } from "../../../../components/templates/orders/orders-list";

const NOW = new Date(2026, 11, 15, 14, 0, 0).getTime() / 1000;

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

const mockPickup = (values: Partial<Pickup>): Pickup =>
    ({
        id: 7,
        status: "to_dispatch",
        stage: "to_dispatch",
        mode: "transfer",
        overdue: false,
        order: {
            id: 17,
            reference: "BD-000007",
            email: "ana@example.com",
            customer: "Ana Silva",
            status: "paid",
            total: 20,
            currency: null,
            quantity: 2
        },
        store: { id: 1, name: "Norte" },
        source: { id: 2, name: "Sul" },
        created: NOW - 9 * 86400,
        since: NOW - 2 * 3600,
        notifications: [],
        ...values
    }) as Pickup;

const COUNTS: PickupCounts = {
    to_source: 1,
    to_dispatch: 6,
    in_transit: 0,
    to_prepare: 1,
    ready: 1,
    collected: 1200,
    closed: 2,
    active: 9,
    overdue: 1,
    all: 1211,
    shop: null
};

describe("PickupsListTest", () => {
    let api: BudyAPI;

    const renderList = async (path = "/pickups") => {
        const result = render(
            <APIContext.Provider value={api}>
                <MemoryRouter initialEntries={[path]}>
                    <PickupsList />
                    <Routes>
                        <Route path="*" element={<MockLocation />} />
                    </Routes>
                </MemoryRouter>
            </APIContext.Provider>
        );
        await act(async () => {});
        return result;
    };

    const column = (container: HTMLElement, label: string) =>
        container.querySelector(`.pickups-list-column[aria-label='${label}']`);

    const cards = (container: HTMLElement, label: string) =>
        Array.from(
            column(container, label)?.querySelectorAll(".pickups-list-card") ??
                []
        ).map((card) => card.textContent);

    const rows = (container: HTMLElement) =>
        Array.from(container.querySelectorAll("tbody tr"));

    const cells = (row: Element) =>
        Array.from(row.querySelectorAll("td")).map((cell) => cell.textContent);

    beforeEach(() => {
        vi.useFakeTimers({ toFake: ["Date", "setTimeout", "clearTimeout"] });
        vi.setSystemTime(NOW * 1000);
        search = "";
        pathname = "";
        state = null;
        api = {
            baseUrl: "",
            listStores: vi.fn().mockResolvedValue([
                { id: 1, name: "Norte" },
                { id: 2, name: "Sul" }
            ]),
            countPickups: vi.fn().mockResolvedValue(COUNTS),
            listPickups: vi.fn().mockImplementation(async (options) => {
                const pickups: Record<string, Pickup[]> = {
                    to_source: [
                        mockPickup({
                            id: 10,
                            status: "to_source",
                            stage: "to_source",
                            source: null,
                            order: {
                                ...mockPickup({}).order,
                                reference: "BD-000010",
                                customer: null
                            }
                        })
                    ],
                    to_dispatch: [mockPickup({})],
                    to_prepare: [
                        mockPickup({
                            id: 9,
                            status: "at_store",
                            stage: "to_prepare",
                            order: {
                                ...mockPickup({}).order,
                                reference: "BD-000009"
                            }
                        })
                    ],
                    ready: [
                        mockPickup({
                            id: 8,
                            status: "ready",
                            stage: "ready",
                            mode: "reserve",
                            overdue: true,
                            source: { id: 1, name: "Norte" },
                            deadline: NOW - 3600,
                            order: {
                                ...mockPickup({}).order,
                                reference: "BD-000008"
                            }
                        })
                    ]
                };
                const data = pickups[options.stage] ?? [];
                return {
                    total: options.stage === "to_dispatch" ? 6 : data.length,
                    pickups: data
                };
            }),
            actPickup: vi.fn().mockResolvedValue({}),
            printTags: vi
                .fn()
                .mockImplementation(async (ids: number[]) =>
                    ids.map((id) => ({ id: id, printed: true, job: "job" }))
                ),
            scanPickup: vi.fn().mockResolvedValue({
                action: "received",
                pickup: mockPickup({ status: "at_store" })
            }),
            tagsPdfUrl: (ids: number[]) =>
                `/api/pickups/tags.pdf?ids=${ids.join(",")}`
        } as unknown as BudyAPI;
    });

    afterEach(() => {
        cleanup();
        vi.useRealTimers();
    });

    test("test_print_pickups", async () => {
        // the tags are split into the ones printed by the printers and
        // the ones to be printed from their PDF
        api.printTags = vi.fn().mockResolvedValue([
            { id: 7, printed: true, job: "job" },
            { id: 8, printed: false, message: "No printer" }
        ]);
        expect(await printPickups(api, [7, 8])).toEqual({
            printed: [7],
            failed: [{ id: 8, printed: false, message: "No printer" }]
        });

        // a request that fails is the failure of every tag
        api.printTags = vi.fn().mockRejectedValue(new Error("Offline"));
        expect(await printPickups(api, [7, 8])).toEqual({
            printed: [],
            failed: [
                { id: 7, printed: false, message: "Offline" },
                { id: 8, printed: false, message: "Offline" }
            ]
        });
        api.printTags = vi.fn().mockRejectedValue("Offline");
        expect((await printPickups(api, [7])).failed[0].message).toBe(
            "Request failed"
        );
    });

    test("test_print_notice", () => {
        const { container, rerender } = render(
            <PrintNotice
                outcome={{ printed: [7, 8], failed: [] }}
                pdfUrl="/tags.pdf"
            />
        );
        const notice = container.querySelector("[role='status']");
        expect(notice?.className).toBe("pickups-list-notice");
        expect(notice?.textContent).toBe("2 tags sent to the label printer. ");

        // the tags not printed are told so, with their reasons (once)
        // and the link to their PDF, the fallback of the printers
        rerender(
            <PrintNotice
                outcome={{
                    printed: [7],
                    failed: [
                        { id: 8, printed: false, message: "No printer" },
                        { id: 9, printed: false, message: "No printer" }
                    ]
                }}
                pdfUrl="/tags.pdf"
            />
        );
        expect(notice?.className).toBe(
            "pickups-list-notice pickups-list-notice-warning"
        );
        expect(notice?.textContent).toBe(
            "1 tag sent to the label printer. 2 tags not printed (No printer), print from the PDF"
        );
        expect(
            screen
                .getByRole("link", { name: "print from the PDF" })
                .getAttribute("href")
        ).toBe("/tags.pdf");

        rerender(
            <PrintNotice
                outcome={{ printed: [], failed: [{ id: 8, printed: false }] }}
                pdfUrl="/tags.pdf"
            />
        );
        expect(notice?.textContent).toBe(
            "1 tag not printed, print from the PDF"
        );
    });

    test("test_scanner", async () => {
        // the scan of a barcode opens its pickup, with what the scan did
        // to it and the list (with its filters) to go back to, received
        // by the store the office is viewing as
        await renderList("/pickups?tab=in_transit&store=2");
        expect(screen.getByText("Scanner ready")).toBeTruthy();
        let time = NOW * 1000;
        for (const character of "TRF00001") {
            const shift = /[A-Z]/.test(character);
            const code = shift ? `Key${character}` : `Digit${character}`;
            const init = {
                key: character,
                code: code,
                keyCode: character.charCodeAt(0),
                shiftKey: shift
            };
            vi.setSystemTime(time);
            fireEvent.keyDown(document.body, init);
            fireEvent.keyUp(document.body, init);
            time += 10;
        }
        vi.setSystemTime(time);
        await act(async () => {
            fireEvent.keyUp(document.body, { key: "Enter", keyCode: 13 });
        });
        expect(api.scanPickup).toHaveBeenCalledWith("TRF00001", 2);
        expect(pathname).toBe("/pickups/7");
        expect(state).toEqual({
            list: "/pickups?tab=in_transit&store=2",
            scan: "received"
        });
    });

    test("test_scanner_typed", async () => {
        // the code may be typed by hand, when there's no reader, the
        // unknown codes being told so
        api.scanPickup = vi
            .fn()
            .mockRejectedValueOnce(new Error("No pickup found for barcode 'X'"))
            .mockRejectedValueOnce("Offline")
            .mockResolvedValue({ action: "opened", pickup: mockPickup({}) });
        await renderList();
        fireEvent.click(screen.getByRole("button", { name: "Type a code" }));
        const input = screen.getByRole("textbox", { name: "Barcode" });
        fireEvent.change(input, { target: { value: "  " } });
        await act(async () => {
            fireEvent.click(screen.getByRole("button", { name: "Open" }));
        });
        expect(api.scanPickup).not.toHaveBeenCalled();

        fireEvent.change(input, { target: { value: " X " } });
        await act(async () => {
            fireEvent.click(screen.getByRole("button", { name: "Open" }));
        });
        expect(api.scanPickup).toHaveBeenCalledWith("X", null);
        expect(screen.getByRole("alert").textContent).toBe(
            "No pickup found for barcode 'X'"
        );
        expect(pathname).toBe("/pickups");

        await act(async () => {
            fireEvent.click(screen.getByRole("button", { name: "Open" }));
        });
        expect(screen.getByRole("alert").textContent).toBe("Scan failed");

        await act(async () => {
            fireEvent.click(screen.getByRole("button", { name: "Open" }));
        });
        expect(pathname).toBe("/pickups/7");
        expect(state).toEqual({ list: "/pickups", scan: "opened" });
    });

    test("test_scanner_stale", async () => {
        const scans: ((value: unknown) => void)[] = [];
        const failures: ((reason: unknown) => void)[] = [];
        api.scanPickup = vi.fn().mockImplementation(
            () =>
                new Promise((resolve, reject) => {
                    scans.push(resolve);
                    failures.push(reject);
                })
        );
        render(
            <APIContext.Provider value={api}>
                <MemoryRouter initialEntries={["/pickups"]}>
                    <Link to="/orders">Orders</Link>
                    <Routes>
                        <Route path="/pickups" element={<PickupScanner />} />
                        <Route path="*" element={null} />
                    </Routes>
                    <Routes>
                        <Route path="*" element={<MockLocation />} />
                    </Routes>
                </MemoryRouter>
            </APIContext.Provider>
        );
        fireEvent.click(screen.getByRole("button", { name: "Type a code" }));
        const scan = (code: string) => {
            const input = screen.getByRole("textbox", { name: "Barcode" });
            fireEvent.change(input, { target: { value: code } });
            fireEvent.click(screen.getByRole("button", { name: "Open" }));
        };

        // the scans that are not the last one open no pickup (nor fail),
        // as their answers may come after the one of the last scan
        scan("FIRST");
        scan("SECOND");
        scan("THIRD");
        await act(async () => {
            scans[0]({ action: "opened", pickup: mockPickup({ id: 1 }) });
            failures[1](new Error("Unknown"));
        });
        expect(pathname).toBe("/pickups");
        expect(screen.queryByRole("alert")).toBe(null);

        // and so does the one whose page was left in the meantime
        fireEvent.click(screen.getByRole("link", { name: "Orders" }));
        await act(async () => {
            scans[2]({ action: "opened", pickup: mockPickup({ id: 3 }) });
        });
        expect(pathname).toBe("/orders");
    });

    test("test_run_all", async () => {
        // the action runs on every pickup, the failures (named by the
        // orders of their pickups) not stopping the others
        const first = mockPickup({ id: 7 });
        const second = mockPickup({
            id: 8,
            order: { ...mockPickup({}).order, reference: "BD-000008" }
        });
        const third = mockPickup({ id: 9 });
        const run = vi
            .fn()
            .mockResolvedValueOnce({})
            .mockRejectedValueOnce(new Error("Invalid status"))
            .mockResolvedValueOnce({});
        expect(await runAll([first, second, third], run)).toEqual({
            done: [first, third],
            failures: ["BD-000008: Invalid status"]
        });
        expect(run).toHaveBeenCalledTimes(3);
    });

    test("test_render", async () => {
        const { container } = await renderList();
        expect(
            screen.getByRole("heading", { name: "Store pickups" })
        ).toBeTruthy();
        expect(screen.getByText("9 need action, oldest first")).toBeTruthy();
        expect(api.countPickups).toHaveBeenCalledWith(null);

        // the tabs are the board and the stages, with their counts
        expect(
            screen
                .getAllByRole("button")
                .filter((button) => button.closest(".pickups-list-filters"))
                .map((button) => button.textContent)
        ).toEqual([
            "Board9",
            "To source1",
            "To dispatch6",
            "In transit0",
            "To prepare1",
            "Ready1",
            "Overdue1",
            "Collected1,200",
            "Expired or canceled2",
            "All1,211"
        ]);

        // each column of the board shows the oldest pickups of its stage
        expect(api.listPickups).toHaveBeenCalledWith({
            stage: "to_dispatch",
            query: "",
            store: null,
            limit: BOARD_SIZE
        });
        expect(cards(container, "To source")).toEqual([
            "BD-000010ana@example.comto Norte2 h waitingAssign source"
        ]);
        expect(cards(container, "To dispatch")).toEqual([
            "BD-000007Ana SilvaSul → Norte2 h waiting"
        ]);
        expect(cards(container, "In transit")).toEqual([]);
        expect(column(container, "In transit")?.textContent).toBe(
            "In transit0None"
        );
        expect(cards(container, "To prepare")).toEqual([
            "BD-000009Ana SilvaSul → Norte2 h waitingMark ready"
        ]);
        expect(cards(container, "Ready")).toEqual([
            "BD-000008OverdueAna Silvareserved at Nortecollect by 15 Dec"
        ]);
        expect(
            screen.getByRole("link", { name: "BD-000007" }).getAttribute("href")
        ).toBe("/pickups/7");

        // the rest of a stage is in its tab
        await act(async () => {
            fireEvent.click(screen.getByRole("button", { name: "5 more" }));
        });
        expect(search).toBe("?tab=to_dispatch");
    });

    test("test_render_table", async () => {
        const { container } = await renderList("/pickups?tab=ready");
        expect(api.listPickups).toHaveBeenCalledWith({
            stage: "ready",
            query: "",
            store: null,
            skip: 0,
            limit: PAGE_SIZE
        });
        expect(
            Array.from(container.querySelectorAll("thead th")).map(
                (header) => header.textContent
            )
        ).toEqual([
            "",
            "Order",
            "Customer",
            "Route",
            "Status",
            "Items",
            "Total"
        ]);
        expect(cells(rows(container)[0])).toEqual([
            "",
            "BD-000008",
            "Ana Silvaana@example.com",
            "reserved at Norte",
            "Overduecollect by 15 Dec",
            "2",
            "20.00"
        ]);
        expect(
            container.querySelector(".pickups-list-footer")?.textContent
        ).toBe("1–1 of 11 / 1");

        // the pickup is opened with the list it was opened from
        await act(async () => {
            fireEvent.click(rows(container)[0].querySelector("td + td + td")!);
        });
        expect(pathname).toBe("/pickups/8");
        expect(state).toEqual({ list: "/pickups?tab=ready" });
    });

    test("test_render_transfer", async () => {
        // the pickups in transit show their transfer and how long ago
        // they were sent
        api.listPickups = vi.fn().mockResolvedValue({
            total: 1,
            pickups: [
                mockPickup({
                    status: "in_transit",
                    stage: "in_transit",
                    transfer_code: "TRF00001",
                    dispatch_date: NOW - 5 * 3600
                })
            ]
        });
        const { container } = await renderList("/pickups?tab=in_transit");
        expect(cells(rows(container)[0]).slice(3, 5)).toEqual([
            "Sul → NorteTRF00001",
            "In transitsent 5 h ago"
        ]);
    });

    test("test_pages", async () => {
        api.listPickups = vi.fn().mockResolvedValue({
            total: 60,
            pickups: Array.from({ length: PAGE_SIZE }, (_, index) =>
                mockPickup({ id: index + 1 })
            )
        });
        const { container } = await renderList("/pickups?tab=all&page=2");
        expect(api.listPickups).toHaveBeenCalledWith({
            stage: "all",
            query: "",
            store: null,
            skip: PAGE_SIZE,
            limit: PAGE_SIZE
        });
        expect(
            container.querySelector(".pickups-list-footer")?.textContent
        ).toBe("26–50 of 602 / 3");
        await act(async () => {
            fireEvent.click(screen.getByRole("button", { name: "Next page" }));
        });
        expect(search).toBe("?tab=all&page=3");
        await act(async () => {
            fireEvent.click(
                screen.getByRole("button", { name: "Previous page" })
            );
        });
        expect(search).toBe("?tab=all&page=2");

        // a page past the last one is replaced by the last one
        cleanup();
        await renderList("/pickups?tab=all&page=9");
        expect(search).toBe("?tab=all&page=3");
    });

    test("test_search", async () => {
        await renderList("/pickups?tab=all");
        fireEvent.change(
            screen.getByRole("searchbox", { name: "Filter pickups" }),
            { target: { value: " BD-000007 " } }
        );
        expect(search).toBe("?tab=all&query=+BD-000007+");

        // the search is run once the typing stops, without the spaces
        // around it, from the first page
        expect(api.listPickups).not.toHaveBeenCalledWith(
            expect.objectContaining({ query: "BD-000007" })
        );
        await act(async () => {
            vi.advanceTimersByTime(SEARCH_DELAY);
        });
        expect(api.listPickups).toHaveBeenCalledWith({
            stage: "all",
            query: "BD-000007",
            store: null,
            skip: 0,
            limit: PAGE_SIZE
        });
    });

    test("test_viewing", async () => {
        // the office views the pickups of any shop, or of every shop
        await renderList();
        const select = screen.getByRole("combobox");
        expect(
            Array.from(select.querySelectorAll("option")).map(
                (option) => option.textContent
            )
        ).toEqual(["All shops", "Norte", "Sul"]);
        await act(async () => {
            fireEvent.change(select, { target: { value: "2" } });
        });
        expect(search).toBe("?store=2");
        expect(api.countPickups).toHaveBeenCalledWith(2);
        expect(api.listPickups).toHaveBeenCalledWith(
            expect.objectContaining({ stage: "ready", store: 2 })
        );
        await act(async () => {
            fireEvent.change(select, { target: { value: "" } });
        });
        expect(search).toBe("");
    });

    test("test_viewing_shop", async () => {
        // a shop account views its own shop only, with no choice
        api.countPickups = vi
            .fn()
            .mockResolvedValue({ ...COUNTS, shop: { id: 2, name: "Sul" } });
        await renderList();
        expect(screen.queryByRole("combobox")).toBe(null);
        expect(
            document.querySelector(".pickups-list-viewing")?.textContent
        ).toBe("Viewing as Sul");
        expect(
            screen.getByText("9 need action at Sul, oldest first")
        ).toBeTruthy();
    });

    test("test_dispatch", async () => {
        // the selected pickups to dispatch are dispatched and their tags
        // printed right away, the pickups and counts being refreshed
        const { container } = await renderList();
        expect(container.querySelector(".data-table-footer")).toBe(null);
        fireEvent.click(
            screen.getByRole("checkbox", { name: "Select BD-000007" })
        );
        expect(
            container.querySelector(".pickups-list-card-selected")?.textContent
        ).toContain("BD-000007");
        expect(container.querySelector(".data-table-footer")?.textContent).toBe(
            "1 selectedDispatch and printPrint tagsPDF"
        );
        expect(
            screen.getByRole("link", { name: "PDF" }).getAttribute("href")
        ).toBe("/api/pickups/tags.pdf?ids=7");
        await act(async () => {
            fireEvent.click(
                screen.getByRole("button", { name: "Dispatch and print" })
            );
        });
        expect(api.actPickup).toHaveBeenCalledWith(7, "dispatch");
        expect(api.printTags).toHaveBeenCalledWith([7]);
        expect(screen.getByRole("status").textContent).toBe(
            "1 tag sent to the label printer. "
        );
        expect(api.countPickups).toHaveBeenCalledTimes(2);
        expect(container.querySelector(".data-table-footer")).toBe(null);
    });

    test("test_dispatch_error", async () => {
        // a dispatch refused is told, the others still being dispatched
        api.actPickup = vi.fn().mockRejectedValue(new Error("Already sent"));
        await renderList();
        fireEvent.click(
            screen.getByRole("checkbox", { name: "Select BD-000007" })
        );
        await act(async () => {
            fireEvent.click(
                screen.getByRole("button", { name: "Dispatch and print" })
            );
        });
        expect(screen.getByText("BD-000007: Already sent")).toBeTruthy();

        // the tags of the parcels not dispatched are not printed
        expect(api.printTags).not.toHaveBeenCalled();
    });

    test("test_mark_ready", async () => {
        await renderList();
        await act(async () => {
            fireEvent.click(screen.getByRole("button", { name: "Mark ready" }));
        });
        expect(api.actPickup).toHaveBeenCalledWith(9, "ready");
        expect(api.countPickups).toHaveBeenCalledTimes(2);

        // and the selected ones to prepare, from the selection bar
        api.actPickup = vi.fn().mockRejectedValue("Refused");
        fireEvent.click(
            screen.getByRole("checkbox", { name: "Select BD-000009" })
        );
        const bar = document.querySelector(".data-table-footer") as HTMLElement;
        await act(async () => {
            fireEvent.click(
                Array.from(bar.querySelectorAll("button")).find(
                    (button) => button.textContent === "Mark ready"
                )!
            );
        });
        expect(api.actPickup).toHaveBeenCalledWith(9, "ready");
        expect(screen.getByText("BD-000009: Request failed")).toBeTruthy();
    });

    test("test_print_tags", async () => {
        // the selected tags are printed, with the pickups of the tabs
        api.printTags = vi
            .fn()
            .mockResolvedValue([
                { id: 8, printed: false, message: "No printer" }
            ]);
        await renderList("/pickups?tab=ready");
        fireEvent.click(
            screen.getByRole("checkbox", { name: "Select BD-000008" })
        );
        expect(
            document.querySelector(".pickups-list-footer")?.textContent
        ).toBe("1 selectedPrint tagsPDF");
        await act(async () => {
            fireEvent.click(screen.getByRole("button", { name: "Print tags" }));
        });
        expect(api.printTags).toHaveBeenCalledWith([8]);
        expect(
            screen
                .getByRole("link", { name: "print from the PDF" })
                .getAttribute("href")
        ).toBe("/api/pickups/tags.pdf?ids=8");

        // a pickup selected twice is not selected
        fireEvent.click(
            screen.getByRole("checkbox", { name: "Select BD-000008" })
        );
        fireEvent.click(
            screen.getByRole("checkbox", { name: "Select BD-000008" })
        );
        expect(
            document.querySelector(".pickups-list-footer")?.textContent
        ).toBe("1–1 of 11 / 1");
    });

    test("test_errors", async () => {
        // the pickups that can't be loaded are told so, with no counts
        api.countPickups = vi.fn().mockRejectedValue(new Error("Forbidden"));
        api.listPickups = vi.fn().mockRejectedValue(new Error("Forbidden"));
        api.listStores = vi.fn().mockRejectedValue(new Error("Forbidden"));
        const { container } = await renderList();
        expect(
            screen.getByText("Couldn't load the pickups: Forbidden")
        ).toBeTruthy();
        expect(
            screen.getByText("Store pickups run by budy, oldest first")
        ).toBeTruthy();
        expect(screen.getByRole("button", { name: "Board" }).textContent).toBe(
            "Board"
        );
        expect(column(container, "Ready")?.textContent).toBe("Ready0None");
        cleanup();

        api.listPickups = vi.fn().mockRejectedValue("Forbidden");
        const result = await renderList("/pickups?tab=all");
        expect(
            screen.getByText("Couldn't load the pickups: Request failed")
        ).toBeTruthy();
        expect(
            result.container.querySelector(".pickups-list-footer")?.textContent
        ).toBe("01 / 1");
    });

    test("test_stale", async () => {
        // the pickups of a fetch that is not the last one are ignored
        let resolve: (value: unknown) => void = () => {};
        api.listPickups = vi
            .fn()
            .mockReturnValueOnce(new Promise((r) => (resolve = r)))
            .mockResolvedValue({ total: 0, pickups: [] });
        await renderList("/pickups?tab=all");
        await act(async () => {
            fireEvent.click(screen.getByRole("button", { name: /^Ready/ }));
        });
        await act(async () => {
            resolve({ total: 1, pickups: [mockPickup({})] });
        });
        expect(screen.getByText("Nothing matches these filters")).toBeTruthy();
    });

    test("test_stale_counts", async () => {
        // the counts of a fetch that is not the last one are ignored, as
        // the ones of the store viewed before, and so is their failure
        const fetches: [(value: unknown) => void, (reason: unknown) => void][] =
            [];
        api.countPickups = vi.fn().mockImplementation(
            () =>
                new Promise((resolve, reject) => {
                    fetches.push([resolve, reject]);
                })
        );
        await renderList();
        const select = screen.getByRole("combobox");
        for (const store of ["1", "2"]) {
            await act(async () => {
                fireEvent.change(select, { target: { value: store } });
            });
        }
        await act(async () => {
            fetches[2][0]({ ...COUNTS, active: 3 });
        });
        await act(async () => {
            fetches[0][0]({ ...COUNTS, active: 9 });
            fetches[1][1](new Error("Offline"));
        });
        expect(screen.getByText("3 need action, oldest first")).toBeTruthy();
    });

    test("test_board_loading", async () => {
        // the cards of the board can't be selected nor acted on while the
        // ones of another store replace them
        const { container } = await renderList();
        const disabled = () =>
            Array.from(
                container.querySelectorAll<HTMLInputElement>(
                    ".pickups-list-card input, .pickups-list-card button"
                )
            ).map((element) => element.disabled);
        expect(disabled()).toEqual([false, false, false, false, false]);
        const listPickups = api.listPickups;
        let resolve: () => void = () => {};
        const loaded = new Promise<void>((r) => (resolve = r));
        api.listPickups = vi.fn().mockImplementation(async (options) => {
            await loaded;
            return listPickups(options);
        });
        await act(async () => {
            fireEvent.change(screen.getByRole("combobox"), {
                target: { value: "2" }
            });
        });
        expect(disabled()).toEqual([true, true, true, true, true]);
        await act(async () => resolve());
        expect(disabled()).toEqual([false, false, false, false, false]);
    });
});
