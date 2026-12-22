import { describe, expect, test } from "vitest";

import { getBreadcrumbs } from "../../utils";

describe("NavigationTest", () => {
    test("test_get_breadcrumbs", () => {
        expect(getBreadcrumbs("/")).toEqual([{ label: "Home", path: "/" }]);
        expect(getBreadcrumbs("/orders")).toEqual([
            { label: "Store", path: null },
            { label: "Orders", path: "/orders" }
        ]);
        expect(getBreadcrumbs("/orders/12/")).toEqual([
            { label: "Store", path: null },
            { label: "Orders", path: "/orders" },
            { label: "12", path: "/orders/12" }
        ]);
        expect(getBreadcrumbs("/orders/BD%20000012")).toEqual([
            { label: "Store", path: null },
            { label: "Orders", path: "/orders" },
            { label: "BD 000012", path: "/orders/BD%20000012" }
        ]);
        expect(getBreadcrumbs("/pickups/7")).toEqual([
            { label: "Store", path: null },
            { label: "Store pickups", path: "/pickups" },
            { label: "7", path: "/pickups/7" }
        ]);
    });

    test("test_get_breadcrumbs_invalid", () => {
        // an invalid encoding is kept as it is, instead of failing
        expect(getBreadcrumbs("/orders/100%")).toEqual([
            { label: "Store", path: null },
            { label: "Orders", path: "/orders" },
            { label: "100%", path: "/orders/100%" }
        ]);
    });

    test("test_get_breadcrumbs_unknown", () => {
        expect(getBreadcrumbs("/unknown")).toEqual([
            { label: "Home", path: "/" }
        ]);
        expect(getBreadcrumbs("")).toEqual([{ label: "Home", path: "/" }]);

        // the names of the properties of the objects are not sections
        // (e.g., "constructor"), as they'd be taken as their labels
        expect(getBreadcrumbs("/constructor")).toEqual([
            { label: "Home", path: "/" }
        ]);
        expect(getBreadcrumbs("/toString/value")).toEqual([
            { label: "Home", path: "/" }
        ]);
    });
});
