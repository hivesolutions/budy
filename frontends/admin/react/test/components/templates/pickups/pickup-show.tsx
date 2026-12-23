import React, { FC } from "react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import {
    act,
    cleanup,
    fireEvent,
    render,
    screen,
    within
} from "@testing-library/react";
import {
    MemoryRouter,
    NavigateFunction,
    Route,
    Routes,
    useLocation,
    useNavigate
} from "react-router-dom";

import { BudyAPI, PickupDetail } from "../../../../api/budy";
import { APIContext } from "../../../../contexts";
import {
    PickupShow,
    pickupEvents
} from "../../../../components/templates/pickups/pickup-show";

const NOW = new Date(2026, 11, 15, 14, 0, 0).getTime() / 1000;

let pathname = "";
let navigate: NavigateFunction = () => {};

const MockLocation: FC = () => {
    pathname = useLocation().pathname;
    navigate = useNavigate();
    return null;
};

const mockPickup = (values: Partial<PickupDetail>): PickupDetail =>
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
        created: NOW - 2 * 3600,
        since: NOW - 2 * 3600,
        notifications: [],
        items: [
            {
                description: "Ring",
                sku: "0202ARG0003",
                size: "12",
                quantity: 2,
                stock_here: 0,
                stock_source: 5
            }
        ],
        events: [{ status: "to_dispatch", timestamp: NOW - 2 * 3600 }],
        messages: [],
        phone: "+351 912 345 678",
        printer: true,
        time: NOW,
        ...values
    }) as PickupDetail;

