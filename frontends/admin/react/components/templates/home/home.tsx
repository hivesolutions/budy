import React, { FC, ReactNode, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { cubeOutline } from "ionicons/icons";

import { useAPI } from "../../../hooks";
import { Address, Order, Product, Store } from "../../../api/budy";
import { Icon, Link, Status } from "../../atoms";
import {
    ContentHeader,
    DataTable,
    Panel,
    PanelHeader,
    StatCard
} from "../../molecules";
import {
    OrderFigures,
    OrderTab,
    findOrderTab,
    formatChange,
    formatCount,
    formatDay,
    formatMoney,
    formatQuantity,
    orderFigures
} from "../../../utils";
import { loadAddresses, orderColumns } from "../orders/orders-list";

import "./home.css";

/**
 * The number of the most recent orders shown.
 */
export const RECENT_SIZE = 8;

/**
 * The number of the products low on stock shown, and the stock
 * (across all the stores) from which a product is low on stock.
 */
export const LOW_STOCK_SIZE = 6;
export const LOW_STOCK = 2;

/**
 * The most paid orders of the last two days loaded for the figures
 * of the last day (and their changes from the day before).
 */
export const FIGURES_LIMIT = 1000;

/**
 * The length of a day in seconds, the period of the figures.
 */
const DAY = 86400;

interface Queue {
    tab: OrderTab;
    title: string;
    text: string;
}

/**
 * The queues of the orders that need action, each one being
 * the orders of a tab of the orders list.
 */
const QUEUES: Queue[] = [
    {
        tab: "unpaid",
        title: "Payments waiting",
        text: "Multibanco references not paid yet"
    },
    {
        tab: "invoice",
        title: "Paid orders to invoice",
        text: "Import them into Omni to issue the invoice"
    },
    {
        tab: "ship",
        title: "Orders to ship",
        text: "Invoiced, waiting for the CTT parcel"
    },
    {
        tab: "pickup",
        title: "Store pickup orders",
        text: "Invoiced or ready at the pickup store"
    },
    {
        tab: "omni",
        title: "Paid orders not in Omni",
        text: "Sales and stock out of sync with the ERP"
    }
];

/**
 * The change of a figure from the day before, colored by its
 * direction, and a dash when it can't be compared.
 */
const Change: FC<{ current: number; previous: number }> = ({
    current,
    previous
}) => {
    const change = formatChange(current, previous);
    if (!change) return <span className="home-change">–</span>;
    const [label, direction] = change;
    return (
        <span className={`home-change home-change-${direction}`}>{label}</span>
    );
};

export const Home: FC = () => {
    const api = useAPI();
    const navigate = useNavigate();
    const [now] = useState(() => Date.now() / 1000);
    const [counts, setCounts] = useState<Map<OrderTab, number>>(new Map());
    const [orders, setOrders] = useState<Order[]>([]);
    const [addresses, setAddresses] = useState<Map<number, Address>>(new Map());
    const [stores, setStores] = useState<Map<number, Store>>(new Map());
    const [figures, setFigures] = useState<
        [OrderFigures, OrderFigures, string | null] | null
    >(null);
    const [products, setProducts] = useState<Product[] | null>(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        Promise.all(
            QUEUES.map((queue) =>
                api
                    .countOrders({ filters: findOrderTab(queue.tab).filters })
                    .catch(() => null)
            )
        ).then((values) =>
            setCounts(
                new Map(
                    QUEUES.flatMap((queue, index) =>
                        values[index] === null
                            ? []
                            : [[queue.tab, values[index] as number]]
                    )
                )
            )
        );

        // the figures are the ones of the orders paid in the last day,
        // compared with the ones paid in the day before it
        api.listOrders({
            filters: [
                "paid:equals:true",
                `date:gt:${Math.floor(now - 2 * DAY)}`
            ],
            limit: FIGURES_LIMIT
        })
            .then((paid) =>
                setFigures([
                    orderFigures(paid, now, DAY),
                    orderFigures(paid, now - DAY, DAY),
                    paid.find((order) => order.currency)?.currency ?? null
                ])
            )
            .catch(() => setFigures(null));

        api.listProducts({
            filters: [`quantity_hand:lte:${LOW_STOCK}`],
            sort: "quantity_hand:ascending",
            limit: LOW_STOCK_SIZE
        })
            .then(setProducts)
            .catch(() => setProducts([]));

        Promise.all([
            api.listOrders({ limit: RECENT_SIZE }).catch(() => []),
            api.listStores().catch(() => [])
        ]).then(async ([ordersData, storesData]) => {
            const addressesData = await loadAddresses(api, ordersData);
            setOrders(ordersData);
            setAddresses(addressesData);
            setStores(new Map(storesData.map((store) => [store.id, store])));
            setLoading(false);
        });
    }, [api, now]);

    const columns = useMemo(
        () => orderColumns(stores, addresses),
        [stores, addresses]
    );

    const [current, previous, currency] = figures ?? [null, null, null];
    const stats: {
        label: string;
        value: (figures: OrderFigures) => ReactNode;
        number: (figures: OrderFigures) => number;
    }[] = [
        {
            label: "Sales, last 24 h",
            value: (f) => formatMoney(f.sales, currency),
            number: (f) => f.sales
        },
        {
            label: "Orders, last 24 h",
            value: (f) => formatCount(f.orders),
            number: (f) => f.orders
        },
        {
            label: "Average order, last 24 h",
            value: (f) => formatMoney(f.average, currency),
            number: (f) => f.average
        },
        {
            label: "Units sold, last 24 h",
            value: (f) => formatQuantity(f.units),
            number: (f) => f.units
        }
    ];

    return (
        <div className="home">
            <ContentHeader title="Home" description={formatDay(now)} />
            <div className="home-stats">
                {stats.map((stat) => (
                    <StatCard
                        key={stat.label}
                        label={stat.label}
                        value={current ? stat.value(current) : "-"}
                        description={
                            current && previous ? (
                                <>
                                    <Change
                                        current={stat.number(current)}
                                        previous={stat.number(previous)}
                                    />
                                    <span>vs the day before</span>
                                </>
                            ) : undefined
                        }
                    />
                ))}
            </div>
            <div className="home-columns">
                <Panel
                    title="To do"
                    description="What needs action now"
                    style={["home-todo"]}
                >
                    <ul className="home-queues">
                        {QUEUES.map((queue) => {
                            const count = counts.get(queue.tab);
                            return (
                                <li key={queue.tab} className="home-queue">
                                    <span
                                        className={
                                            count
                                                ? "home-queue-count home-queue-count-active"
                                                : "home-queue-count"
                                        }
                                    >
                                        {count === undefined
                                            ? "-"
                                            : formatCount(count)}
                                    </span>
                                    <span className="home-queue-text">
                                        <span className="home-queue-title">
                                            {queue.title}
                                        </span>
                                        <span className="home-queue-description">
                                            {queue.text}
                                        </span>
                                    </span>
                                    <Link
                                        to={`/orders?tab=${queue.tab}`}
                                        style={[
                                            "button",
                                            "button-secondary",
                                            "button-sm",
                                            "home-queue-link"
                                        ]}
                                        aria-label={`View ${queue.title.toLowerCase()}`}
                                    >
                                        View
                                    </Link>
                                </li>
                            );
                        })}
                    </ul>
                </Panel>
                <DataTable
                    header={
                        <PanelHeader
                            title="Low stock"
                            description="Across all stores"
                        />
                    }
                    columns={[
                        {
                            key: "product",
                            header: "Product",
                            render: (product: Product) => (
                                <span className="home-product">
                                    {product.thumbnail_url ? (
                                        <img
                                            className="home-thumb"
                                            src={product.thumbnail_url}
                                            alt=""
                                        />
                                    ) : (
                                        <span className="home-thumb">
                                            <Icon
                                                icon={cubeOutline}
                                                size="sm"
                                            />
                                        </span>
                                    )}
                                    <span className="home-product-text">
                                        <span className="home-product-name">
                                            {product.short_description || "-"}
                                        </span>
                                        <span className="home-product-code">
                                            {product.sku ||
                                                product.product_id ||
                                                "-"}
                                        </span>
                                    </span>
                                </span>
                            )
                        },
                        {
                            key: "stock",
                            header: "Stock",
                            align: "right" as const,
                            render: (product: Product) =>
                                product.quantity_hand ? (
                                    formatQuantity(product.quantity_hand)
                                ) : (
                                    <Status variant="error">Out</Status>
                                )
                        }
                    ]}
                    data={products ?? []}
                    loading={products === null}
                    emptyMessage="Nothing low on stock"
                />
            </div>
            <DataTable
                header={
                    <PanelHeader
                        title="Recent orders"
                        actions={
                            <Link
                                to="/orders"
                                style={[
                                    "button",
                                    "button-secondary",
                                    "button-sm"
                                ]}
                            >
                                All orders
                            </Link>
                        }
                    />
                }
                columns={columns}
                data={orders}
                loading={loading}
                emptyMessage="No orders yet"
                onRowClick={(order) => navigate(`/orders/${order.id}`)}
            />
        </div>
    );
};
