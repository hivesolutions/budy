import React from "react";
import { afterEach, describe, expect, test } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";

import { Timeline } from "../../../components/molecules";

describe("TimelineTest", () => {
    afterEach(() => {
        cleanup();
    });

    test("test_render", () => {
        const { container } = render(
            <Timeline
                events={[
                    {
                        time: "24 Nov, 23:29",
                        title: "Imported into Omni",
                        detail: "Sale FS 2026/1043",
                        variant: "info"
                    },
                    { time: "24 Nov, 21:02", title: "Order placed" }
                ]}
            />
        );
        const steps = container.querySelectorAll(".timeline-step");
        expect(container.firstElementChild?.tagName).toBe("OL");
        expect(steps.length).toBe(2);
        expect(steps[0].textContent).toBe(
            "24 Nov, 23:29Imported into OmniSale FS 2026/1043"
        );
        expect(steps[0].querySelector(".timeline-dot")?.className).toBe(
            "timeline-dot timeline-dot-info"
        );

        // an event without a variant or a detail is a default one
        expect(steps[1].querySelector(".timeline-dot")?.className).toBe(
            "timeline-dot timeline-dot-default"
        );
        expect(steps[1].querySelector(".timeline-detail")).toBe(null);
        expect(
            steps[1].querySelector(".timeline-dot")?.getAttribute("aria-hidden")
        ).toBe("true");
    });

    test("test_render_empty", () => {
        render(<Timeline events={[]} />);
        expect(screen.getByText("Nothing happened yet").className).toBe(
            "timeline-empty"
        );
        cleanup();

        render(<Timeline events={[]} emptyMessage="No events" />);
        expect(screen.getByText("No events")).toBeTruthy();
    });
});
