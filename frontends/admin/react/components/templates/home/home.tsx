import React, { FC, ReactNode, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { cubeOutline } from "ionicons/icons";

import { useAPI } from "../../../hooks";
import {
    Address,
    Figures,
    Order,
    Product,
    SalesFigures,
    Store
} from "../../../api/budy";
import { Icon, Link, Status } from "../../atoms";
import {
    ContentHeader,
    DataTable,
    Panel,
    PanelHeader,
    StatCard
} from "../../molecules";
import {
    OrderTab,
    findOrderTab,
    formatChange,
    formatCount,
    formatDay,
    formatMoney,
    formatQuantity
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
 * The average total of the orders of a currency, zero when there
 * were no orders in it.
 */
const average = (sales: SalesFigures | null): number =>
    sales && sales.orders ? sales.total / sales.orders : 0;

/**
 * The message of an error of a request, as shown to the user.
 */
const errorMessage = (err: unknown): string =>
    err instanceof Error ? err.message : "Request failed";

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

/**
 * A queue of the work that needs action, its count (none while it's
 * not known) and the page that lists its items.
 */
const QueueItem: FC<{
    count?: number;
    title: string;
    text: string;
    path: string;
}> = ({ count, title, text, path }) => (
    <li className="home-queue">
        <span
            className={
                count
                    ? "home-queue-count home-queue-count-active"
                    : "home-queue-count"
            }
        >
            {count === undefined ? "-" : formatCount(count)}
        </span>
        <span className="home-queue-text">
            <span className="home-queue-title">{title}</span>
            <span className="home-queue-description">{text}</span>
        </span>
        <Link
            to={path}
            style={[
                "button",
                "button-secondary",
                "button-sm",
                "home-queue-link"
            ]}
            aria-label={`View ${title.toLowerCase()}`}
        >
            View
        </Link>
    </li>
);

export const Home: FC = () => {
    const api = useAPI();
    const navigate = useNavigate();
    const [now] = useState(() => Date.now() / 1000);
    const [counts, setCounts] = useState<Map<OrderTab, number>>(new Map());
    const [pickups, setPickups] = useState<number | null>(null);
    const [orders, setOrders] = useState<Order[]>([]);
    const [addresses, setAddresses] = useState<Map<number, Address>>(new Map());
    const [stores, setStores] = useState<Map<number, Store>>(new Map());
    const [figures, setFigures] = useState<[Figures, Figures] | null>(null);
    const [products, setProducts] = useState<Product[] | null>(null);
    const [productsError, setProductsError] = useState<string | null>(null);
    const [ordersError, setOrdersError] = useState<string | null>(null);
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

        // the store pickups that need action, the ones of the shop of
        // the account for a shop account (as counted by the server)
        api.countPickups()
            .then((data) => setPickups(data.active))
            .catch(() => setPickups(null));

        // the figures are the ones of the orders paid in the last day,
        // compared with the ones paid in the day before it, both summed
        // by the server (that leaves out the canceled and returned ones)
        Promise.all([
            api.figures(now - DAY, now),
            api.figures(now - 2 * DAY, now - DAY)
        ])
            .then(setFigures)
            .catch(() => setFigures(null));

        api.listProducts({
            filters: [`quantity_hand:lte:${LOW_STOCK}`],
            sort: "quantity_hand:ascending",
            limit: LOW_STOCK_SIZE
        })
            .then(setProducts)
            .catch((err) => {
                setProducts([]);
                setProductsError(errorMessage(err));
            });

        Promise.all([
            api.listOrders({ limit: RECENT_SIZE }).catch((err) => {
                setOrdersError(errorMessage(err));
                return [];
            }),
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

    // the sales (and their average) are the ones of the currency of
    // the most orders of the last day, as the sales of different
    // currencies can't be added, the other currencies being noted
    const [current, previous] = figures ?? [null, null];
    const main = current?.sales[0] ?? null;
    const currency = main?.currency ?? null;
    const sales = (f: Figures): SalesFigures | null =>
        f.sales.find((s) => s.currency === currency) ?? null;
    const others =
        current && current.sales.length > 1 ? " · main currency" : "";
    const stats: {
        label: string;
        value: (figures: Figures) => ReactNode;
        number: (figures: Figures) => number;
        note?: string;
    }[] = [
        {
            label: "Sales, last 24 h",
            value: (f) => formatMoney(sales(f)?.total ?? 0, currency),
            number: (f) => sales(f)?.total ?? 0,
            note: others
        },
        {
            label: "Orders, last 24 h",
            value: (f) => formatCount(f.orders),
            number: (f) => f.orders
        },
        {
            label: "Average order, last 24 h",
            value: (f) => formatMoney(average(sales(f)), currency),
            number: (f) => average(sales(f)),
            note: others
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
                                    <span>
                                        vs the day before
                                        {stat.note}
                                    </span>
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
                        {QUEUES.map((queue) => (
                            <QueueItem
                                key={queue.tab}
                                count={counts.get(queue.tab)}
                                title={queue.title}
                                text={queue.text}
                                path={`/orders?tab=${queue.tab}`}
                            />
                        ))}
                        <QueueItem
                            count={pickups ?? undefined}
                            title="Store pickups to work"
                            text="To source, dispatch, receive, prepare or hand over"
                            path="/pickups"
                        />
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
                    emptyMessage={
                        productsError
                            ? `Couldn't load the products: ${productsError}`
                            : "Nothing low on stock"
                    }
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
                emptyMessage={
                    ordersError
                        ? `Couldn't load the orders: ${ordersError}`
                        : "No orders yet"
                }
                onRowClick={(order) => navigate(`/orders/${order.id}`)}
            />
        </div>
    );
};
