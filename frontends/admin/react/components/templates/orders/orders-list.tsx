import React, { FC, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
    chevronBackOutline,
    chevronForwardOutline,
    createOutline,
    giftOutline,
    searchOutline
} from "ionicons/icons";

import { useAPI } from "../../../hooks";
import { Order, Store } from "../../../api/budy";
import { Icon, Link, Status, TextInput } from "../../atoms";
import { ContentHeader, DataTable, FilterTabs } from "../../molecules";
import {
    ORDER_TABS,
    OrderTab,
    findOrderTab,
    formatMoney,
    formatQuantity,
    formatRelativeTime,
    formatTime,
    formatTimestamp,
    orderFulfilment,
    orderOmniTime,
    orderPayment,
    orderPaymentMethod,
    orderStore
} from "../../../utils";

import "./orders-list.css";

/**
 * The number of orders shown in each page of the list.
 */
export const PAGE_SIZE = 25;

/**
 * The time (in milliseconds) without typing after which the
 * search is run, so that it's not run for every key.
 */
export const SEARCH_DELAY = 300;

/**
 * Parses the (one based) page of the address, the first one when
 * it's not a valid page or when its orders would be skipped by an
 * amount that is not a safe integer (e.g. a page of 21 digits),
 * which is not sent as a number (but in the exponent notation).
 */
export const parsePage = (value: string | null): number => {
    const page = parseInt(value || "1", 10);
    if (!(page >= 1) || !Number.isSafeInteger(page * PAGE_SIZE)) return 1;
    return page;
};

/**
 * Builds the columns of a table of orders, the stores (by their
 * identifier) naming the store of the pickup orders.
 */
export const orderColumns = (stores: Map<number, Store>) => [
    {
        key: "reference",
        header: "Order",
        render: (order: Order) => (
            <span className="orders-list-reference">
                <Link to={`/orders/${order.id}`} style={["orders-list-id"]}>
                    {order.reference}
                </Link>
                {order.notes && (
                    <span title="Has a note">
                        <Icon icon={createOutline} size="sm" />
                    </span>
                )}
                {order.gift_wrap && (
                    <span title="Gift wrap">
                        <Icon icon={giftOutline} size="sm" />
                    </span>
                )}
            </span>
        )
    },
    {
        key: "date",
        header: "Date",
        render: (order: Order) => (
            <span
                className="orders-list-time"
                title={formatTimestamp(order.date ?? order.created)}
            >
                {formatTime(order.date ?? order.created)}
            </span>
        )
    },
    {
        key: "customer",
        header: "Customer",
        render: (order: Order) => (
            <span className="orders-list-customer">{order.email || "-"}</span>
        )
    },
    {
        key: "total",
        header: "Total",
        render: (order: Order) => (
            <span className="orders-list-number">
                {formatMoney(order.total, order.currency)}
            </span>
        )
    },
    {
        key: "payment",
        header: "Payment",
        render: (order: Order) => {
            const [label, variant] = orderPayment(order);
            const method = orderPaymentMethod(order);
            return (
                <span className="orders-list-stack">
                    <Status variant={variant}>{label}</Status>
                    {method && (
                        <span className="orders-list-detail">{method}</span>
                    )}
                </span>
            );
        }
    },
    {
        key: "fulfilment",
        header: "Fulfilment",
        render: (order: Order) => {
            const fulfilment = orderFulfilment(order);
            if (!fulfilment) {
                return <span className="orders-list-empty">-</span>;
            }
            const [label, variant] = fulfilment;
            return <Status variant={variant}>{label}</Status>;
        }
    },
    {
        key: "quantity",
        header: "Items",
        render: (order: Order) => (
            <span className="orders-list-number">
                {formatQuantity(order.quantity)}
            </span>
        )
    },
    {
        key: "delivery",
        header: "Delivery",
        render: (order: Order) => {
            const store = orderStore(order, stores);
            return (
                <span className="orders-list-stack">
                    <span>{store ? "Store pickup" : "CTT"}</span>
                    {(store || order.tracking_number) && (
                        <span className="orders-list-detail">
                            {store || order.tracking_number}
                        </span>
                    )}
                </span>
            );
        }
    },
    {
        key: "omni",
        header: "Omni",
        render: (order: Order) => {
            if (!order.paid) {
                return <span className="orders-list-empty">-</span>;
            }
            const time = orderOmniTime(order);
            if (time === null) {
                return <Status variant="warning">Not imported</Status>;
            }
            return (
                <span className="orders-list-stack">
                    <Status variant="success">Imported</Status>
                    <span
                        className="orders-list-detail"
                        title={formatTimestamp(time)}
                    >
                        {formatRelativeTime(time)}
                    </span>
                </span>
            );
        }
    }
];

