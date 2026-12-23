import React from "react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";

import { TopBar } from "../../../components/molecules";

describe("TopBarTest", () => {
    const renderBar = (
        path: string,
        onToggleSidebar?: () => void,
        onRefresh?: () => void
    ) =>
        render(
            <MemoryRouter initialEntries={[path]}>
                <TopBar
                    onToggleSidebar={onToggleSidebar}
                    onRefresh={onRefresh}
                />
            </MemoryRouter>
        );

    afterEach(() => {
        cleanup();
    });

    test("test_render", () => {
        renderBar("/orders/12");
        const breadcrumb = screen.getByRole("navigation", {
            name: "Breadcrumb"
        });
        expect(breadcrumb.textContent).toBe("StoreOrders12");

        // the group has no page of its own, so it's not a link
        const group = screen.getByText("Store");
        expect(group.tagName).toBe("SPAN");
        expect(group.className).toBe("top-bar-breadcrumb-root");
        const link = screen.getByRole("link", { name: "Orders" });
        expect(link.getAttribute("href")).toBe("/orders");
        const current = screen.getByText("12");
        expect(current.getAttribute("aria-current")).toBe("page");
        expect(current.tagName).toBe("SPAN");
        expect(breadcrumb.querySelectorAll("ion-icon").length).toBe(2);
    });

    test("test_render_section", () => {
        renderBar("/orders");
        expect(screen.queryByRole("link")).toBe(null);
        expect(screen.getByText("Orders").getAttribute("aria-current")).toBe(
            "page"
        );
    });

    test("test_render_home", () => {
        renderBar("/");
        const breadcrumb = screen.getByRole("navigation", {
            name: "Breadcrumb"
        });
        expect(breadcrumb.textContent).toBe("Home");
        expect(breadcrumb.querySelectorAll("ion-icon").length).toBe(0);
    });

    test("test_toggle", () => {
        const onToggleSidebar = vi.fn();
        renderBar("/", onToggleSidebar);
        fireEvent.click(screen.getByRole("button", { name: "Toggle menu" }));
        expect(onToggleSidebar).toHaveBeenCalledTimes(1);
    });

    test("test_toggle_missing", () => {
        renderBar("/");
        expect(screen.queryByRole("button", { name: "Toggle menu" })).toBe(
            null
        );
    });

    test("test_refresh", () => {
        const onRefresh = vi.fn();
        renderBar("/", undefined, onRefresh);
        const button = screen.getByRole("button", { name: "Refresh" });
        expect(button.getAttribute("type")).toBe("button");
        expect(button.parentElement?.className).toBe("top-bar-actions");
        fireEvent.click(button);
        expect(onRefresh).toHaveBeenCalledTimes(1);
    });

    test("test_refresh_missing", () => {
        renderBar("/");
        expect(screen.queryByRole("button", { name: "Refresh" })).toBe(null);
    });
});
