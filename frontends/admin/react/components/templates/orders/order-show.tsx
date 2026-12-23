import React, {
    FC,
    ReactNode,
    useCallback,
    useEffect,
    useRef,
    useState
} from "react";
import { useLocation, useParams } from "react-router-dom";
import {
    arrowBackOutline,
    chevronBackOutline,
    chevronForwardOutline,
    cubeOutline
} from "ionicons/icons";

import { useAPI } from "../../../hooks";
import { Address, Order, OrderLine, Pickup, Product } from "../../../api/budy";
import { Icon, Link, Status, Tag } from "../../atoms";
import {
    ContentHeader,
    DataTable,
    DetailGrid,
    ErrorBox,
    Panel,
    PanelHeader,
    Timeline,
    TimelineEvent
} from "../../molecules";
import {
    formatDate,
    formatMoney,
    formatName,
    formatPickupStatus,
    formatQuantity,
    formatTimestamp,
    orderCustomer,
    orderFulfilment,
    orderOmniTime,
    orderPayment,
    orderPaymentMethod,
    orderStore,
    orderTrackingUrl
} from "../../../utils";

import "./order-show.css";

/**
 * The titles of the fulfilment of an order by its status, the
 * pickup ones (when different) after the delivered ones.
 */
const FULFILMENT_TITLES = new Map<string, [string, string?]>([
    ["created", ["Not placed"]],
    ["waiting_payment", ["Waiting payment"]],
    ["paid", ["Unfulfilled"]],
    ["invoiced", ["Invoiced, to send"]],
    ["ready", ["Ready for pickup"]],
    ["sent", ["Sent", "Ready for pickup"]],
    ["received", ["Delivered", "Picked up"]],
    ["completed", ["Completed"]],
    ["canceled", ["Canceled"]],
    ["returned", ["Returned"]]
]);

/**
 * Formats an address as its lines (name, street, postal code with
 * the city and the country), leaving out the parts it doesn't have.
 */
export const formatAddress = (address?: Address | number | null): ReactNode => {
    if (!address || typeof address !== "object") return "-";
    const lines = [
        formatName(address),
        [address.address, address.address_extra].filter(Boolean).join(", "),
        [address.postal_code, address.city].filter(Boolean).join(" "),
        [address.state, address.country].filter(Boolean).join(", ")
    ].filter(Boolean);
    if (!lines.length) return "-";
    return (
        <span className="order-show-address">
            {lines.map((line, index) => (
                <span key={index}>{line}</span>
            ))}
        </span>
    );
};

/**
 * Builds the events of the timeline of an order, newest first, from
 * the moments it records: its creation, its payment and its import
 * into Omni.
 */
export const orderEvents = (order: Order): TimelineEvent[] => {
    const lines = (order.lines ?? []).length;
    const method = orderPaymentMethod(order);
    const omniTime = orderOmniTime(order);
    const events: (TimelineEvent & { at: number })[] = [
        {
            at: order.created,
            time: formatDate(order.created),
            title: "Order placed",
            detail: `${lines} ${lines === 1 ? "line" : "lines"}`
        }
    ];
    if (order.paid && order.date) {
        events.push({
            at: order.date,
            time: formatDate(order.date),
            title: "Paid",
            detail: [method, formatMoney(order.total, order.currency)]
                .filter(Boolean)
                .join(", "),
            variant: "success"
        });
    }
    if (omniTime !== null) {
        const identifier = order.meta?.omni_sale_identifier;
        events.push({
            at: omniTime,
            time: formatDate(omniTime),
            title: "Imported into Omni",
            detail: identifier ? `Sale ${identifier}` : undefined,
            variant: "info"
        });
    }
    return events
        .sort((a, b) => b.at - a.at)
        .map(({ at: _at, ...event }) => event);
};

const lineProduct = (line: OrderLine): Product | null =>
    line.product && typeof line.product === "object" ? line.product : null;

const SideSection: FC<{ title: string; children: ReactNode }> = ({
    title,
    children
}) => (
    <section className="order-show-section">
        <h3 className="order-show-section-title">{title}</h3>
        {children}
    </section>
);

const SummaryRow: FC<{
    label: ReactNode;
    value: ReactNode;
    total?: boolean;
}> = ({ label, value, total }) => (
    <div
        className={
            total
                ? "order-show-summary-row order-show-summary-total"
                : "order-show-summary-row"
        }
    >
        <span>{label}</span>
        <span>{value}</span>
    </div>
);

