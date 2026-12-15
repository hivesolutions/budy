export interface LoginResponse {
    sid: string;
    session_id: string;
    username: string;
    tokens: string[];
}

export interface Account {
    username: string;
    email: string;
    type: number;
    tokens?: string[];
}

export interface PingResponse {
    time: number;
}

export interface Address {
    id: number;
    first_name?: string | null;
    last_name?: string | null;
    address?: string | null;
    address_extra?: string | null;
    city?: string | null;
    state?: string | null;
    postal_code?: string | null;
    country?: string | null;
    phone_number?: string | null;
    vat_number?: string | null;
}

export interface Store {
    id: number;
    name: string;
    address?: Address | number | null;
}

export interface Product {
    id: number;
    short_description?: string | null;
    product_id?: string | null;
    sku?: string | null;
    category_s?: string | null;
    thumbnail_url?: string | null;
    price?: number | null;
    price_compare?: number | null;
    quantity_hand?: number | null;
}

export interface OrderLine {
    id: number;
    quantity: number;
    price: number;
    total: number;
    currency?: string | null;
    size?: number | null;
    size_s?: string | null;
    scale?: number | null;
    product?: Product | number | null;
}

export interface BudyAccount {
    id: number;
    username: string;
    email?: string | null;
    first_name?: string | null;
    last_name?: string | null;
    phone_number?: string | null;
}

export interface Order {
    id: number;
    reference: string;
    status: string;
    paid: boolean;
    created: number;
    date?: number | null;
    email?: string | null;
    currency?: string | null;
    quantity?: number;
    sub_total?: number;
    discount?: number;
    shipping_cost?: number;
    taxes?: number;
    total: number;
    inventory_decremented?: boolean;
    gift_wrap?: boolean;
    gift_slip?: boolean;
    notes?: string | null;
    tracking_number?: string | null;
    tracking_url?: string | null;
    omni_pending?: boolean;
    payment_data?: Record<string, unknown>;
    meta?: Record<string, unknown>;
    lines?: (OrderLine | number)[];
    account?: BudyAccount | number | null;
    store?: Store | number | null;
    shipping_address?: Address | number | null;
    billing_address?: Address | number | null;
}

export interface SalesFigures {
    currency: string | null;
    total: number;
    orders: number;
}

export interface Figures {
    orders: number;
    units: number;
    sales: SalesFigures[];
}

export interface ListOptions {
    filters?: string[];
    query?: string;
    field?: string;
    skip?: number;
    limit?: number;
    sort?: string;
}

export class BudyAPI {
    baseUrl: string;
    sessionId: string | null;
    username: string | null;

    /**
     * Called when the session is found to be no longer valid (e.g.
     * as it expired), so that the user is sent back to the login.
     */
    onExpired: (() => void) | null = null;

    constructor(options?: {
        baseUrl?: string;
        sessionId?: string | null;
        username?: string | null;
    }) {
        this.baseUrl = options?.baseUrl ?? "";
        this.sessionId = options?.sessionId ?? null;
        this.username = options?.username ?? null;
    }

    async login(username: string, password: string): Promise<LoginResponse> {
        const response = await this._fetch("/api/admin/login", {
            method: "POST",
            headers: { "Content-Type": "application/x-www-form-urlencoded" },
            body: new URLSearchParams({ username, password })
        });
        const data = (await response.json()) as LoginResponse;
        this.sessionId = data.session_id;
        this.username = data.username;
        return data;
    }

    async logout(): Promise<void> {
        await this._fetch("/api/admin/logout", { method: "POST" });
        this.sessionId = null;
        this.username = null;
    }

    async me(): Promise<Account> {
        const response = await this._fetch("/api/admin/accounts/me");
        return (await response.json()) as Account;
    }

    async listOrders(options?: ListOptions): Promise<Order[]> {
        const response = await this._fetch(
            `/api/admin/models/order?${this._query({
                sort: "id:descending",
                ...options
            })}`
        );
        return (await response.json()) as Order[];
    }

    async countOrders(options?: ListOptions): Promise<number> {
        const response = await this._fetch(
            `/api/orders/count?${this._query({ ...options })}`
        );
        const data = (await response.json()) as { count: number };
        return data.count;
    }