export const OrdersList: FC = () => {
    const api = useAPI();
    const [params, setParams] = useSearchParams();
    const [orders, setOrders] = useState<Order[]>([]);
    const [total, setTotal] = useState<number | null>(null);
    const [counts, setCounts] = useState<Map<OrderTab, number>>(new Map());
    const [stores, setStores] = useState<Map<number, Store>>(new Map());
    const [loading, setLoading] = useState(true);

    // the tab, the search and the page are kept in the address of
    // the page, so that they're kept on its refresh and can be linked
    const tab = findOrderTab(params.get("tab"));
    const query = params.get("query") || "";
    const page = parsePage(params.get("page"));
    const setFilters = (tab: OrderTab, query: string, page = 1) =>
        setParams(
            {
                ...(tab === "all" ? {} : { tab: tab }),
                ...(query ? { query: query } : {}),
                ...(page > 1 ? { page: String(page) } : {})
            },
            { replace: true }
        );

    // keeps the number of the last fetch of the orders, so that the
    // orders of a fetch that is not the last one (as the filters were
    // changed in the meantime) are ignored, instead of replacing them
    const fetch = useRef(0);

    useEffect(() => {
        Promise.all(
            ORDER_TABS.map((tab) =>
                api.countOrders({ filters: tab.filters }).catch(() => null)
            )
        ).then((values) =>
            setCounts(
                new Map(
                    ORDER_TABS.flatMap((tab, index) =>
                        values[index] === null
                            ? []
                            : [[tab.value, values[index] as number]]
                    )
                )
            )
        );
        api.listStores()
            .then((data) =>
                setStores(new Map(data.map((store) => [store.id, store])))
            )
            .catch(() => setStores(new Map()));
    }, [api]);

    useEffect(() => {
        const current = ++fetch.current;
        setLoading(true);
        const fetchOrders = async () => {
            const options = { filters: tab.filters, query: query };
            const [ordersData, totalData] = await Promise.all([
                api
                    .listOrders({
                        ...options,
                        skip: (page - 1) * PAGE_SIZE,
                        limit: PAGE_SIZE
                    })
                    .catch(() => []),
                api.countOrders(options).catch(() => null)
            ]);
            if (fetch.current !== current) return;
            setOrders(ordersData);
            setTotal(totalData);
            setLoading(false);
        };

        // the search is only run once the typing stops, the other
        // changes (e.g. of the tab or the page) are run right away
        if (!query) {
            fetchOrders();
            return;
        }
        const timeout = setTimeout(fetchOrders, SEARCH_DELAY);
        return () => clearTimeout(timeout);
    }, [api, tab, query, page]);

    const columns = useMemo(() => orderColumns(stores), [stores]);
    const pages =
        total === null ? page : Math.max(Math.ceil(total / PAGE_SIZE), 1);
    const from = orders.length ? (page - 1) * PAGE_SIZE + 1 : 0;
    const to = (page - 1) * PAGE_SIZE + orders.length;

    return (
        <div className="orders-list">
            <ContentHeader
                title="Orders"
                description={
                    counts.has("all")
                        ? `${counts.get("all")} orders, newest first`
                        : "Orders of the store, newest first"
                }
            />
            <DataTable
                header={
                    <div className="orders-list-filters">
                        <FilterTabs
                            label="Filter by status"
                            variant="underline"
                            value={tab.value}
                            onChange={(value) => setFilters(value, query)}
                            tabs={ORDER_TABS.map((tab) => ({
                                value: tab.value,
                                label: tab.label,
                                count: counts.get(tab.value)
                            }))}
                        />
                        <span className="orders-list-search">
                            <Icon icon={searchOutline} size="sm" />
                            <TextInput
                                type="search"
                                aria-label="Filter orders"
                                placeholder="Filter by reference"
                                value={query}
                                onChange={(e) =>
                                    setFilters(tab.value, e.target.value)
                                }
                                style={["orders-list-query"]}
                            />
                        </span>
                    </div>
                }
                columns={columns}
                data={orders}
                loading={loading}
                emptyMessage="Nothing matches these filters"
                footer={
                    <span className="orders-list-footer">
                        <span>
                            {orders.length ? `${from}-${to}` : "0"}
                            {total !== null && ` of ${total}`}
                        </span>
                        <span className="orders-list-pages">
                            <button
                                type="button"
                                className="orders-list-page"
                                aria-label="Previous page"
                                disabled={page <= 1}
                                onClick={() =>
                                    setFilters(tab.value, query, page - 1)
                                }
                            >
                                <Icon icon={chevronBackOutline} size="sm" />
                            </button>
                            <span>
                                {page} / {pages}
                            </span>
                            <button
                                type="button"
                                className="orders-list-page"
                                aria-label="Next page"
                                disabled={
                                    total === null
                                        ? orders.length < PAGE_SIZE
                                        : page >= pages
                                }
                                onClick={() =>
                                    setFilters(tab.value, query, page + 1)
                                }
                            >
                                <Icon icon={chevronForwardOutline} size="sm" />
                            </button>
                        </span>
                    </span>
                }
            />
        </div>
    );
};