export const OrderShow: FC = () => {
    const api = useAPI();
    const { id } = useParams<{ id: string }>();
    const location = useLocation();
    const [order, setOrder] = useState<Order | null>(null);
    const [neighbours, setNeighbours] = useState<
        [number | null, number | null]
    >([null, null]);
    const [pickup, setPickup] = useState<Pickup | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [loading, setLoading] = useState(true);

    // the list (with its filters) the order was opened from, if any,
    // the one its page goes back to, kept by its previous and next
    const list = (location.state as { list?: string } | null)?.list;
    const state = list === undefined ? undefined : { list: list };

    // keeps the number of the last fetch of the order, so that the order
    // of a fetch that is not the last one (as the order was changed in the
    // meantime, e.g. by going to the next one) is ignored once retrieved
    const fetch = useRef(0);

    const fetchOrder = useCallback(async () => {
        if (!id) return;
        const current = ++fetch.current;
        setOrder(null);
        setLoading(true);
        setError(null);
        try {
            const data = await api.getOrder(id);

            // the previous (older) and next (newer) orders are the
            // closest ones that exist, as orders may be deleted (e.g.
            // the unpaid ones, by their garbage collection), and the
            // pickup of an order to be picked up at a store, if any
            const [previous, next, pickups] = await Promise.all([
                api
                    .listOrders({
                        filters: [`id:lt:${data.id}`],
                        sort: "id:descending",
                        limit: 1
                    })
                    .catch(() => []),
                api
                    .listOrders({
                        filters: [`id:gt:${data.id}`],
                        sort: "id:ascending",
                        limit: 1
                    })
                    .catch(() => []),
                data.store
                    ? api
                          .listPickups({ stage: "all", order: data.id })
                          .then((data) => data.pickups)
                          .catch(() => [])
                    : []
            ]);
            if (fetch.current !== current) return;
            setOrder(data);
            setNeighbours([previous[0]?.id ?? null, next[0]?.id ?? null]);
            setPickup(pickups[0] ?? null);
            setLoading(false);
        } catch (err) {
            if (fetch.current !== current) return;
            setError(err instanceof Error ? err.message : "Order not found");
            setLoading(false);
        }
    }, [api, id]);

    useEffect(() => {
        fetchOrder();
    }, [fetchOrder]);

    const back = (
        <Link to={list ?? "/orders"} style={["order-show-back"]}>
            <Icon icon={arrowBackOutline} size="sm" />
            Orders
        </Link>
    );

    if (!order) {
        return (
            <div className="order-show">
                {back}
                <ContentHeader title="Order" />
                {error ? (
                    <ErrorBox message={error} />
                ) : (
                    <DetailGrid fields={[]} loading={loading} />
                )}
            </div>
        );
    }

    const store = orderStore(order);
    const customer = orderCustomer(order);
    const [payment, paymentVariant] = orderPayment(order);
    const fulfilment = orderFulfilment(order);
    const method = orderPaymentMethod(order);
    const omniTime = orderOmniTime(order);
    const trackingUrl = orderTrackingUrl(order);
    const lines = (order.lines ?? []).filter(
        (line): line is OrderLine => typeof line === "object" && line !== null
    );
    const [title, pickupTitle] = FULFILMENT_TITLES.get(order.status) ?? [
        order.status
    ];
    const account =
        order.account && typeof order.account === "object"
            ? order.account
            : null;
    const shippingId =
        order.shipping_address && typeof order.shipping_address === "object"
            ? order.shipping_address.id
            : order.shipping_address;
    const billingId =
        order.billing_address && typeof order.billing_address === "object"
            ? order.billing_address.id
            : order.billing_address;
    const tracking = order.tracking_number ? (
        trackingUrl ? (
            <a href={trackingUrl} target="_blank" rel="noopener noreferrer">
                {order.tracking_number}
            </a>
        ) : (
            order.tracking_number
        )
    ) : null;
    const paidLabel = order.paid
        ? order.date
            ? `Paid ${formatDate(order.date)}`
            : "Paid"
        : order.status === "waiting_payment"
          ? "Waiting payment"
          : "Not paid";

    return (
        <div className="order-show">
            {back}
            <ContentHeader
                title={order.reference}
                meta={
                    <span className="order-show-statuses">
                        <Status variant={paymentVariant}>{payment}</Status>
                        {fulfilment && (
                            <Status variant={fulfilment[1]}>
                                {fulfilment[0]}
                            </Status>
                        )}
                    </span>
                }
                description={[
                    formatDate(order.date ?? order.created),
                    customer || order.email,
                    formatMoney(order.total, order.currency)
                ]
                    .filter(Boolean)
                    .join(" · ")}
                actions={
                    <>
                        {neighbours[0] ? (
                            <Link
                                to={`/orders/${neighbours[0]}`}
                                state={state}
                                style={[
                                    "button",
                                    "button-secondary",
                                    "button-sm",
                                    "order-show-step"
                                ]}
                                aria-label="Previous order"
                                title="Previous order"
                            >
                                <Icon icon={chevronBackOutline} size="sm" />
                            </Link>
                        ) : (
                            <span
                                className="button button-secondary button-sm order-show-step order-show-step-disabled"
                                aria-hidden="true"
                            >
                                <Icon icon={chevronBackOutline} size="sm" />
                            </span>
                        )}
                        {neighbours[1] ? (
                            <Link
                                to={`/orders/${neighbours[1]}`}
                                state={state}
                                style={[
                                    "button",
                                    "button-secondary",
                                    "button-sm",
                                    "order-show-step"
                                ]}
                                aria-label="Next order"
                                title="Next order"
                            >
                                <Icon icon={chevronForwardOutline} size="sm" />
                            </Link>
                        ) : (
                            <span
                                className="button button-secondary button-sm order-show-step order-show-step-disabled"
                                aria-hidden="true"
                            >
                                <Icon icon={chevronForwardOutline} size="sm" />
                            </span>
                        )}
                        <a
                            className="button button-secondary button-sm"
                            href={`${api.baseUrl}/api/orders/${order.id}/report`}
                            target="_blank"
                            rel="noopener noreferrer"
                        >
                            Report
                        </a>
                    </>
                }
            />
            <div className="order-show-columns">
                <div className="order-show-main">
                    <DataTable
                        header={
                            <PanelHeader
                                title={(store && pickupTitle) || title}
                                description={
                                    store ? (
                                        `Store pickup at ${store}`
                                    ) : tracking ? (
                                        <>CTT · {tracking}</>
                                    ) : undefined
                                }
                            />
                        }
                        columns={[
                            {
                                key: "product",
                                header: "Product",
                                render: (line: OrderLine) => {
                                    const product = lineProduct(line);
                                    return (
                                        <span className="order-show-product">
                                            {product?.thumbnail_url ? (
                                                <img
                                                    className="order-show-thumb"
                                                    src={product.thumbnail_url}
                                                    alt=""
                                                />
                                            ) : (
                                                <span className="order-show-thumb">
                                                    <Icon
                                                        icon={cubeOutline}
                                                        size="sm"
                                                    />
                                                </span>
                                            )}
                                            <span className="order-show-product-text">
                                                <span className="order-show-product-name">
                                                    {product?.short_description ||
                                                        "-"}
                                                </span>
                                                <span className="order-show-detail">
                                                    {[
                                                        product?.sku ||
                                                            product?.product_id,
                                                        product?.category_s,
                                                        line.size_s &&
                                                            `size ${line.size_s}`
                                                    ]
                                                        .filter(Boolean)
                                                        .join(" · ")}
                                                </span>
                                            </span>
                                        </span>
                                    );
                                }
                            },
                            {
                                key: "price",
                                header: "Price",
                                align: "right" as const,
                                render: (line: OrderLine) => {
                                    const product = lineProduct(line);
                                    const currency =
                                        line.currency ?? order.currency;
                                    const compare = product?.price_compare;
                                    return (
                                        <span className="order-show-price">
                                            {formatMoney(line.price, currency)}
                                            {compare && compare > line.price ? (
                                                <span className="order-show-price-was">
                                                    {formatMoney(
                                                        compare,
                                                        currency
                                                    )}
                                                </span>
                                            ) : null}
                                        </span>
                                    );
                                }
                            },
                            {
                                key: "quantity",
                                header: "Qty",
                                align: "right" as const,
                                render: (line: OrderLine) =>
                                    formatQuantity(line.quantity)
                            },
                            {
                                key: "total",
                                header: "Total",
                                align: "right" as const,
                                render: (line: OrderLine) =>
                                    formatMoney(
                                        line.total,
                                        line.currency ?? order.currency
                                    )
                            }
                        ]}
                        data={lines}
                        emptyMessage="No lines in this order"
                    />
                    <Panel title="Payment" description={paidLabel}>
                        <div className="order-show-summary">
                            <SummaryRow
                                label={`Subtotal · ${formatQuantity(
                                    order.quantity ?? 0
                                )} ${order.quantity === 1 ? "item" : "items"}`}
                                value={formatMoney(
                                    order.sub_total,
                                    order.currency
                                )}
                            />
                            {order.discount ? (
                                <SummaryRow
                                    label="Discount"
                                    value={formatMoney(
                                        -order.discount,
                                        order.currency
                                    )}
                                />
                            ) : null}
                            <SummaryRow
                                label="Shipping"
                                value={
                                    order.shipping_cost
                                        ? formatMoney(
                                              order.shipping_cost,
                                              order.currency
                                          )
                                        : store
                                          ? "Free (store pickup)"
                                          : "Free"
                                }
                            />
                            <SummaryRow
                                label="Taxes"
                                value={formatMoney(order.taxes, order.currency)}
                            />
                            <SummaryRow
                                label="Total"
                                value={formatMoney(order.total, order.currency)}
                                total
                            />
                            <SummaryRow
                                label={[
                                    order.paid
                                        ? "Paid by customer"
                                        : "Expected",
                                    method
                                ]
                                    .filter(Boolean)
                                    .join(" · ")}
                                value={formatMoney(order.total, order.currency)}
                            />
                        </div>
                    </Panel>
                    <Panel title="Timeline">
                        <Timeline events={orderEvents(order)} />
                    </Panel>
                </div>
                <div className="order-show-side">
                    <Panel title="Notes">
                        <div className="order-show-notes">
                            {order.notes ? (
                                <p className="order-show-note">{order.notes}</p>
                            ) : (
                                <p className="order-show-muted">
                                    No notes from the customer
                                </p>
                            )}
                            {(order.gift_wrap || order.gift_slip) && (
                                <span className="order-show-tags">
                                    {order.gift_wrap && <Tag>Gift wrap</Tag>}
                                    {order.gift_slip && <Tag>Gift slip</Tag>}
                                </span>
                            )}
                        </div>
                    </Panel>
                    <Panel title="Customer">
                        <SideSection title="Contact">
                            <span className="order-show-contact">
                                {customer || order.email || "-"}
                            </span>
                            {customer && order.email && (
                                <span className="order-show-detail">
                                    {order.email}
                                </span>
                            )}
                            <span className="order-show-muted">
                                {account
                                    ? `Account ${account.username}`
                                    : "Guest"}
                            </span>
                        </SideSection>
                        {store ? (
                            <SideSection title="Pickup">{store}</SideSection>
                        ) : (
                            <SideSection title="Shipping address">
                                {formatAddress(order.shipping_address)}
                            </SideSection>
                        )}
                        <SideSection title="Billing address">
                            {!store && billingId && billingId === shippingId ? (
                                <span className="order-show-muted">
                                    Same as shipping
                                </span>
                            ) : (
                                formatAddress(order.billing_address)
                            )}
                        </SideSection>
                    </Panel>
                    <Panel title="Integrations">
                        <SideSection title="Omni">
                            {omniTime !== null ? (
                                <>
                                    <span className="order-show-inline">
                                        <Status variant="success">
                                            Imported
                                        </Status>
                                        <span
                                            className="order-show-muted"
                                            title={formatTimestamp(omniTime)}
                                        >
                                            {formatDate(omniTime)}
                                        </span>
                                    </span>
                                    {order.meta?.omni_sale_identifier ? (
                                        <span className="order-show-detail">
                                            {String(
                                                order.meta.omni_sale_identifier
                                            )}
                                        </span>
                                    ) : null}
                                </>
                            ) : order.paid ? (
                                <Status variant="warning">Not imported</Status>
                            ) : (
                                <span className="order-show-muted">
                                    Waiting payment
                                </span>
                            )}
                        </SideSection>
                        <SideSection
                            title={store ? "Store pickup" : "Delivery"}
                        >
                            {store ? (
                                <>
                                    <span>{store}</span>
                                    {pickup && (
                                        <span className="order-show-inline">
                                            <Status
                                                variant={
                                                    formatPickupStatus(
                                                        pickup
                                                    )[1]
                                                }
                                            >
                                                {formatPickupStatus(pickup)[0]}
                                            </Status>
                                            <Link to={`/pickups/${pickup.id}`}>
                                                Open pickup
                                            </Link>
                                        </span>
                                    )}
                                </>
                            ) : (
                                <>
                                    <span>CTT</span>
                                    {tracking && (
                                        <span className="order-show-detail">
                                            {tracking}
                                        </span>
                                    )}
                                </>
                            )}
                        </SideSection>
                        <SideSection title="Inventory">
                            {order.inventory_decremented ? (
                                <Status variant="success">Decremented</Status>
                            ) : (
                                <span className="order-show-muted">
                                    Not decremented yet
                                </span>
                            )}
                        </SideSection>
                    </Panel>
                </div>
            </div>
        </div>
    );
};
