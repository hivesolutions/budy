import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";

import { BudyAPI } from "../../api/budy";

describe("BudyAPITest", () => {
    let api: BudyAPI;
    let fetch: ReturnType<typeof vi.fn>;

    beforeEach(() => {
        api = new BudyAPI({
            baseUrl: "https://budy.example.com",
            sessionId: "sid"
        });
        fetch = vi
            .fn()
            .mockResolvedValue(
                new Response(JSON.stringify([]), { status: 200 })
            );
        vi.stubGlobal("fetch", fetch);
    });

    afterEach(() => {
        vi.unstubAllGlobals();
    });

    test("test_login", async () => {
        api = new BudyAPI({ baseUrl: "https://budy.example.com" });
        fetch.mockResolvedValue(
            new Response(
                JSON.stringify({
                    sid: "sid",
                    session_id: "sid",
                    username: "admin",
                    tokens: ["admin"]
                }),
                { status: 200 }
            )
        );
        expect((await api.login("admin", "secret")).username).toBe("admin");
        expect(api.sessionId).toBe("sid");
        expect(api.username).toBe("admin");
        const [url, options] = fetch.mock.calls[0];
        expect(url).toBe("https://budy.example.com/api/admin/login");
        expect(options.method).toBe("POST");
        expect(options.headers["X-Session-Id"]).toBe(undefined);
        expect((options.body as URLSearchParams).get("username")).toBe("admin");
        expect((options.body as URLSearchParams).get("password")).toBe(
            "secret"
        );
    });

    test("test_login_error", async () => {
        // the message of the error of appier is shown, instead of its
        // complete JSON object, as the reason of the failed login
        api = new BudyAPI();
        fetch.mockResolvedValue(
            new Response(
                JSON.stringify({
                    result: "error",
                    name: "OperationalError",
                    message: "Invalid or expired password",
                    code: 403
                }),
                { status: 403 }
            )
        );
        await expect(api.login("admin", "wrong")).rejects.toThrow(
            /^Invalid or expired password$/
        );
        expect(api.sessionId).toBe(null);
    });

    test("test_logout", async () => {
        fetch.mockResolvedValue(new Response("true", { status: 200 }));
        await api.logout();
        const [url, options] = fetch.mock.calls[0];
        expect(url).toBe("https://budy.example.com/api/admin/logout");
        expect(options.method).toBe("POST");
        expect(options.headers["X-Session-Id"]).toBe("sid");
        expect(api.sessionId).toBe(null);
        expect(api.username).toBe(null);
    });

    test("test_me", async () => {
        fetch.mockResolvedValue(
            new Response(JSON.stringify({ username: "admin", type: 3 }), {
                status: 200
            })
        );
        expect((await api.me()).username).toBe("admin");
        const [url] = fetch.mock.calls[0];
        expect(url).toBe("https://budy.example.com/api/admin/accounts/me");
    });

    test("test_list_orders", async () => {
        const orders = [{ id: 1, reference: "BD-000001", status: "paid" }];
        fetch.mockResolvedValue(
            new Response(JSON.stringify(orders), { status: 200 })
        );
        expect(await api.listOrders()).toEqual(orders);
        const [url, options] = fetch.mock.calls[0];
        expect(url).toBe(
            "https://budy.example.com/api/admin/models/order?sort=id%3Adescending"
        );
        expect(options.method).toBe(undefined);
        expect(options.headers["X-Session-Id"]).toBe("sid");
    });

    test("test_list_orders_options", async () => {
        // every filter is applied (as a repeated parameter) and the
        // query is searched without considering the case
        await api.listOrders({
            filters: ["status:in:paid;invoiced", "store:not_null"],
            query: "bd-0001",
            skip: 50,
            limit: 50,
            sort: "date:descending"
        });
        const [url] = fetch.mock.calls[0];
        const params = new URL(url).searchParams;
        expect(params.getAll("find_d")).toEqual([
            "status:in:paid;invoiced",
            "store:not_null"
        ]);
        expect(params.get("find_s")).toBe("bd-0001");
        expect(params.get("find_i")).toBe("1");
        expect(params.get("skip")).toBe("50");
        expect(params.get("limit")).toBe("50");
        expect(params.get("sort")).toBe("date:descending");
    });

    test("test_list_orders_field", async () => {
        // the field searched by the query is sent with it, and only
        // with it, as without a query there's nothing to search
        fetch.mockImplementation(
            async () => new Response("[]", { status: 200 })
        );
        await api.listOrders({ query: "ana@example.com", field: "email" });
        let params = new URL(fetch.mock.calls[0][0]).searchParams;
        expect(params.get("find_s")).toBe("ana@example.com");
        expect(params.get("find_n")).toBe("email");

        await api.listOrders({ field: "email" });
        params = new URL(fetch.mock.calls[1][0]).searchParams;
        expect(params.get("find_s")).toBe(null);
        expect(params.get("find_n")).toBe(null);
    });

    test("test_list_orders_error", async () => {
        fetch.mockResolvedValue(new Response("Proxy error", { status: 502 }));
        await expect(api.listOrders()).rejects.toThrow(/^Proxy error$/);
        fetch.mockResolvedValue(new Response("", { status: 500 }));
        await expect(api.listOrders()).rejects.toThrow(
            "Request failed with status 500"
        );
    });

    test("test_count_orders", async () => {
        // the orders are counted with the same filters and search of
        // the lists, as a route of budy rather than of the admin API
        fetch.mockResolvedValue(
            new Response(JSON.stringify({ count: 6 }), { status: 200 })
        );
        expect(
            await api.countOrders({
                filters: ["status:in:invoiced;sent", "store:not_null"],
                query: "BD-0001"
            })
        ).toBe(6);
        const [url, options] = fetch.mock.calls[0];
        const address = new URL(url);
        expect(address.pathname).toBe("/api/orders/count");
        expect(address.searchParams.getAll("find_d")).toEqual([
            "status:in:invoiced;sent",
            "store:not_null"
        ]);
        expect(address.searchParams.get("find_s")).toBe("BD-0001");
        expect(address.searchParams.get("find_i")).toBe("1");
        expect(address.searchParams.get("skip")).toBe(null);
        expect(address.searchParams.get("limit")).toBe(null);
        expect(options.headers["X-Session-Id"]).toBe("sid");

        // the separator of the values of a filter is encoded, so that
        // it's not taken as a separator of the parameters
        expect(url).toContain("status%3Ain%3Ainvoiced%3Bsent");
    });

    test("test_count_orders_all", async () => {
        fetch.mockResolvedValue(
            new Response(JSON.stringify({ count: 36 }), { status: 200 })
        );
        expect(await api.countOrders()).toBe(36);
        const [url] = fetch.mock.calls[0];
        expect(url).toBe("https://budy.example.com/api/orders/count?");
    });

    test("test_count_orders_error", async () => {
        fetch.mockResolvedValue(
            new Response(
                JSON.stringify({
                    result: "error",
                    name: "AppierException",
                    message: "User not authenticated",
                    code: 403
                }),
                { status: 403 }
            )
        );
        await expect(api.countOrders()).rejects.toThrow(
            /^User not authenticated$/
        );
    });

    test("test_get_order", async () => {
        // the order is found by its (numeric) identifier, with its
        // references loaded, from the list of the admin API
        fetch.mockImplementation(
            async () =>
                new Response(
                    JSON.stringify([{ id: 12, reference: "BD-000012" }]),
                    { status: 200 }
                )
        );
        expect((await api.getOrder(12)).reference).toBe("BD-000012");
        expect((await api.getOrder("12")).reference).toBe("BD-000012");
        const [url, options] = fetch.mock.calls[0];
        const address = new URL(url);
        expect(address.pathname).toBe("/api/admin/models/order");
        expect(address.searchParams.getAll("find_d")).toEqual(["id:equals:12"]);
        expect(address.searchParams.get("limit")).toBe("1");
        expect(address.searchParams.get("eager_l")).toBe("1");
        expect(address.searchParams.get("meta")).toBe(null);
        expect(options.headers["X-Session-Id"]).toBe("sid");
    });

    test("test_get_order_missing", async () => {
        await expect(api.getOrder(99)).rejects.toThrow(/^Order not found$/);
    });

    test("test_get_order_invalid", async () => {
        // an identifier that is not a number is not found, without any
        // request, so that it can't change the filters of the request
        await expect(api.getOrder("12&find_d=id:gt:0")).rejects.toThrow(
            /^Order not found$/
        );
        await expect(api.getOrder("6b206be7d943949a6c000005")).rejects.toThrow(
            /^Order not found$/
        );
        await expect(api.getOrder("")).rejects.toThrow(/^Order not found$/);
        expect(fetch).not.toHaveBeenCalled();
    });

    test("test_list_addresses", async () => {
        const addresses = [{ id: 1, first_name: "Ana" }];
        fetch.mockResolvedValue(
            new Response(JSON.stringify(addresses), { status: 200 })
        );
        expect(await api.listAddresses([1, 7])).toEqual(addresses);
        const [url, options] = fetch.mock.calls[0];
        const address = new URL(url);
        expect(address.pathname).toBe("/api/admin/models/address");
        expect(address.searchParams.getAll("find_d")).toEqual(["id:in:1;7"]);
        expect(address.searchParams.get("limit")).toBe("2");
        expect(options.headers["X-Session-Id"]).toBe("sid");
    });

    test("test_list_addresses_empty", async () => {
        // no addresses are requested for no identifiers, as the filter
        // would then be an empty one (matching every address)
        expect(await api.listAddresses([])).toEqual([]);
        expect(fetch).not.toHaveBeenCalled();
    });

    test("test_list_products", async () => {
        const products = [{ id: 1, short_description: "Ring" }];
        fetch.mockImplementation(
            async () => new Response(JSON.stringify(products), { status: 200 })
        );
        expect(
            await api.listProducts({
                filters: ["quantity_hand:lte:2"],
                sort: "quantity_hand:ascending",
                limit: 6
            })
        ).toEqual(products);
        const [url] = fetch.mock.calls[0];
        const address = new URL(url);
        expect(address.pathname).toBe("/api/admin/models/product");
        expect(address.searchParams.getAll("find_d")).toEqual([
            "quantity_hand:lte:2"
        ]);
        expect(address.searchParams.get("sort")).toBe(
            "quantity_hand:ascending"
        );
        expect(address.searchParams.get("limit")).toBe("6");

        await api.listProducts();
        expect(new URL(fetch.mock.calls[1][0]).searchParams.get("sort")).toBe(
            "id:descending"
        );
    });

    test("test_figures", async () => {
        const figures = {
            orders: 2,
            units: 3,
            sales: [{ currency: "EUR", total: 50, orders: 2 }]
        };
        fetch.mockResolvedValue(
            new Response(JSON.stringify(figures), { status: 200 })
        );
        expect(await api.figures(1000.7, 87400.2)).toEqual(figures);
        const [url, options] = fetch.mock.calls[0];
        expect(url).toBe(
            "https://budy.example.com/api/orders/figures?start=1000&end=87400"
        );
        expect(options.headers["X-Session-Id"]).toBe("sid");
    });

    test("test_list_stores", async () => {
        // every store is listed, with no limit, as the lists of the
        // admin API otherwise stop at the first ten
        const stores = [{ id: 1, name: "Loja Norte" }];
        fetch.mockResolvedValue(
            new Response(JSON.stringify(stores), { status: 200 })
        );
        expect(await api.listStores()).toEqual(stores);
        const [url] = fetch.mock.calls[0];
        expect(url).toBe(
            "https://budy.example.com/api/admin/models/store?limit=0&sort=name%3Aascending"
        );
    });

    test("test_list_pickups", async () => {
        // the active pickups are listed by default, with their total
        const list = { total: 1, pickups: [{ id: 7 }] };
        fetch.mockResolvedValue(
            new Response(JSON.stringify(list), { status: 200 })
        );
        expect(await api.listPickups()).toEqual(list);
        const [url, options] = fetch.mock.calls[0];
        expect(url).toBe("https://budy.example.com/api/pickups?");
        expect(options.headers["X-Session-Id"]).toBe("sid");
    });

    test("test_list_pickups_options", async () => {
        fetch.mockImplementation(
            async () => new Response(JSON.stringify({}), { status: 200 })
        );
        await api.listPickups({
            stage: "ready",
            query: "BD-1",
            store: 3,
            order: 12,
            skip: 25,
            limit: 25
        });
        const [url] = fetch.mock.calls[0];
        expect(url).toBe(
            "https://budy.example.com/api/pickups?stage=ready&query=BD-1&store=3&order=12&skip=25&limit=25"
        );

        // no store (all of the stores) and the first page are left out,
        // as the defaults of the server
        await api.listPickups({ stage: "all", store: null, skip: 0 });
        expect(fetch.mock.calls[1][0]).toBe(
            "https://budy.example.com/api/pickups?stage=all"
        );
    });

    test("test_count_pickups", async () => {
        const counts = { active: 3, shop: null };
        fetch.mockImplementation(
            async () => new Response(JSON.stringify(counts), { status: 200 })
        );
        expect(await api.countPickups()).toEqual(counts);
        expect(fetch.mock.calls[0][0]).toBe(
            "https://budy.example.com/api/pickups/count?"
        );
        await api.countPickups(3);
        expect(fetch.mock.calls[1][0]).toBe(
            "https://budy.example.com/api/pickups/count?store=3"
        );
    });

    test("test_get_pickup", async () => {
        fetch.mockImplementation(
            async () => new Response(JSON.stringify({ id: 7 }), { status: 200 })
        );
        expect(await api.getPickup("7")).toEqual({ id: 7 });
        expect(fetch.mock.calls[0][0]).toBe(
            "https://budy.example.com/api/pickups/7"
        );
        await api.getPickup("7/dispatch");
        expect(fetch.mock.calls[1][0]).toBe(
            "https://budy.example.com/api/pickups/7%2Fdispatch"
        );
    });

    test("test_act_pickup", async () => {
        // the action is posted with its parameters as JSON, the pickup
        // being returned as it ends up
        fetch.mockImplementation(
            async () =>
                new Response(JSON.stringify({ id: 7, status: "collected" }), {
                    status: 200
                })
        );
        expect(await api.actPickup(7, "confirm", { code: "123456" })).toEqual({
            id: 7,
            status: "collected"
        });
        const [url, options] = fetch.mock.calls[0];
        expect(url).toBe("https://budy.example.com/api/pickups/7/confirm");
        expect(options.method).toBe("POST");
        expect(options.headers["Content-Type"]).toBe("application/json");
        expect(options.headers["X-Session-Id"]).toBe("sid");
        expect(JSON.parse(options.body)).toEqual({ code: "123456" });

        await api.actPickup(7, "dispatch");
        expect(JSON.parse(fetch.mock.calls[1][1].body)).toEqual({});
    });

    test("test_act_pickup_error", async () => {
        // the reason of the refused action is the message of the error
        fetch.mockResolvedValue(
            new Response(
                JSON.stringify({ result: "error", message: "Invalid code" }),
                { status: 400 }
            )
        );
        await expect(
            api.actPickup(7, "confirm", { code: "1" })
        ).rejects.toThrow("Invalid code");
    });

    test("test_scan_pickup", async () => {
        const result = { action: "received", pickup: { id: 7 } };
        fetch.mockResolvedValue(
            new Response(JSON.stringify(result), { status: 200 })
        );
        expect(await api.scanPickup("TRF00001")).toEqual(result);
        const [url, options] = fetch.mock.calls[0];
        expect(url).toBe("https://budy.example.com/api/pickups/scan");
        expect(options.method).toBe("POST");
        expect(JSON.parse(options.body)).toEqual({ barcode: "TRF00001" });

        // the parcels are received by the store the office is viewing as
        fetch.mockResolvedValue(
            new Response(JSON.stringify(result), { status: 200 })
        );
        await api.scanPickup("TRF00001", 2);
        expect(JSON.parse(fetch.mock.calls[1][1].body)).toEqual({
            barcode: "TRF00001",
            store: 2
        });
    });

    test("test_print_tags", async () => {
        const results = [
            { id: 7, printed: true, job: "job-1" },
            { id: 8, printed: false, message: "No printer" }
        ];
        fetch.mockResolvedValue(
            new Response(JSON.stringify({ results: results }), { status: 200 })
        );
        expect(await api.printTags([7, 8])).toEqual(results);
        const [url, options] = fetch.mock.calls[0];
        expect(url).toBe("https://budy.example.com/api/pickups/print");
        expect(JSON.parse(options.body)).toEqual({ ids: [7, 8] });
    });

    test("test_tags_pdf_url", () => {
        expect(api.tagsPdfUrl([7, 8])).toBe(
            "https://budy.example.com/api/pickups/tags.pdf?ids=7,8"
        );
        expect(fetch).not.toHaveBeenCalled();
    });

    test("test_ping", async () => {
        fetch.mockResolvedValue(
            new Response(JSON.stringify({ time: 100 }), { status: 200 })
        );
        expect(await api.ping()).toEqual({ time: 100 });
        const [url] = fetch.mock.calls[0];
        expect(url).toBe("https://budy.example.com/api/admin/ping");
    });
    test("test_fetch_expired", async () => {
        // a refused request verifies the session through its account,
        // telling that it expired when the account is refused too
        const onExpired = vi.fn();
        api.onExpired = onExpired;
        fetch.mockImplementation(
            async () =>
                new Response(
                    JSON.stringify({ message: "User not authenticated" }),
                    { status: 403 }
                )
        );
        await expect(api.listOrders()).rejects.toThrow(
            /^User not authenticated$/
        );
        expect(fetch.mock.calls[1][0]).toBe(
            "https://budy.example.com/api/admin/accounts/me"
        );
        expect(fetch.mock.calls[1][1].headers["X-Session-Id"]).toBe("sid");
        expect(onExpired).toHaveBeenCalledTimes(1);
    });

    test("test_fetch_forbidden", async () => {
        // a request refused for the permissions of the account (with a
        // valid session) doesn't tell that the session expired
        const onExpired = vi.fn();
        api.onExpired = onExpired;
        fetch
            .mockResolvedValueOnce(
                new Response(
                    JSON.stringify({ message: "Not enough permissions" }),
                    { status: 403 }
                )
            )
            .mockResolvedValueOnce(
                new Response(JSON.stringify({ username: "admin" }), {
                    status: 200
                })
            );
        await expect(api.listStores()).rejects.toThrow(
            /^Not enough permissions$/
        );
        expect(fetch).toHaveBeenCalledTimes(2);
        expect(onExpired).not.toHaveBeenCalled();

        // as doesn't a server that can't be reached to verify it
        fetch
            .mockResolvedValueOnce(new Response("", { status: 401 }))
            .mockRejectedValueOnce(new Error("Offline"));
        await expect(api.listStores()).rejects.toThrow(
            "Request failed with status 401"
        );
        expect(onExpired).not.toHaveBeenCalled();
    });

    test("test_fetch_expired_missing", async () => {
        // without a handler (e.g. in the login), or without a session,
        // the session isn't verified, as there's nothing to tell
        fetch.mockImplementation(
            async () => new Response("Forbidden", { status: 403 })
        );
        await expect(api.listOrders()).rejects.toThrow(/^Forbidden$/);
        expect(fetch).toHaveBeenCalledTimes(1);

        api.onExpired = vi.fn();
        api.sessionId = null;
        await expect(api.listOrders()).rejects.toThrow(/^Forbidden$/);
        expect(fetch).toHaveBeenCalledTimes(2);
        expect(api.onExpired).not.toHaveBeenCalled();
    });
});
