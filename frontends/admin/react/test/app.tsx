import React from "react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import {
    act,
    cleanup,
    fireEvent,
    render,
    screen
} from "@testing-library/react";

import { App } from "../app";

const NOW = Date.now() / 1000;

const ROUTES: Record<string, unknown> = {
    "/api/admin/models/order": [
        {
            id: 2,
            reference: "BD-000002",
            status: "paid",
            paid: true,
            created: NOW - 60,
            total: 10
        }
    ],
    "/api/admin/models/store": [],
    "/api/orders/count": { count: 1 },
    "/api/pickups": { total: 0, pickups: [] },
    "/api/pickups/count": {
        to_source: 0,
        to_dispatch: 0,
        in_transit: 0,
        to_prepare: 0,
        ready: 1,
        collected: 0,
        closed: 0,
        active: 1,
        overdue: 0,
        all: 1,
        shop: null
    },
    "/api/pickups/7": {
        id: 7,
        status: "ready",
        stage: "ready",
        overdue: false,
        order: { id: 2, reference: "BD-000002", status: "paid", total: 10 },
        store: { id: 1, name: "Norte" },
        source: null,
        created: NOW - 60,
        notifications: [],
        messages: [],
        items: [],
        events: [],
        printer: false,
        time: NOW
    },
    "/api/admin/ping": { time: NOW }
};

describe("AppTest", () => {
    let fetch: ReturnType<typeof vi.fn>;

    const renderApp = async (path = "/") => {
        window.history.pushState({}, "", path);
        const result = render(<App />);
        await act(async () => {});
        return result;
    };

    const calls = (path: string) =>
        fetch.mock.calls.filter(
            ([url]) => new URL(url, "http://localhost").pathname === path
        ).length;

    beforeEach(() => {
        localStorage.setItem("sessionId", "sid");
        localStorage.setItem("username", "admin");
        fetch = vi.fn(async (url: string) => {
            const path = new URL(url, "http://localhost").pathname;
            if (path in ROUTES) {
                return new Response(JSON.stringify(ROUTES[path]), {
                    status: 200
                });
            }
            return new Response("Not found", { status: 404 });
        });
        vi.stubGlobal("fetch", fetch);
    });

    afterEach(() => {
        cleanup();
        localStorage.clear();
        vi.unstubAllGlobals();
    });

    test("test_render", async () => {
        const { container } = await renderApp();
        expect(screen.getByRole("navigation", { name: "Main" })).toBeTruthy();
        expect(
            screen.getByRole("navigation", { name: "Breadcrumb" }).textContent
        ).toBe("Home");
        expect(screen.getByRole("heading", { name: "Home" })).toBeTruthy();
        expect(container.querySelector(".layout-body .content")).toBeTruthy();
        expect(container.querySelector(".layout-overlay")).toBe(null);

        // the session is sent with the requests of the pages
        const [, options] = fetch.mock.calls[0];
        expect(options.headers["X-Session-Id"]).toBe("sid");
    });

    test("test_render_orders", async () => {
        await renderApp("/orders/2");
        expect(
            screen.getByRole("navigation", { name: "Breadcrumb" }).textContent
        ).toBe("StoreOrders2");
        expect(screen.getByRole("heading", { name: "BD-000002" })).toBeTruthy();
    });

    test("test_render_pickups", async () => {
        await renderApp("/pickups");
        expect(
            screen.getByRole("navigation", { name: "Breadcrumb" }).textContent
        ).toBe("StoreStore pickups");
        expect(
            screen.getByRole("heading", { name: "Store pickups" })
        ).toBeTruthy();
        cleanup();

        await renderApp("/pickups/7");
        expect(
            screen.getByRole("navigation", { name: "Breadcrumb" }).textContent
        ).toBe("StoreStore pickups7");
        expect(screen.getByRole("heading", { name: "BD-000002" })).toBeTruthy();
        expect(calls("/api/pickups/7")).toBe(1);
    });

    test("test_render_login", async () => {
        // without a session the pages redirect to the login
        localStorage.clear();
        await renderApp("/orders");
        expect(window.location.pathname).toBe("/login");
        expect(screen.getByRole("button", { name: "Sign in" })).toBeTruthy();
        expect(screen.queryByRole("navigation", { name: "Main" })).toBe(null);
    });

    test("test_render_expired", async () => {
        // a session that is no longer valid (e.g. as it expired) sends
        // the user back to the login, once a request finds it refused
        fetch.mockImplementation(async (url: string) => {
            const path = new URL(url, "http://localhost").pathname;
            if (path === "/api/admin/ping") {
                return new Response(JSON.stringify({ time: NOW }), {
                    status: 200
                });
            }
            return new Response(
                JSON.stringify({ message: "User not authenticated" }),
                { status: 403 }
            );
        });
        await renderApp("/orders");
        expect(calls("/api/admin/accounts/me")).toBeGreaterThan(0);
        expect(window.location.pathname).toBe("/login");
        expect(localStorage.getItem("sessionId")).toBe(null);
        expect(screen.getByRole("button", { name: "Sign in" })).toBeTruthy();
    });

    test("test_render_unknown", async () => {
        await renderApp("/unknown");
        expect(window.location.pathname).toBe("/");
        expect(screen.getByRole("heading", { name: "Home" })).toBeTruthy();
    });

    test("test_render_base", async () => {
        // the admin is served under its own path by budy
        await renderApp("/admin-ui/orders");
        expect(screen.getByRole("heading", { name: "Orders" })).toBeTruthy();
        expect(
            screen.getByRole("link", { name: "Home" }).getAttribute("href")
        ).toBe("/admin-ui");
    });

    test("test_toggle", async () => {
        const { container } = await renderApp();
        const nav = screen.getByRole("navigation", { name: "Main" });
        fireEvent.click(screen.getByRole("button", { name: "Toggle menu" }));
        expect(nav.className).toBe("side-bar side-bar-open");

        // the overlay closes the side bar, as does the navigation
        fireEvent.click(container.querySelector(".layout-overlay")!);
        expect(nav.className).toBe("side-bar");
        expect(container.querySelector(".layout-overlay")).toBe(null);

        fireEvent.click(screen.getByRole("button", { name: "Toggle menu" }));
        await act(async () => {
            fireEvent.click(screen.getByRole("link", { name: /^Orders/ }));
        });
        expect(screen.getByRole("navigation", { name: "Main" }).className).toBe(
            "side-bar"
        );
        expect(window.location.pathname).toBe("/orders");
    });

    test("test_refresh", async () => {
        await renderApp("/orders?tab=invoice");
        expect(calls("/api/admin/models/order")).toBe(1);
        expect(calls("/api/admin/ping")).toBe(1);
        await act(async () => {
            fireEvent.click(screen.getByRole("button", { name: "Refresh" }));
        });

        // both the page and the side bar fetch their data again, the
        // filters of the page being kept on the way
        expect(calls("/api/admin/models/order")).toBe(2);
        expect(calls("/api/admin/ping")).toBe(2);
        expect(window.location.search).toBe("?tab=invoice");
        expect(
            screen
                .getByRole("button", { name: "To invoice1" })
                .getAttribute("aria-pressed")
        ).toBe("true");
        expect(document.querySelectorAll("tbody tr").length).toBe(1);
    });
});
