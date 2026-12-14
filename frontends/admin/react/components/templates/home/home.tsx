import React, { FC, useEffect, useMemo, useState } from "react";
import { checkmarkDoneOutline, receiptOutline } from "ionicons/icons";

import { useAPI } from "../../../hooks";
import { Order, Store } from "../../../api/budy";
import { Link } from "../../atoms";
import { ContentHeader, DataTable, Panel, PanelHeader } from "../../molecules";
import { OrderTab, findOrderTab } from "../../../utils";
import { orderColumns } from "../orders/orders-list";

import "./home.css";

/**
 * The number of the most recent orders shown.
 */
export const RECENT_SIZE = 8;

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

export const Home: FC = () => {
    const api = useAPI();
    const [counts, setCounts] = useState<Map<OrderTab, number>>(new Map());
    const [orders, setOrders] = useState<Order[]>([]);
    const [stores, setStores] = useState<Map<number, Store>>(new Map());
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
        Promise.all([
            api.listOrders({ limit: RECENT_SIZE }).catch(() => []),
            api.listStores().catch(() => [])
        ]).then(([ordersData, storesData]) => {
            setOrders(ordersData);
            setStores(new Map(storesData.map((store) => [store.id, store])));
            setLoading(false);
        });
    }, [api]);

    const columns = useMemo(() => orderColumns(stores), [stores]);
    const today = new Date().toLocaleDateString(undefined, {
        weekday: "long",
        day: "numeric",
        month: "long",
        year: "numeric"
    });

    return (
        <div className="home">
            <ContentHeader title="Home" description={today} />
            <Panel
                title="To do"
                icon={checkmarkDoneOutline}
                actions="What needs action now"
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
                                    {count ?? "-"}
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
                                    style={["home-queue-link"]}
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
                        title="Recent orders"
                        icon={receiptOutline}
                        actions={<Link to="/orders">All orders</Link>}
                    />
                }
                columns={columns}
                data={orders}
                loading={loading}
                emptyMessage="No orders yet"
            />
        </div>
    );
};