describe("PickupShowTest", () => {
    let api: BudyAPI;

    const renderShow = async (
        path = "/pickups/7",
        state: unknown = undefined
    ) => {
        const result = render(
            <APIContext.Provider value={api}>
                <MemoryRouter
                    initialEntries={[{ pathname: path, state: state }]}
                >
                    <Routes>
                        <Route path="/pickups/:id" element={<PickupShow />} />
                    </Routes>
                    <Routes>
                        <Route path="*" element={<MockLocation />} />
                    </Routes>
                </MemoryRouter>
            </APIContext.Provider>
        );
        await act(async () => {});
        return result;
    };

    const section = (container: HTMLElement, title: string) =>
        Array.from(container.querySelectorAll(".pickup-show-section"))
            .find(
                (section) => section.querySelector("h3")?.textContent === title
            )
            ?.textContent?.slice(title.length);

    const milestones = (container: HTMLElement) =>
        Array.from(container.querySelectorAll(".pickup-show-milestone")).map(
            (milestone) => [milestone.textContent, milestone.className]
        );

    beforeEach(() => {
        vi.useFakeTimers({ toFake: ["Date"] });
        vi.setSystemTime(NOW * 1000);
        pathname = "";
        api = {
            baseUrl: "",
            getPickup: vi.fn().mockResolvedValue(mockPickup({})),
            actPickup: vi.fn().mockResolvedValue(
                mockPickup({
                    status: "in_transit",
                    stage: "in_transit",
                    dispatch_date: NOW
                })
            ),
            listStores: vi.fn().mockResolvedValue([
                { id: 1, name: "Norte" },
                { id: 2, name: "Sul" }
            ]),
            printTags: vi
                .fn()
                .mockResolvedValue([{ id: 7, printed: true, job: "job" }]),
            scanPickup: vi.fn(),
            tagsPdfUrl: (ids: number[]) =>
                `/api/pickups/tags.pdf?ids=${ids.join(",")}`
        } as unknown as BudyAPI;
    });

    afterEach(() => {
        cleanup();
        vi.useRealTimers();
    });

    test("test_pickup_events", () => {
        // the changes of the status are told newest first, with the
        // printing of the tag among them
        const events = pickupEvents(
            mockPickup({
                status: "ready",
                transfer_code: "TRF00001",
                print_date: NOW - 3500,
                events: [
                    { status: "to_dispatch", timestamp: NOW - 3600 },
                    { status: "in_transit", timestamp: NOW - 3400 },
                    { status: "at_store", timestamp: NOW - 600 },
                    { status: "ready", timestamp: NOW - 60 },
                    { status: "on_hold", timestamp: NOW - 30 }
                ],
                messages: [
                    { name: "pickup.ready", channel: "http", timestamp: NOW },
                    { name: "pickup.ready", channel: "kafka", timestamp: NOW },
                    { name: "pickup.ready", channel: "nexmo", timestamp: NOW }
                ]
            })
        );
        expect(
            events.map((event) => [event.title, event.detail, event.variant])
        ).toEqual([
            ["on hold", undefined, undefined],
            ["Ready", "The pickup code was sent by email and SMS", "success"],
            ["Received at Norte", undefined, "info"],
            ["Dispatched by Sul", "Omni transfer TRF00001", "info"],
            ["Tag printed", "Through Colony Print", undefined],
            ["Sourced from Sul", undefined, undefined]
        ]);

        // a parcel carried with no transfer, and a pickup with no source
        expect(
            pickupEvents(
                mockPickup({
                    source: null,
                    events: [
                        { status: "to_source", timestamp: NOW - 60 },
                        { status: "to_dispatch", timestamp: NOW - 30 },
                        { status: "in_transit", timestamp: NOW }
                    ]
                })
            ).map((event) => [event.title, event.detail])
        ).toEqual([
            ["Dispatched by the source", "Carried without an Omni transfer"],
            ["Sourced from a shop", undefined],
            ["Waiting for a source", "No shop holds every item"]
        ]);

        // a ready pickup whose customer was not notified is told so, even if
        // its event was sent to another system
        for (const messages of [
            [],
            [{ name: "pickup.ready", channel: "kafka", timestamp: NOW }],
            [{ name: "pickup.reminder", channel: "http", timestamp: NOW }]
        ]) {
            expect(
                pickupEvents(
                    mockPickup({
                        events: [{ status: "ready", timestamp: NOW }],
                        messages: messages
                    })
                )[0].detail
            ).toBe("The pickup code was not sent to the customer");
        }
    });

    test("test_render", async () => {
        const { container } = await renderShow();
        expect(api.getPickup).toHaveBeenCalledWith("7");
        expect(screen.getByRole("heading", { name: "BD-000007" })).toBeTruthy();
        expect(
            screen.getByText("Ana Silva · 2 items · 20.00 · pickup at Norte")
        ).toBeTruthy();
        expect(
            container.querySelector(".content-header .status")?.textContent
        ).toBe("To dispatch");

        // the progress of the pickup, with its current milestone
        expect(milestones(container)).toEqual([
            [
                "Sourced15 Dec, 12:00",
                "pickup-show-milestone pickup-show-milestone-done pickup-show-milestone-current"
            ],
            ["Dispatched–", "pickup-show-milestone"],
            ["In transit–", "pickup-show-milestone"],
            ["Received–", "pickup-show-milestone"],
            ["Ready–", "pickup-show-milestone"],
            ["Collected–", "pickup-show-milestone"]
        ]);

        // the items with their stock here and at the source
        expect(
            Array.from(container.querySelectorAll("thead th")).map(
                (header) => header.textContent
            )
        ).toEqual(["Product", "Qty", "Here (Norte)", "Source (Sul)"]);
        expect(
            Array.from(container.querySelectorAll("tbody td")).map(
                (cell) => cell.textContent
            )
        ).toEqual(["Ring0202ARG0003 · size 12", "2", "0", "5"]);
        expect(screen.getByText("Sourced from Sul")).toBeTruthy();

        expect(section(container, "Route")).toBe("Sul → Norte");
        expect(section(container, "Omni transfer")).toBe(undefined);
        expect(section(container, "Label")).toBe("Not printed yetPrintPDF");
        expect(section(container, "Contact")).toBe(
            "Ana Silvaana@example.com+351 912 345 678"
        );
        expect(section(container, "Notified")).toBe("Nothing sent yet");
        expect(
            screen.getByRole("link", { name: "BD-000007" }).getAttribute("href")
        ).toBe("/orders/17");
        expect(
            screen
                .getByRole("link", { name: "Store pickups" })
                .getAttribute("href")
        ).toBe("/pickups");
    });

    test("test_render_list", async () => {
        // the page goes back to the list (with its filters) it was opened
        // from, and tells what the scan that opened it did
        await renderShow("/pickups/7", {
            list: "/pickups?tab=in_transit",
            scan: "received"
        });
        expect(
            screen
                .getByRole("link", { name: "Store pickups" })
                .getAttribute("href")
        ).toBe("/pickups?tab=in_transit");
        expect(screen.getByRole("status").textContent).toBe(
            "Parcel received, scanned at the store"
        );

        // the notice of the scan is gone once the pickup is changed
        api.actPickup = vi.fn().mockResolvedValue(mockPickup({}));
        await act(async () => {
            fireEvent.click(
                screen.getByRole("button", { name: "Cancel pickup" })
            );
        });
        await act(async () => {
            fireEvent.click(
                within(screen.getByRole("dialog")).getByRole("button", {
                    name: "Cancel pickup"
                })
            );
        });
        expect(screen.queryByRole("status")).toBe(null);
        cleanup();

        await renderShow("/pickups/7", { scan: "unknown" });
        expect(screen.queryByRole("status")).toBe(null);
    });

    test("test_render_error", async () => {
        api.getPickup = vi.fn().mockRejectedValue(new Error("Not found"));
        await renderShow();
        expect(
            screen.getByRole("heading", { name: "Store pickup" })
        ).toBeTruthy();
        expect(screen.getByText("Not found")).toBeTruthy();
        cleanup();

        api.getPickup = vi.fn().mockRejectedValue("Not found");
        await renderShow();
        expect(screen.getByText("Pickup not found")).toBeTruthy();
    });

    test("test_dispatch", async () => {
        // the parcel is dispatched and its tag printed right away, as
        // it's packed with it, the pickup being then shown as printed
        const dispatched = mockPickup({
            status: "in_transit",
            stage: "in_transit",
            dispatch_date: NOW
        });
        api.getPickup = vi
            .fn()
            .mockResolvedValueOnce(mockPickup({}))
            .mockResolvedValue({ ...dispatched, print_date: NOW });
        const { container } = await renderShow();
        expect(screen.getByText("Dispatch from Sul")).toBeTruthy();
        await act(async () => {
            fireEvent.click(
                screen.getByRole("button", { name: "Dispatch and print" })
            );
        });
        expect(api.actPickup).toHaveBeenCalledWith(7, "dispatch", {});
        expect(api.printTags).toHaveBeenCalledWith([7]);
        expect(screen.getByRole("status").textContent).toBe(
            "1 tag sent to the label printer. "
        );
        expect(screen.getByText("Receive at Norte")).toBeTruthy();
        expect(section(container, "Omni transfer")).toBe(
            "Carried without an Omni transfer"
        );
        expect(section(container, "Label")).toBe(
            "Printed 15 Dec, 14:00Print againPDF"
        );

        // a reload that fails keeps the pickup as dispatched, with the
        // outcome of the print
        cleanup();
        api.getPickup = vi
            .fn()
            .mockResolvedValueOnce(mockPickup({}))
            .mockRejectedValue(new Error("Offline"));
        await renderShow();
        await act(async () => {
            fireEvent.click(
                screen.getByRole("button", { name: "Dispatch and print" })
            );
        });
        expect(screen.getByText("Receive at Norte")).toBeTruthy();
        expect(screen.getByRole("status").textContent).toBe(
            "1 tag sent to the label printer. "
        );
    });

    test("test_dispatch_error", async () => {
        api.actPickup = vi
            .fn()
            .mockRejectedValueOnce(new Error("Invalid status"))
            .mockRejectedValueOnce("Refused");
        await renderShow();
        await act(async () => {
            fireEvent.click(
                screen.getByRole("button", { name: "Dispatch and print" })
            );
        });
        expect(screen.getByText("Invalid status")).toBeTruthy();
        expect(api.printTags).not.toHaveBeenCalled();
        await act(async () => {
            fireEvent.click(
                screen.getByRole("button", { name: "Dispatch and print" })
            );
        });
        expect(screen.getByText("Request failed")).toBeTruthy();
    });

    test("test_assign", async () => {
        // a pickup with no source gets one of the shops, by hand
        api.getPickup = vi.fn().mockResolvedValue(
            mockPickup({
                status: "to_source",
                stage: "to_source",
                source: null,
                items: [
                    {
                        description: "Ring",
                        quantity: 1,
                        stock_here: 0,
                        stock_source: null
                    }
                ]
            })
        );
        const { container } = await renderShow();
        expect(section(container, "Route")).toBe("To Norte, no source yet");
        expect(
            Array.from(container.querySelectorAll("thead th")).map(
                (header) => header.textContent
            )
        ).toEqual(["Product", "Qty", "Here (Norte)"]);
        const assign = screen.getByRole("button", { name: "Assign source" });
        expect((assign as HTMLButtonElement).disabled).toBe(true);
        fireEvent.change(
            screen.getByRole("combobox", { name: "Source store" }),
            {
                target: { value: "2" }
            }
        );
        await act(async () => {
            fireEvent.click(assign);
        });
        expect(api.actPickup).toHaveBeenCalledWith(7, "assign", { store: 2 });
    });

    test("test_assign_stores", async () => {
        // the shops that can't be listed leave nothing to pick
        api.listStores = vi.fn().mockRejectedValue(new Error("Forbidden"));
        api.getPickup = vi.fn().mockResolvedValue(
            mockPickup({
                status: "to_source",
                stage: "to_source",
                source: null
            })
        );
        await renderShow();
        expect(
            Array.from(
                screen
                    .getByRole("combobox", { name: "Source store" })
                    .querySelectorAll("option")
            ).map((option) => option.textContent)
        ).toEqual(["Pick a shop"]);
    });

    test("test_receive", async () => {
        api.getPickup = vi.fn().mockResolvedValue(
            mockPickup({
                status: "in_transit",
                stage: "in_transit",
                transfer_code: "TRF00001",
                dispatch_date: NOW - 3600
            })
        );
        api.actPickup = vi.fn().mockImplementation(async (id, action) =>
            action === "sync"
                ? mockPickup({
                      status: "in_transit",
                      stage: "in_transit",
                      transfer_code: "TRF00001",
                      transport_slip: "TRS00001",
                      atcud: "ABCD1234-1",
                      dispatch_date: NOW - 3600
                  })
                : mockPickup({ status: "at_store", stage: "to_prepare" })
        );
        const { container } = await renderShow();
        expect(section(container, "Omni transfer")).toBe("TRF00001");
        expect(section(container, "Transport slip")).toBe("Not issued yetSync");

        // the transport slip issued by Omni since the dispatch is synced
        await act(async () => {
            fireEvent.click(screen.getByRole("button", { name: "Sync" }));
        });
        expect(api.actPickup).toHaveBeenCalledWith(7, "sync", {});
        expect(section(container, "Transport slip")).toBe(
            "TRS00001ATCUD ABCD1234-1"
        );

        await act(async () => {
            fireEvent.click(screen.getByRole("button", { name: "Receive" }));
        });
        expect(api.actPickup).toHaveBeenCalledWith(7, "receive", {});
        expect(screen.getByText("Prepare the pickup")).toBeTruthy();
    });

    test("test_ready", async () => {
        api.getPickup = vi.fn().mockResolvedValue(
            mockPickup({
                status: "reserved",
                stage: "to_prepare",
                mode: "reserve"
            })
        );
        await renderShow();
        expect(
            screen.getByText("Ana Silva · 2 items · 20.00 · reserved at Norte")
        ).toBeTruthy();
        await act(async () => {
            fireEvent.click(screen.getByRole("button", { name: "Mark ready" }));
        });
        expect(api.actPickup).toHaveBeenCalledWith(7, "ready", {});
    });

    test("test_confirm", async () => {
        // the pickup is handed over with the code of the customer, a
        // wrong code being told so, with nothing handed over
        api.getPickup = vi.fn().mockResolvedValue(
            mockPickup({
                status: "ready",
                stage: "ready",
                ready_date: NOW - 86400,
                deadline: NOW + 10 * 86400,
                notifications: ["pickup.ready", "pickup.custom"],
                messages: [
                    { name: "pickup.ready", channel: "http", timestamp: NOW },
                    { name: "pickup.ready", channel: "nexmo", timestamp: NOW },
                    { name: "pickup.custom", channel: "http", timestamp: NOW }
                ]
            })
        );
        api.actPickup = vi
            .fn()
            .mockRejectedValueOnce(new Error("Invalid pickup code"))
            .mockResolvedValue(
                mockPickup({
                    status: "collected",
                    stage: "collected",
                    collect_date: NOW
                })
            );
        const { container } = await renderShow();
        expect(screen.getByText("Hand over to Ana Silva")).toBeTruthy();
        expect(
            container.querySelector(".pickup-show-deadline")?.textContent
        ).toBe("Collect by 25 Dec · 10 days left");
        expect(section(container, "Notified")).toBe(
            "Ready, with the codeemail and SMS · 15 Dec, 14:00" +
                "pickup.customemail · 15 Dec, 14:00"
        );
        expect(milestones(container)[5][0]).toBe("Collectedby 25 Dec");

        const confirm = screen.getByRole("button", { name: "Confirm pickup" });
        expect((confirm as HTMLButtonElement).disabled).toBe(true);
        const code = screen.getByRole("textbox", { name: "Pickup code" });
        fireEvent.change(code, { target: { value: "000000" } });
        await act(async () => {
            fireEvent.click(confirm);
        });
        expect(api.actPickup).toHaveBeenCalledWith(7, "confirm", {
            code: "000000"
        });
        expect(screen.getByText("Invalid pickup code")).toBeTruthy();
        expect((code as HTMLInputElement).value).toBe("000000");

        fireEvent.change(code, { target: { value: " 123456 " } });
        await act(async () => {
            fireEvent.click(confirm);
        });
        expect(api.actPickup).toHaveBeenLastCalledWith(7, "confirm", {
            code: "123456"
        });
        expect(screen.queryByText("Invalid pickup code")).toBe(null);
        expect(
            container.querySelector(".content-header .status")?.textContent
        ).toBe("Collected");
        expect(screen.queryByRole("button", { name: "Cancel pickup" })).toBe(
            null
        );
    });

    test("test_remind", async () => {
        api.getPickup = vi.fn().mockResolvedValue(
            mockPickup({
                status: "ready",
                stage: "ready",
                deadline: NOW + 3600
            })
        );
        api.actPickup = vi.fn().mockResolvedValue(
            mockPickup({
                status: "ready",
                stage: "ready",
                deadline: NOW + 3600,
                notifications: ["pickup.ready", "pickup.reminder"],
                messages: [
                    { name: "pickup.ready", channel: "http", timestamp: NOW },
                    {
                        name: "pickup.reminder",
                        channel: "nexmo",
                        timestamp: NOW
                    }
                ]
            })
        );
        const { container } = await renderShow();
        expect(
            container.querySelector(".pickup-show-deadline")?.textContent
        ).toBe("Collect by 15 Dec · last day");
        await act(async () => {
            fireEvent.click(
                screen.getByRole("button", { name: "Send reminder" })
            );
        });
        expect(api.actPickup).toHaveBeenCalledWith(7, "remind", {});
        expect(section(container, "Notified")).toBe(
            "Ready, with the codeemail · 15 Dec, 14:00" +
                "ReminderSMS · 15 Dec, 14:00"
        );
    });

    test("test_expire", async () => {
        // an overdue pickup is expired once confirmed, as the order is
        // canceled and flagged to be refunded
        api.getPickup = vi.fn().mockResolvedValue(
            mockPickup({
                status: "ready",
                stage: "ready",
                overdue: true,
                deadline: NOW - 86400
            })
        );
        api.actPickup = vi
            .fn()
            .mockResolvedValue(
                mockPickup({ status: "expired", stage: "closed" })
            );
        const { container } = await renderShow();
        expect(
            container.querySelector(".pickup-show-deadline")?.className
        ).toBe("pickup-show-deadline pickup-show-deadline-overdue");
        expect(
            container.querySelector(".pickup-show-deadline")?.textContent
        ).toBe("Collect by 14 Dec · past the deadlineExpire");
        fireEvent.click(screen.getByRole("button", { name: "Expire" }));
        const dialog = screen.getByRole("dialog", {
            name: "Expire this pickup?"
        });
        fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
        expect(screen.queryByRole("dialog")).toBe(null);
        expect(api.actPickup).not.toHaveBeenCalled();

        fireEvent.click(screen.getByRole("button", { name: "Expire" }));
        await act(async () => {
            fireEvent.click(
                within(screen.getByRole("dialog")).getByRole("button", {
                    name: "Expire"
                })
            );
        });
        expect(api.actPickup).toHaveBeenCalledWith(7, "expire", {});
        expect(
            container.querySelector(".content-header .status")?.textContent
        ).toBe("Expired");
    });

    test("test_cancel", async () => {
        await renderShow();
        fireEvent.click(screen.getByRole("button", { name: "Cancel pickup" }));
        const dialog = screen.getByRole("dialog", {
            name: "Cancel this pickup?"
        });
        expect(dialog.textContent).toContain(
            "The order is canceled and flagged to be refunded by hand"
        );
        await act(async () => {
            fireEvent.click(
                within(dialog).getByRole("button", { name: "Cancel pickup" })
            );
        });
        expect(api.actPickup).toHaveBeenCalledWith(7, "cancel", {});
        expect(screen.queryByRole("dialog")).toBe(null);
    });

    test("test_print", async () => {
        // the tag is printed again by the printer of the packing store,
        // the pickup being reloaded with the time of the printing
        api.getPickup = vi
            .fn()
            .mockResolvedValueOnce(mockPickup({ print_date: NOW - 3600 }))
            .mockResolvedValue(mockPickup({ print_date: NOW }));
        const { container } = await renderShow();
        expect(section(container, "Label")).toBe(
            "Printed 15 Dec, 13:00Print againPDF"
        );
        expect(
            screen.getByRole("link", { name: "PDF" }).getAttribute("href")
        ).toBe("/api/pickups/tags.pdf?ids=7");
        await act(async () => {
            fireEvent.click(
                screen.getByRole("button", { name: "Print again" })
            );
        });
        expect(api.printTags).toHaveBeenCalledWith([7]);
        expect(section(container, "Label")).toBe(
            "Printed 15 Dec, 14:00Print againPDF"
        );

        // a reload that fails keeps the pickup as it was
        api.getPickup = vi.fn().mockRejectedValue(new Error("Offline"));
        await act(async () => {
            fireEvent.click(
                screen.getByRole("button", { name: "Print again" })
            );
        });
        expect(section(container, "Label")).toBe(
            "Printed 15 Dec, 14:00Print againPDF"
        );
    });

    test("test_print_none", async () => {
        // the shops with no label printer print the tag from the PDF
        api.getPickup = vi
            .fn()
            .mockResolvedValue(mockPickup({ printer: false, phone: null }));
        const { container } = await renderShow();
        expect(section(container, "Label")).toBe(
            "Not printed yetNo label printer for this shopPDF"
        );
        expect(section(container, "Contact")).toBe("Ana Silvaana@example.com");
    });

    test("test_stale", async () => {
        // the pickup of a fetch that is not the last one is ignored, as
        // another pickup was opened in the meantime
        let resolve: (value: unknown) => void = () => {};
        api.getPickup = vi
            .fn()
            .mockReturnValueOnce(new Promise((r) => (resolve = r)))
            .mockResolvedValue(mockPickup({ id: 8 }));
        await renderShow("/pickups/7");
        await act(async () => {
            navigate("/pickups/8");
        });
        await act(async () => {
            resolve(mockPickup({ id: 7, status: "ready", stage: "ready" }));
        });
        expect(pathname).toBe("/pickups/8");
        expect(api.getPickup).toHaveBeenLastCalledWith("8");
        expect(screen.queryByText("Hand over to Ana Silva")).toBe(null);
        expect(screen.getByText("Dispatch from Sul")).toBeTruthy();

        // and so is the failure of a fetch that is not the last one
        let reject: (reason: unknown) => void = () => {};
        api.getPickup = vi
            .fn()
            .mockReturnValueOnce(new Promise((_, r) => (reject = r)))
            .mockResolvedValue(mockPickup({ id: 7 }));
        await act(async () => {
            navigate("/pickups/9");
        });
        await act(async () => {
            navigate("/pickups/7");
        });
        await act(async () => {
            reject(new Error("Not found"));
        });
        expect(screen.queryByText("Not found")).toBe(null);
    });

    test("test_visit", async () => {
        // nothing of a pickup reaches the one opened after it, neither an
        // open confirmation nor the action that is still running, whose
        // parcel still has its tag printed
        api.getPickup = vi
            .fn()
            .mockImplementation(async (id) =>
                mockPickup({ id: parseInt(id, 10) })
            );
        let resolve: (value: unknown) => void = () => {};
        api.actPickup = vi
            .fn()
            .mockReturnValueOnce(new Promise((r) => (resolve = r)));
        await renderShow("/pickups/7");
        await act(async () => {
            fireEvent.click(
                screen.getByRole("button", { name: "Dispatch and print" })
            );
        });
        await act(async () => {
            navigate("/pickups/8");
        });
        fireEvent.click(screen.getByRole("button", { name: "Cancel pickup" }));
        expect(screen.getByRole("dialog")).toBeTruthy();
        await act(async () => {
            resolve(mockPickup({ status: "in_transit", stage: "in_transit" }));
        });
        expect(api.printTags).toHaveBeenCalledWith([7]);
        expect(screen.getByText("Dispatch from Sul")).toBeTruthy();
        expect(screen.queryByRole("status")).toBe(null);
        await act(async () => {
            navigate(-1);
        });
        expect(pathname).toBe("/pickups/7");
        expect(screen.getByText("Dispatch from Sul")).toBeTruthy();
        expect(screen.queryByRole("dialog")).toBe(null);
        expect(api.actPickup).toHaveBeenCalledTimes(1);
    });

    test("test_visit_same", async () => {
        // the scan of the pickup that is open (e.g. its parcel received at
        // the store) retrieves it again, as it ends up
        api.getPickup = vi
            .fn()
            .mockResolvedValueOnce(
                mockPickup({ status: "in_transit", stage: "in_transit" })
            )
            .mockResolvedValue(
                mockPickup({ status: "at_store", stage: "to_prepare" })
            );
        await renderShow("/pickups/7");
        expect(screen.getByText("Receive at Norte")).toBeTruthy();
        await act(async () => {
            navigate("/pickups/7", { state: { scan: "received" } });
        });
        expect(screen.getByText("Prepare the pickup")).toBeTruthy();
        expect(screen.getByRole("status").textContent).toBe(
            "Parcel received, scanned at the store"
        );
    });
});