    /**
     * Retrieves the order with the provided (numeric) identifier, the
     * one of the orders of budy, with its references (e.g. its lines
     * and their products) loaded, as the entities of the admin API are
     * otherwise retrieved by their object identifier.
     */
    async getOrder(id: string | number): Promise<Order> {
        if (!/^\d+$/.test(String(id))) throw new Error("Order not found");
        const response = await this._fetch(
            `/api/admin/models/order?${this._query({
                filters: [`id:equals:${id}`],
                limit: 1
            })}&eager_l=1`
        );
        const orders = (await response.json()) as Order[];
        if (!orders.length) throw new Error("Order not found");
        return orders[0];
    }

    /**
     * Retrieves the addresses with the provided identifiers, at once,
     * so that the ones of a list of orders are loaded together.
     */
    async listAddresses(ids: number[]): Promise<Address[]> {
        if (ids.length === 0) return [];
        const response = await this._fetch(
            `/api/admin/models/address?${this._query({
                filters: [`id:in:${ids.join(";")}`],
                limit: ids.length
            })}`
        );
        return (await response.json()) as Address[];
    }

    async listProducts(options?: ListOptions): Promise<Product[]> {
        const response = await this._fetch(
            `/api/admin/models/product?${this._query({
                sort: "id:descending",
                ...options
            })}`
        );
        return (await response.json()) as Product[];
    }

    /**
     * Retrieves the figures of the orders paid in the provided period
     * (in seconds), its sales being the ones per currency.
     */
    async figures(start: number, end: number): Promise<Figures> {
        const params = new URLSearchParams({
            start: String(Math.floor(start)),
            end: String(Math.floor(end))
        });
        const response = await this._fetch(`/api/orders/figures?${params}`);
        return (await response.json()) as Figures;
    }

    /**
     * Retrieves every store (with no limit, as the lists of the admin
     * API otherwise stop at the first ten), sorted by their name.
     */
    async listStores(): Promise<Store[]> {
        const response = await this._fetch(
            `/api/admin/models/store?${this._query({
                sort: "name:ascending",
                limit: 0
            })}`
        );
        return (await response.json()) as Store[];
    }

    async ping(): Promise<PingResponse> {
        const response = await this._fetch("/api/admin/ping");
        return (await response.json()) as PingResponse;
    }

    /**
     * Builds the query string of a list of the admin API, its
     * filters (e.g. "status:equals:paid") being all applied and
     * the query searching the provided field, or the default one
     * of the model (e.g. the reference of an order), without
     * considering the case, and a limit of zero being no limit.
     */
    _query(options: ListOptions): string {
        const params = new URLSearchParams();
        for (const filter of options.filters ?? []) {
            params.append("find_d", filter);
        }
        if (options.query) {
            params.set("find_s", options.query);
            params.set("find_i", "1");
            if (options.field) params.set("find_n", options.field);
        }
        if (options.skip) params.set("skip", String(options.skip));
        if (options.limit !== undefined) {
            params.set("limit", String(options.limit));
        }
        if (options.sort) params.set("sort", options.sort);
        return params.toString();
    }

    async _fetch(path: string, options?: RequestInit): Promise<Response> {
        const url = `${this.baseUrl}${path}`;
        const headers: Record<string, string> = {};
        if (options?.headers) {
            Object.assign(headers, options.headers);
        }
        if (this.sessionId) {
            headers["X-Session-Id"] = this.sessionId;
        }
        const response = await fetch(url, {
            ...options,
            headers,
            credentials: "include"
        });
        if (!response.ok) {
            if (response.status === 401 || response.status === 403) {
                await this._verifySession();
            }
            const text = await response.text().catch(() => "");
            throw new Error(
                this._message(text) ||
                    `Request failed with status ${response.status}`
            );
        }
        return response;
    }

    /**
     * Verifies if the session is still valid, once a request is refused,
     * through the account of the session, as a request may be refused
     * for the permissions of the account (with a valid session), notifying
     * that the session expired only when the account is refused too.
     */
    async _verifySession(): Promise<void> {
        if (!this.onExpired || !this.sessionId) return;
        const response = await fetch(`${this.baseUrl}/api/admin/accounts/me`, {
            headers: { "X-Session-Id": this.sessionId },
            credentials: "include"
        }).catch(() => null);
        if (response && (response.status === 401 || response.status === 403)) {
            this.onExpired();
        }
    }

    /**
     * Retrieves the message of the error returned by the API, as
     * Appier wraps it in a JSON object, or its text when it's not
     * such an object (e.g. a proxy error page).
     */
    _message(text: string): string {
        try {
            const data = JSON.parse(text) as { message?: string };
            return data.message || text;
        } catch {
            return text;
        }
    }
}
