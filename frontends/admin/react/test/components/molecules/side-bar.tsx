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
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { homeOutline, receiptOutline } from "ionicons/icons";

import { BudyAPI } from "../../../api/budy";
import { APIContext, DataContext } from "../../../contexts";
import { SideBar } from "../../../components/molecules";

let location = "";

const MockLocation: FC = () => {
    location = useLocation().pathname;
    return null;
};

describe("SideBarTest", () => {
    let api: BudyAPI;

    const renderBar = async (
        path: string,
        options: {
            open?: boolean;
            onClose?: () => void;
            username?: string | null;
        } = {}
    ) => {
        const result = render(
            <APIContext.Provider value={api}>
                <DataContext.Provider
                    value={{
                        username:
                            options.username === undefined
                                ? "admin"
                                : options.username,
                        setUsername: () => {}
                    }}
                >
                    <MemoryRouter initialEntries={[path]}>
                        <SideBar
                            open={options.open}
                            onClose={options.onClose}
                        />
                        <Routes>
                            <Route path="*" element={<MockLocation />} />
                        </Routes>
                    </MemoryRouter>
                </DataContext.Provider>
            </APIContext.Provider>
        );
        await act(async () => {});
        return result;
    };

    beforeEach(() => {
        location = "";
        api = {
            baseUrl: "",
            ping: vi.fn().mockResolvedValue({ time: 1 }),
            countOrders: vi
                .fn()
                .mockImplementation(async (options) =>
                    options.filters.includes("status:equals:paid") ? 3 : 2
                ),
            countPickups: vi.fn().mockResolvedValue({ active: 4 }),
            logout: vi.fn().mockResolvedValue(undefined)
        } as unknown as BudyAPI;
    });

    afterEach(() => {
        cleanup();
        localStorage.clear();
    });

    test("test_render", async () => {
        await renderBar("/orders/12");
        const nav = screen.getByRole("navigation", { name: "Main" });
        expect(nav.className).toBe("side-bar");
        expect(screen.getByRole("img", { name: "Budy" })).toBeTruthy();
        expect(
            screen.getByText(`admin · ${window.location.host}`).className
        ).toBe("side-bar-session");
        expect(
            Array.from(nav.querySelectorAll(".side-bar-group-label")).map(
                (label) => label.textContent
            )
        ).toEqual(["Store"]);
        expect(
            screen
                .getAllByRole("link")
                .map((link) => [link.textContent, link.getAttribute("href")])
        ).toEqual([
            ["Home", "/"],
            ["Orders5", "/orders"],
            ["Store pickups4", "/pickups"]
        ]);
    });

    test("test_render_active", async () => {
        await renderBar("/orders/12");
        const orders = screen.getByRole("link", { name: /^Orders/ });
        expect(orders.getAttribute("aria-current")).toBe("page");
        expect(orders.className).toBe(
            "link side-bar-link side-bar-link-active"
        );
        expect(orders.querySelector("ion-icon")?.getAttribute("icon")).toBe(
            receiptOutline
        );

        // the home (its path being the start of every path) is not
        // active in the other pages
        const home = screen.getByRole("link", { name: "Home" });
        expect(home.getAttribute("aria-current")).toBe(null);
        expect(home.className).toBe("link side-bar-link");
        expect(home.querySelector("ion-icon")?.getAttribute("icon")).toBe(
            homeOutline
        );
        cleanup();

        await renderBar("/");
        expect(
            screen
                .getByRole("link", { name: "Home" })
                .getAttribute("aria-current")
        ).toBe("page");
        expect(
            screen
                .getByRole("link", { name: /^Orders/ })
                .getAttribute("aria-current")
        ).toBe(null);
    });

    test("test_render_open", async () => {
        await renderBar("/", { open: true });
        expect(screen.getByRole("navigation", { name: "Main" }).className).toBe(
            "side-bar side-bar-open"
        );
    });

    test("test_render_session", async () => {
        // the server is the one of the base URL, when the admin is
        // signed in to another server than the one serving it
        api.baseUrl = "https://budy.example.com:8080/";
        const { container } = await renderBar("/");
        expect(container.querySelector(".side-bar-session")?.textContent).toBe(
            "admin · budy.example.com:8080"
        );
        cleanup();

        // as it is, when it's not a valid URL, without the user name
        // when there's no user signed in
        api.baseUrl = "budy";
        await renderBar("/", { username: null });
        expect(document.querySelector(".side-bar-session")?.textContent).toBe(
            "budy"
        );
    });

    test("test_badges", async () => {
        // the orders to invoice and the ones to ship are counted, as
        // the ones that require the attention of the user
        const { container } = await renderBar("/");
        const badge = container.querySelector(".side-bar-badge");
        expect(badge?.textContent).toBe("5");
        expect(badge?.getAttribute("title")).toBe(
            "5 orders to invoice or ship"
        );
        expect(badge?.parentElement?.getAttribute("href")).toBe("/orders");
        expect(api.countOrders).toHaveBeenCalledWith({
            filters: ["status:equals:paid"]
        });
        expect(api.countOrders).toHaveBeenCalledWith({
            filters: ["status:equals:invoiced", "store:is_null"]
        });
    });

    test("test_badges_pickups", async () => {
        // the store pickups that need action are counted too, the ones
        // of the shop of the account for a shop account
        await renderBar("/");
        const pickups = screen.getByRole("link", { name: /^Store pickups/ });
        const badge = pickups.querySelector(".side-bar-badge");
        expect(badge?.textContent).toBe("4");
        expect(badge?.getAttribute("title")).toBe(
            "4 store pickups that need action"
        );
        expect(api.countPickups).toHaveBeenCalledWith();
        cleanup();

        // a count that can't be retrieved hides its badge only
        api.countPickups = vi.fn().mockRejectedValue(new Error("Forbidden"));
        await renderBar("/");
        expect(
            screen.getByRole("link", { name: "Store pickups" })
        ).toBeTruthy();
        expect(screen.getByRole("link", { name: /^Orders/ }).textContent).toBe(
            "Orders5"
        );
    });

    test("test_badges_idle", async () => {
        // without orders to handle there's no badge, as there's nothing
        // that requires the attention of the user
        api.countOrders = vi.fn().mockResolvedValue(0);
        api.countPickups = vi.fn().mockResolvedValue({ active: 0 });
        const { container } = await renderBar("/");
        expect(container.querySelector(".side-bar-badge")).toBe(null);
    });

    test("test_badges_error", async () => {
        // a count that can't be retrieved hides the badge, instead of
        // showing a partial count of the orders
        api.countOrders = vi
            .fn()
            .mockResolvedValueOnce(3)
            .mockRejectedValueOnce(new Error("Forbidden"));
        await renderBar("/");
        const orders = screen.getByRole("link", { name: "Orders" });
        expect(orders.querySelector(".side-bar-badge")).toBe(null);
    });

    test("test_click", async () => {
        const onClose = vi.fn();
        await renderBar("/", { onClose: onClose });
        await act(async () => {
            fireEvent.click(screen.getByRole("link", { name: /^Orders/ }));
        });
        expect(onClose).toHaveBeenCalledTimes(1);
        expect(location).toBe("/orders");
    });

    test("test_click_refresh", async () => {
        // every navigation refreshes the status and the counts, so
        // that they follow the ones of the shown page
        await renderBar("/");
        expect(api.countOrders).toHaveBeenCalledTimes(2);
        api.countOrders = vi.fn().mockResolvedValue(0);
        api.countPickups = vi.fn().mockResolvedValue({ active: 0 });
        await act(async () => {
            fireEvent.click(screen.getByRole("link", { name: /^Orders/ }));
        });
        expect(api.countOrders).toHaveBeenCalledTimes(2);
        expect(api.ping).toHaveBeenCalledTimes(2);
        expect(document.querySelector(".side-bar-badge")).toBe(null);
    });

    test("test_click_stale", async () => {
        // the status of a navigation that is gone is ignored once it's
        // retrieved, instead of replacing the one of the current one
        let resolve: (value: unknown) => void = () => {};
        api.ping = vi
            .fn()
            .mockReturnValueOnce(new Promise((r) => (resolve = r)))
            .mockResolvedValue({ time: 1 });
        await renderBar("/");
        expect(screen.getByText("Connecting")).toBeTruthy();
        api.countOrders = vi.fn().mockResolvedValue(0);
        api.countPickups = vi.fn().mockResolvedValue({ active: 0 });
        await act(async () => {
            fireEvent.click(screen.getByRole("link", { name: /^Orders/ }));
        });
        expect(screen.getByText("API healthy")).toBeTruthy();
        expect(document.querySelector(".side-bar-badge")).toBe(null);

        await act(async () => {
            resolve(null);
        });
        expect(screen.getByText("API healthy")).toBeTruthy();
        expect(document.querySelector(".side-bar-badge")).toBe(null);
    });

    test("test_status", async () => {
        const { container } = await renderBar("/");
        expect(screen.getByText("API healthy")).toBeTruthy();
        expect(container.querySelector(".side-bar-status-dot")?.className).toBe(
            "side-bar-status-dot side-bar-status-healthy"
        );
    });

    test("test_status_loading", () => {
        api.ping = vi.fn().mockReturnValue(new Promise(() => {}));
        const { container } = render(
            <APIContext.Provider value={api}>
                <MemoryRouter>
                    <SideBar />
                </MemoryRouter>
            </APIContext.Provider>
        );
        expect(screen.getByText("Connecting")).toBeTruthy();
        expect(container.querySelector(".side-bar-status-dot")?.className).toBe(
            "side-bar-status-dot side-bar-status-loading"
        );
        expect(container.querySelector(".side-bar-badge")).toBe(null);
    });

    test("test_status_unreachable", async () => {
        api.ping = vi.fn().mockRejectedValue(new Error("Offline"));
        api.countOrders = vi.fn().mockRejectedValue(new Error("Offline"));
        api.countPickups = vi.fn().mockRejectedValue(new Error("Offline"));
        const { container } = await renderBar("/");
        expect(screen.getByText("API unreachable")).toBeTruthy();
        expect(container.querySelector(".side-bar-badge")).toBe(null);
        expect(container.querySelector(".side-bar-status-dot")?.className).toBe(
            "side-bar-status-dot side-bar-status-unreachable"
        );
    });

    test("test_status_session", async () => {
        // an expired session (whose counts are refused) is not shown as
        // an unreachable server, as the health is the one of the ping
        api.countOrders = vi.fn().mockRejectedValue(new Error("Forbidden"));
        api.countPickups = vi.fn().mockRejectedValue(new Error("Forbidden"));
        const { container } = await renderBar("/");
        expect(screen.getByText("API healthy")).toBeTruthy();
        expect(container.querySelector(".side-bar-badge")).toBe(null);
    });

    test("test_logout", async () => {
        const { container } = await renderBar("/orders");
        expect(screen.getByText("admin").className).toBe("side-bar-user-name");
        const avatar = container.querySelector(".side-bar-avatar");
        expect(avatar?.textContent).toBe("AD");
        expect(avatar?.getAttribute("aria-hidden")).toBe("true");

        // the log out is confirmed first, so that it's not done by mistake
        fireEvent.click(screen.getByRole("button", { name: "Log out" }));
        const dialog = screen.getByRole("dialog", {
            name: "Log out of Budy?"
        });
        expect(dialog.textContent).toContain("You're signed in as admin.");
        expect(api.logout).not.toHaveBeenCalled();
        await act(async () => {
            fireEvent.click(
                within(dialog).getByRole("button", { name: "Log out" })
            );
        });
        expect(api.logout).toHaveBeenCalledTimes(1);
        expect(location).toBe("/login");
    });

    test("test_logout_cancel", async () => {
        await renderBar("/orders");
        fireEvent.click(screen.getByRole("button", { name: "Log out" }));
        fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
        expect(screen.queryByRole("dialog")).toBe(null);

        // as is the escape key, both keeping the user signed in
        fireEvent.click(screen.getByRole("button", { name: "Log out" }));
        fireEvent.keyDown(document, { key: "Escape" });
        expect(screen.queryByRole("dialog")).toBe(null);
        expect(api.logout).not.toHaveBeenCalled();
        expect(location).toBe("/orders");
    });

    test("test_logout_missing", async () => {
        const { container } = await renderBar("/", { username: null });
        expect(screen.queryByRole("button", { name: "Log out" })).toBe(null);
        expect(container.querySelector(".side-bar-avatar")).toBe(null);
    });
});
