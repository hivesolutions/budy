import React from "react";
import { afterEach, describe, expect, test } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";

import { Logo } from "../../../components/atoms";

describe("LogoTest", () => {
    afterEach(() => {
        cleanup();
    });

    test("test_render", () => {
        render(<Logo />);
        const logo = screen.getByRole("img", { name: "Budy" });
        expect(logo.getAttribute("class")).toBe("logo");
        expect(logo.textContent).toBe("budy");
        expect(logo.style.fontSize).toBe("20px");
        expect(logo.querySelector(".logo-dot")).toBeTruthy();
    });

    test("test_render_height", () => {
        render(<Logo height={48} style={["login-logo"]} />);
        const logo = screen.getByRole("img", { name: "Budy" });
        expect(logo.getAttribute("class")).toBe("logo login-logo");
        expect(logo.style.fontSize).toBe("48px");
    });

    test("test_render_decorative", () => {
        // without a label the logo is decorative, hidden from the
        // assistive technologies (e.g. next to the name of the store)
        const { container } = render(<Logo label="" />);
        expect(screen.queryByRole("img")).toBe(null);
        const logo = container.querySelector(".logo") as HTMLElement;
        expect(logo.getAttribute("aria-hidden")).toBe("true");
    });
});
