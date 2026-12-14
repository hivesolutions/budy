import React, { FC, ReactNode, useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
    cardOutline,
    cubeOutline,
    documentTextOutline,
    gitNetworkOutline,
    personOutline
} from "ionicons/icons";

import { useAPI } from "../../../hooks";
import { Address, Order, OrderLine, Product } from "../../../api/budy";
import { Button, Status, Tag, Text } from "../../atoms";
import {
    ContentHeader,
    DataTable,
    DetailGrid,
    ErrorBox,
    PanelHeader
} from "../../molecules";
import {
    formatMoney,
    formatQuantity,
    formatTimestamp,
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
        [address.first_name, address.last_name].filter(Boolean).join(" "),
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

const lineProduct = (line: OrderLine): Product | null =>
    line.product && typeof line.product === "object" ? line.product : null;

export const OrderShow: FC = () => {
    const api = useAPI();
    const { id } = useParams<{ id: string }>();
    const navigate = useNavigate();
    const [order, setOrder] = useState<Order | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [loading, setLoading] = useState(true);

    const fetchOrder = useCallback(async () => {
        if (!id) return;
        setLoading(true);
        setError(null);
        try {
            setOrder(await api.getOrder(id));
        } catch (err) {
            setOrder(null);
            setError(err instanceof Error ? err.message : "Order not found");
        } finally {
            setLoading(false);
        }
    }, [api, id]);

    useEffect(() => {
        fetchOrder();
    }, [fetchOrder]);

    const back = (
        <Button
            variant="secondary"
            size="sm"
            onClick={() => navigate("/orders")}
        >
            Back to Orders
        </Button>
    );

    if (!order) {
        return (
            <div className="order-show">
                <ContentHeader title="Order" actions={back} />
                {error ? (
                    <ErrorBox message={error} />
                ) : (
                    <DetailGrid fields={[]} loading={loading} />
                )}
            </div>
        );
    }

    const store = orderStore(order);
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

    return (
        <div className="order-show">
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
                    formatTimestamp(order.date ?? order.created),
                    order.email,
                    formatMoney(order.total, order.currency)
                ]
                    .filter(Boolean)
                    .join(" · ")}
                actions={back}
            />
            <div className="order-show-columns">
                <div className="order-show-main">
                    <DataTable
                        header={
                            <PanelHeader
                                title={(store && pickupTitle) || title}
                                icon={cubeOutline}
                                actions={
                                    store
                                        ? `Store pickup at ${store}`
                                        : order.tracking_number
                                          ? `CTT · ${order.tracking_number}`
                                          : undefined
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
                                            <span>
                                                {product?.short_description ||
                                                    "-"}
                                            </span>
                                            <span className="order-show-detail">
                                                {[
                                                    product?.product_id,
                                                    line.size_s
                                                ]
                                                    .filter(Boolean)
                                                    .join(" · ")}
                                            </span>
                                        </span>
                                    );
                                }
                            },
                            {
                                key: "price",
                                header: "Price",
                                render: (line: OrderLine) =>
                                    formatMoney(
                                        line.price,
                                        line.currency ?? order.currency
                                    )
                            },
                            {
                                key: "quantity",
                                header: "Qty",
                                render: (line: OrderLine) =>
                                    formatQuantity(line.quantity)
                            },
                            {
                                key: "total",
                                header: "Total",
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
                    <DetailGrid
                        header={
                            <PanelHeader
                                title="Payment"
                                icon={cardOutline}
                                actions={
                                    order.paid
                                        ? method
                                            ? `Paid by ${method}`
                                            : "Paid"
                                        : "Not paid"
                                }
                            />
                        }
                        fields={[
                            {
                                label: `Subtotal · ${formatQuantity(
                                    order.quantity ?? 0
                                )} items`,
                                value: formatMoney(
                                    order.sub_total,
                                    order.currency
                                )
                            },
                            ...(order.discount
                                ? [
                                      {
                                          label: "Discount",
                                          value: formatMoney(
                                              -order.discount,
                                              order.currency
                                          )
                                      }
                                  ]
                                : []),
                            {
                                label: "Shipping",
                                value: order.shipping_cost
                                    ? formatMoney(
                                          order.shipping_cost,
                                          order.currency
                                      )
                                    : store
                                      ? "Free (store pickup)"
                                      : "Free"
                            },
                            {
                                label: "Taxes",
                                value: formatMoney(order.taxes, order.currency)
                            },
                            {
                                label: "Total",
                                value: (
                                    <strong>
                                        {formatMoney(
                                            order.total,
                                            order.currency
                                        )}
                                    </strong>
                                )
                            }
                        ]}
                    />
                </div>
                <div className="order-show-side">
                    <DetailGrid
                        header={
                            <PanelHeader
                                title="Notes"
                                icon={documentTextOutline}
                            />
                        }
                        fields={[
                            {
                                label: "Customer",
                                value: order.notes || (
                                    <Text variant="secondary">
                                        No notes from the customer
                                    </Text>
                                )
                            },
                            {
                                label: "Gift",
                                value:
                                    order.gift_wrap || order.gift_slip ? (
                                        <span className="order-show-tags">
                                            {order.gift_wrap && (
                                                <Tag>Gift wrap</Tag>
                                            )}
                                            {order.gift_slip && (
                                                <Tag>Gift slip</Tag>
                                            )}
                                        </span>
                                    ) : (
                                        "-"
                                    )
                            }
                        ]}
                    />
                    <DetailGrid
                        header={
                            <PanelHeader
                                title="Customer"
                                icon={personOutline}
                            />
                        }
                        fields={[
                            { label: "Email", value: order.email || "-" },
                            {
                                label: "Account",
                                value: account ? account.username : "Guest"
                            },
                            store
                                ? { label: "Pickup", value: store }
                                : {
                                      label: "Shipping address",
                                      value: formatAddress(
                                          order.shipping_address
                                      )
                                  },
                            {
                                label: "Billing address",
                                value: formatAddress(order.billing_address)
                            }
                        ]}
                    />
                    <DetailGrid
                        header={
                            <PanelHeader
                                title="Integrations"
                                icon={gitNetworkOutline}
                            />
                        }
                        fields={[
                            {
                                label: "Omni",
                                value:
                                    omniTime !== null ? (
                                        <span className="order-show-stack">
                                            <Status variant="success">
                                                Imported
                                            </Status>
                                            <span className="order-show-detail">
                                                {[
                                                    order.meta
                                                        ?.omni_sale_identifier,
                                                    formatTimestamp(omniTime)
                                                ]
                                                    .filter(Boolean)
                                                    .join(" · ")}
                                            </span>
                                        </span>
                                    ) : order.paid ? (
                                        <Status variant="warning">
                                            Not imported
                                        </Status>
                                    ) : (
                                        "-"
                                    )
                            },
                            {
                                label: "Delivery",
                                value: store ? "Store pickup" : "CTT"
                            },
                            {
                                label: "Tracking",
                                value:
                                    order.tracking_number && trackingUrl ? (
                                        <a
                                            href={trackingUrl}
                                            target="_blank"
                                            rel="noopener noreferrer"
                                        >
                                            {order.tracking_number}
                                        </a>
                                    ) : (
                                        order.tracking_number || "-"
                                    )
                            }
                        ]}
                    />
                </div>
            </div>
        </div>
    );
};
