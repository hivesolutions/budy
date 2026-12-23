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
import { eyeOffOutline, eyeOutline } from "ionicons/icons";

import { BudyAPI } from "../../../../api/budy";
import { APIContext, DataContext } from "../../../../contexts";
import { Login } from "../../../../components/templates/login/login";

let location = "";

const MockLocation: FC = () => {
    location = useLocation().pathname;
    return null;
};

describe("LoginTest", () => {
    let api: BudyAPI;
    let setUsername: (username: string | null) => void;

    const renderLogin = async () => {
        const result = render(
            <APIContext.Provider value={api}>
                <DataContext.Provider
                    value={{ username: null, setUsername: setUsername }}
                >
                    <MemoryRouter initialEntries={["/login"]}>
                        <Login />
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

    const submit = async (username: string, password: string) => {
        fireEvent.change(screen.getByLabelText("Username"), {
            target: { value: username }
        });
        fireEvent.change(screen.getByLabelText("Password"), {
            target: { value: password }
        });
        await act(async () => {
            fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
        });
    };

    const status = (container: HTMLElement) => [
        container.querySelector(".login-status-label")?.textContent,
        container.querySelector(".login-status-dot")?.className
    ];

    beforeEach(() => {
        location = "";
        setUsername = vi.fn();
        api = {
            baseUrl: "",
            login: vi.fn().mockResolvedValue({
                session_id: "sid",
                username: "admin"
            }),
            ping: vi.fn().mockResolvedValue({ time: 1 })
        } as unknown as BudyAPI;
    });

    afterEach(() => {
        cleanup();
        localStorage.clear();
    });

    test("test_render", async () => {
        const { container } = await renderLogin();
        const heading = screen.getByRole("heading", { name: "Budy" });
        expect(heading.className).toBe("login-brand");
        expect(heading.tagName).toBe("H1");

        // the logo is drawn large, in the dark panel of the brand
        const logo = heading.querySelector(".logo") as HTMLElement;
        expect(logo.style.fontSize).toBe("48px");
        expect(heading.closest("section")?.className).toBe("login-hero");
        expect(screen.getByRole("heading", { name: "Sign in" }).tagName).toBe(
            "H2"
        );
        expect(screen.getByLabelText("Password").getAttribute("type")).toBe(
            "password"
        );
        expect(document.activeElement).toBe(screen.getByLabelText("Username"));
        expect(container.querySelector(".error-box")).toBe(null);

        // the server is the one serving the page, as no other server
        // can be signed in to (its requests would be refused by the
        // browser), so that no field for its address is shown
        expect(screen.queryByRole("button", { name: /^Server/ })).toBe(null);
        expect(screen.queryByLabelText("Server address")).toBe(null);
        expect(status(container)).toEqual([
            "API healthy",
            "login-status-dot login-status-healthy"
        ]);
        expect(
            container.querySelector(".login-status-server")?.textContent
        ).toBe(window.location.host);
    });

    test("test_health", async () => {
        // the health is unknown until the server answers its ping
        api.ping = vi.fn().mockReturnValue(new Promise(() => {}));
        const { container } = await renderLogin();
        expect(status(container)).toEqual([
            "Connecting",
            "login-status-dot login-status-loading"
        ]);
    });

    test("test_health_unreachable", async () => {
        api.ping = vi.fn().mockRejectedValue(new Error("Offline"));
        const { container } = await renderLogin();
        expect(status(container)).toEqual([
            "API unreachable",
            "login-status-dot login-status-unreachable"
        ]);
    });

    test("test_login", async () => {
        await renderLogin();
        await submit("admin", "secret");
        expect(api.login).toHaveBeenCalledWith("admin", "secret");
        expect(localStorage.getItem("sessionId")).toBe("sid");
        expect(localStorage.getItem("username")).toBe("admin");
        expect(setUsername).toHaveBeenCalledWith("admin");
        expect(location).toBe("/");

        // the address of a server is never set, as it's the one serving
        // the page, nor is the health of the server checked once more
        expect(localStorage.getItem("baseUrl")).toBe(null);
        expect(api.ping).toHaveBeenCalledTimes(1);
    });

    test("test_login_error", async () => {
        api.login = vi.fn().mockRejectedValue(new Error("Invalid credentials"));
        const { container } = await renderLogin();
        await submit("admin", "wrong");
        expect(container.querySelector(".error-box")?.textContent).toBe(
            "Invalid credentials"
        );
        expect(localStorage.getItem("sessionId")).toBe(null);
        expect(setUsername).not.toHaveBeenCalled();
        expect(location).toBe("/login");

        // the button is enabled again, for another attempt
        expect(
            (
                screen.getByRole("button", {
                    name: "Sign in"
                }) as HTMLButtonElement
            ).disabled
        ).toBe(false);
    });

    test("test_login_unknown_error", async () => {
        // an error that is not an instance of Error has no message
        // that can be shown, so a generic one is shown instead
        api.login = vi.fn().mockRejectedValue("failure");
        await renderLogin();
        await submit("admin", "wrong");
        expect(screen.getByText("Login failed")).toBeTruthy();
    });

    test("test_login_pending", async () => {
        let resolve: (value: unknown) => void = () => {};
        api.login = vi.fn().mockReturnValue(new Promise((r) => (resolve = r)));
        await renderLogin();
        fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
        const button = screen.getByRole("button", {
            name: "Loading..."
        }) as HTMLButtonElement;
        expect(button.disabled).toBe(true);
        await act(async () => {
            resolve({ session_id: "sid", username: "admin" });
        });
        expect(location).toBe("/");
    });

    test("test_password", async () => {
        await renderLogin();
        const input = screen.getByLabelText("Password");
        const toggle = screen.getByRole("button", { name: "Show password" });
        expect(toggle.getAttribute("type")).toBe("button");
        expect(toggle.querySelector("ion-icon")?.getAttribute("icon")).toBe(
            eyeOutline
        );

        // the password is shown (and hidden again) without submitting, the
        // label of the toggle giving its state, so that it's not a pressed
        // toggle (that would be announced as "Hide password, pressed")
        fireEvent.click(toggle);
        expect(input.getAttribute("type")).toBe("text");
        expect(toggle.getAttribute("aria-label")).toBe("Hide password");
        expect(toggle.getAttribute("aria-pressed")).toBe(null);
        expect(toggle.querySelector("ion-icon")?.getAttribute("icon")).toBe(
            eyeOffOutline
        );
        fireEvent.click(toggle);
        expect(input.getAttribute("type")).toBe("password");
        expect(toggle.getAttribute("aria-label")).toBe("Show password");
        expect(toggle.getAttribute("aria-pressed")).toBe(null);
        expect(api.login).not.toHaveBeenCalled();
    });
});
