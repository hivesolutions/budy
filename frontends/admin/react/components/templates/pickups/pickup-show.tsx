import React, { FC, FormEvent, ReactNode, useEffect, useState } from "react";
import { useLocation, useParams } from "react-router-dom";
import { arrowBackOutline, closeCircleOutline } from "ionicons/icons";

import { useAPI } from "../../../hooks";
import {
    PickupAction,
    PickupDetail,
    PickupItem,
    Store
} from "../../../api/budy";
import { Button, Icon, Link, Status, TextInput } from "../../atoms";
import {
    ConfirmDialog,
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
    CHANNELS,
    formatDate,
    formatMoney,
    formatPickupStatus,
    formatQuantity,
    formatShortDay,
    formatTimestamp,
    pickupDaysLeft,
    pickupMilestones,
    pickupNotices
} from "../../../utils";
import {
    PickupScanner,
    PrintNotice,
    PrintOutcome,
    printPickups
} from "./pickups-list";

import "./pickup-show.css";

/**
 * The statuses of the pickups that are done with, the ones that
 * have no next step.
 */
const CLOSED = ["collected", "expired", "canceled"];

/**
 * The notices shown once a pickup is opened by a scan, by what the
 * scan did to it.
 */
const SCAN_NOTICES = new Map<string, string>([
    ["received", "Parcel received, scanned at the store"],
    ["opened", "Opened by its scan"]
]);

/**
 * Builds the events of the timeline of a pickup, newest first, from
 * the changes of its status and the printing of its tag.
 */
export const pickupEvents = (pickup: PickupDetail): TimelineEvent[] => {
    const store = pickup.store.name;
    const source = pickup.source?.name;

    // only the channels that reach the customer tell that the code was sent,
    // as an event may have other handlers (e.g. the ones of other systems)
    const notice = pickupNotices(
        pickup.messages.filter(({ channel }) => CHANNELS.has(channel))
    ).find(({ name }) => name === "pickup.ready");
    const titles: Record<string, [string, string?, TimelineEvent["variant"]?]> =
        {
            to_source: ["Waiting for a source", "No shop holds every item"],
            to_dispatch: [`Sourced from ${source ?? "a shop"}`],
            in_transit: [
                `Dispatched by ${source ?? "the source"}`,
                pickup.transfer_code
                    ? `Omni transfer ${pickup.transfer_code}`
                    : "Carried without an Omni transfer",
                "info"
            ],
            at_store: [`Received at ${store}`, undefined, "info"],
            reserved: [`Reserved at ${store}`, "The items stay in the shop"],
            ready: [
                "Ready",
                notice
                    ? `The pickup code was sent by ${notice.channels}`
                    : "The pickup code was not sent to the customer",
                "success"
            ],
            collected: ["Collected", "Handed over with the code", "success"],
            expired: [
                "Expired",
                "Not collected in time, the items go back",
                "error"
            ],
            canceled: ["Canceled", undefined, "error"]
        };
    const events: (TimelineEvent & { at: number })[] = pickup.events.map(
        (event) => {
            const [title, detail, variant] = titles[event.status] ?? [
                event.status.replace(/_/g, " ")
            ];
            return {
                at: event.timestamp,
                time: formatDate(event.timestamp),
                title: title,
                detail: detail,
                variant: variant
            };
        }
    );
    if (pickup.print_date) {
        events.push({
            at: pickup.print_date,
            time: formatDate(pickup.print_date),
            title: "Tag printed",
            detail: "Through Colony Print"
        });
    }
    return events
        .sort((a, b) => b.at - a.at)
        .map(({ at: _at, ...event }) => event);
};

const SideSection: FC<{ title: string; children: ReactNode }> = ({
    title,
    children
}) => (
    <section className="pickup-show-section">
        <h3 className="pickup-show-section-title">{title}</h3>
        {children}
    </section>
);

const PickupPage: FC = () => {
    const api = useAPI();
    const { id } = useParams<{ id: string }>();
    const location = useLocation();
    const [pickup, setPickup] = useState<PickupDetail | null>(null);
    const [stores, setStores] = useState<Store[]>([]);
    const [error, setError] = useState<string | null>(null);
    const [failure, setFailure] = useState<string | null>(null);
    const [busy, setBusy] = useState<string | null>(null);
    const [outcome, setOutcome] = useState<PrintOutcome | null>(null);
    const [confirming, setConfirming] = useState<PickupAction | null>(null);
    const [code, setCode] = useState("");
    const [source, setSource] = useState("");
    const [loading, setLoading] = useState(true);

    // the list (with its filters) the pickup was opened from, if any,
    // and what its scan did to it (when opened by a scan)
    const state = location.state as { list?: string; scan?: string } | null;
    const list = state?.list;
    const scan = state?.scan;

    // the notice of the scan is shown until the pickup is changed by an
    // action, as it tells what the scan did (and not what came after it)
    const [scanned, setScanned] = useState(scan);

    useEffect(() => {
        if (!id) return;
        api.getPickup(id)
            .then(setPickup)
            .catch((err) =>
                setError(
                    err instanceof Error ? err.message : "Pickup not found"
                )
            )
            .finally(() => setLoading(false));
    }, [api, id]);

    useEffect(() => {
        if (pickup?.status !== "to_source") return;
        api.listStores()
            .then(setStores)
            .catch(() => setStores([]));
    }, [api, pickup?.status]);

    const back = (
        <Link to={list ?? "/pickups"} style={["pickup-show-back"]}>
            <Icon icon={arrowBackOutline} size="sm" />
            Store pickups
        </Link>
    );

    if (!pickup) {
        return (
            <div className="pickup-show">
                {back}
                <ContentHeader title="Store pickup" />
                {error ? (
                    <ErrorBox message={error} />
                ) : (
                    <DetailGrid fields={[]} loading={loading} />
                )}
            </div>
        );
    }

    // prints the tag of the pickup, then retrieved again as printed (with
    // the date of its print), whatever the outcome of the print
    const printTag = async () => {
        setOutcome(await printPickups(api, [pickup.id]));
        const data = await api.getPickup(pickup.id).catch(() => null);
        if (data) setPickup(data);
    };

    // runs an action of the pickup, keeping the pickup as it ends up
    // (or the reason it failed), a dispatch printing the tag of the
    // parcel right away, as it's packed with it
    const act = async (
        action: PickupAction,
        params: Record<string, unknown> = {}
    ) => {
        setBusy(action);
        setConfirming(null);
        setOutcome(null);
        setScanned(undefined);
        try {
            const data = await api.actPickup(pickup.id, action, params);
            setPickup(data);
            setFailure(null);
            setCode("");
            if (action === "dispatch") await printTag();
        } catch (err) {
            setFailure(err instanceof Error ? err.message : "Request failed");
        }
        setBusy(null);
    };
    const print = async () => {
        setBusy("print");
        await printTag();
        setBusy(null);
    };
    const onConfirm = (event: FormEvent) => {
        event.preventDefault();
        act("confirm", { code: code.trim() });
    };

    const now = pickup.time;
    const [label, variant] = formatPickupStatus(pickup);
    const customer = pickup.order.customer || pickup.order.email || "-";
    const store = pickup.store.name;
    const from = pickup.source?.name;
    const daysLeft = pickupDaysLeft(pickup, now);
    const active = !CLOSED.includes(pickup.status);
    const pdfUrl = api.tagsPdfUrl([pickup.id]);
    const items = pickup.items;

    const step = (
        title: string,
        text: ReactNode,
        action: ReactNode
    ): ReactNode => (
        <Panel title={title} description={text}>
            <div className="pickup-show-step">{action}</div>
        </Panel>
    );
    const next: Record<string, ReactNode> = {
        to_source: step(
            "Assign a source",
            "No shop holds every item of the order, pick the one that sends them.",
            <form
                className="pickup-show-inline"
                onSubmit={(event) => {
                    event.preventDefault();
                    act("assign", { store: parseInt(source, 10) });
                }}
            >
                <select
                    className="pickup-show-select"
                    aria-label="Source store"
                    value={source}
                    onChange={(e) => setSource(e.target.value)}
                >
                    <option value="">Pick a shop</option>
                    {stores.map((store) => (
                        <option key={store.id} value={store.id}>
                            {store.name}
                        </option>
                    ))}
                </select>
                <Button
                    type="submit"
                    size="sm"
                    disabled={!source || busy !== null}
                >
                    Assign source
                </Button>
            </form>
        ),
        to_dispatch: step(
            `Dispatch from ${from ?? store}`,
            "Pack the items with the tag, then send the parcel to the pickup store.",
            <Button
                size="sm"
                loading={busy === "dispatch"}
                disabled={busy !== null}
                onClick={() => act("dispatch")}
            >
                Dispatch and print
            </Button>
        ),
        in_transit: step(
            `Receive at ${store}`,
            "Scan the tag of the parcel once it arrives, or receive it here.",
            <Button
                size="sm"
                loading={busy === "receive"}
                disabled={busy !== null}
                onClick={() => act("receive")}
            >
                Receive
            </Button>
        ),
        to_prepare: step(
            "Prepare the pickup",
            "Once the items are at the counter, the customer gets the pickup code.",
            <Button
                size="sm"
                loading={busy === "ready"}
                disabled={busy !== null}
                onClick={() => act("ready")}
            >
                Mark ready
            </Button>
        ),
        ready: step(
            `Hand over to ${customer}`,
            "The 6 digit code the customer got by email or SMS. A wrong code never hands over.",
            <form className="pickup-show-inline" onSubmit={onConfirm}>
                <TextInput
                    aria-label="Pickup code"
                    inputMode="numeric"
                    autoComplete="off"
                    placeholder="000000"
                    value={code}
                    onChange={(e) => setCode(e.target.value)}
                    style={["pickup-show-code"]}
                />
                <Button
                    type="submit"
                    size="sm"
                    loading={busy === "confirm"}
                    disabled={!code.trim() || busy !== null}
                >
                    Confirm pickup
                </Button>
            </form>
        )
    };

    return (
        <div className="pickup-show">
            {back}
            <ContentHeader
                title={pickup.order.reference}
                meta={<Status variant={variant}>{label}</Status>}
                description={[
                    customer,
                    `${formatQuantity(pickup.order.quantity ?? 0)} ${
                        pickup.order.quantity === 1 ? "item" : "items"
                    }`,
                    formatMoney(pickup.order.total, pickup.order.currency),
                    pickup.mode === "reserve"
                        ? `reserved at ${store}`
                        : `pickup at ${store}`
                ].join(" · ")}
                actions={
                    <>
                        <PickupScanner list={list} />
                        {pickup.status === "ready" && (
                            <Button
                                variant="secondary"
                                size="sm"
                                loading={busy === "remind"}
                                disabled={busy !== null}
                                onClick={() => act("remind")}
                            >
                                Send reminder
                            </Button>
                        )}
                        {active && (
                            <Button
                                variant="secondary"
                                size="sm"
                                disabled={busy !== null}
                                onClick={() => setConfirming("cancel")}
                            >
                                Cancel pickup
                            </Button>
                        )}
                    </>
                }
            />
            {scanned && SCAN_NOTICES.has(scanned) && (
                <div className="pickup-show-notice" role="status">
                    {SCAN_NOTICES.get(scanned)}
                </div>
            )}
            {failure && <ErrorBox message={failure} />}
            {outcome && <PrintNotice outcome={outcome} pdfUrl={pdfUrl} />}
            <ol className="pickup-show-milestones" aria-label="Progress">
                {pickupMilestones(pickup).map((milestone) => (
                    <li
                        key={milestone.label}
                        className={[
                            "pickup-show-milestone",
                            milestone.done ? "pickup-show-milestone-done" : "",
                            milestone.current
                                ? "pickup-show-milestone-current"
                                : ""
                        ]
                            .filter(Boolean)
                            .join(" ")}
                    >
                        <span className="pickup-show-milestone-label">
                            {milestone.label}
                        </span>
                        <span
                            className="pickup-show-milestone-time"
                            title={
                                milestone.time
                                    ? formatTimestamp(milestone.time)
                                    : undefined
                            }
                        >
                            {milestone.time
                                ? formatDate(milestone.time)
                                : milestone.label === "Collected" &&
                                    pickup.deadline &&
                                    active
                                  ? `by ${formatShortDay(pickup.deadline)}`
                                  : "–"}
                        </span>
                    </li>
                ))}
            </ol>
            <div className="pickup-show-columns">
                <div className="pickup-show-main">
                    {pickup.stage && next[pickup.stage]}
                    {pickup.status === "ready" && daysLeft !== null && (
                        <div
                            className={
                                pickup.overdue
                                    ? "pickup-show-deadline pickup-show-deadline-overdue"
                                    : "pickup-show-deadline"
                            }
                        >
                            <span>
                                Collect by{" "}
                                <strong>
                                    {formatShortDay(pickup.deadline as number)}
                                </strong>
                                {" · "}
                                {pickup.overdue
                                    ? "past the deadline"
                                    : daysLeft === 0
                                      ? "last day"
                                      : `${daysLeft} ${
                                            daysLeft === 1 ? "day" : "days"
                                        } left`}
                            </span>
                            {pickup.overdue && (
                                <Button
                                    variant="danger"
                                    size="sm"
                                    disabled={busy !== null}
                                    onClick={() => setConfirming("expire")}
                                >
                                    Expire
                                </Button>
                            )}
                        </div>
                    )}
                    <DataTable
                        header={
                            <PanelHeader
                                title="Items"
                                description="stock now, from Omni"
                            />
                        }
                        columns={[
                            {
                                key: "product",
                                header: "Product",
                                render: (item: PickupItem) => (
                                    <span className="pickup-show-product">
                                        <span className="pickup-show-product-name">
                                            {item.description || "-"}
                                        </span>
                                        <span className="pickup-show-detail">
                                            {[
                                                item.sku,
                                                item.size && `size ${item.size}`
                                            ]
                                                .filter(Boolean)
                                                .join(" · ")}
                                        </span>
                                    </span>
                                )
                            },
                            {
                                key: "quantity",
                                header: "Qty",
                                align: "right" as const,
                                render: (item: PickupItem) =>
                                    formatQuantity(item.quantity)
                            },
                            {
                                key: "here",
                                header: `Here (${store})`,
                                align: "right" as const,
                                render: (item: PickupItem) =>
                                    item.stock_here ?? "–"
                            },
                            ...(from && from !== store
                                ? [
                                      {
                                          key: "source",
                                          header: `Source (${from})`,
                                          align: "right" as const,
                                          render: (item: PickupItem) =>
                                              item.stock_source ?? "–"
                                      }
                                  ]
                                : [])
                        ]}
                        data={items}
                        emptyMessage="No items in this pickup"
                    />
                    <Panel title="Tracking events">
                        <Timeline events={pickupEvents(pickup)} />
                    </Panel>
                </div>
                <div className="pickup-show-side">
                    <Panel title="Transfer">
                        <SideSection title="Route">
                            {pickup.mode === "reserve"
                                ? `Reserved at ${store}`
                                : from
                                  ? `${from} → ${store}`
                                  : `To ${store}, no source yet`}
                        </SideSection>
                        {pickup.transfer_code ? (
                            <>
                                <SideSection title="Omni transfer">
                                    <span className="pickup-show-mono">
                                        {pickup.transfer_code}
                                    </span>
                                </SideSection>
                                <SideSection title="Transport slip">
                                    {pickup.transport_slip ? (
                                        <>
                                            <span className="pickup-show-mono">
                                                {pickup.transport_slip}
                                            </span>
                                            <span className="pickup-show-detail">
                                                ATCUD {pickup.atcud}
                                            </span>
                                        </>
                                    ) : (
                                        <span className="pickup-show-inline">
                                            <span className="pickup-show-muted">
                                                Not issued yet
                                            </span>
                                            <Button
                                                variant="secondary"
                                                size="sm"
                                                loading={busy === "sync"}
                                                disabled={busy !== null}
                                                onClick={() => act("sync")}
                                            >
                                                Sync
                                            </Button>
                                        </span>
                                    )}
                                </SideSection>
                            </>
                        ) : (
                            pickup.dispatch_date && (
                                <SideSection title="Omni transfer">
                                    <span className="pickup-show-muted">
                                        Carried without an Omni transfer
                                    </span>
                                </SideSection>
                            )
                        )}
                    </Panel>
                    <Panel title="Tag">
                        <SideSection title="Label">
                            <span className="pickup-show-muted">
                                {pickup.print_date
                                    ? `Printed ${formatDate(pickup.print_date)}`
                                    : "Not printed yet"}
                            </span>
                            <span className="pickup-show-inline">
                                {pickup.printer ? (
                                    <Button
                                        variant="secondary"
                                        size="sm"
                                        loading={busy === "print"}
                                        disabled={busy !== null}
                                        onClick={print}
                                    >
                                        {pickup.print_date
                                            ? "Print again"
                                            : "Print"}
                                    </Button>
                                ) : (
                                    <span className="pickup-show-detail">
                                        No label printer for this shop
                                    </span>
                                )}
                                <a
                                    className="button button-secondary button-sm"
                                    href={pdfUrl}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                >
                                    PDF
                                </a>
                            </span>
                        </SideSection>
                    </Panel>
                    <Panel title="Customer">
                        <SideSection title="Contact">
                            <span className="pickup-show-contact">
                                {customer}
                            </span>
                            {pickup.order.customer && pickup.order.email && (
                                <span className="pickup-show-detail">
                                    {pickup.order.email}
                                </span>
                            )}
                            {pickup.phone && (
                                <span className="pickup-show-detail">
                                    {pickup.phone}
                                </span>
                            )}
                        </SideSection>
                        <SideSection title="Notified">
                            {pickup.messages.length ? (
                                pickupNotices(pickup.messages).map((notice) => (
                                    <span key={`${notice.name}:${notice.time}`}>
                                        {notice.label}
                                        <span className="pickup-show-detail">
                                            {notice.channels} ·{" "}
                                            {formatDate(notice.time)}
                                        </span>
                                    </span>
                                ))
                            ) : (
                                <span className="pickup-show-muted">
                                    Nothing sent yet
                                </span>
                            )}
                        </SideSection>
                        <SideSection title="Order">
                            <Link to={`/orders/${pickup.order.id}`}>
                                {pickup.order.reference}
                            </Link>
                        </SideSection>
                    </Panel>
                </div>
            </div>
            {confirming && (
                <ConfirmDialog
                    title={
                        confirming === "cancel"
                            ? "Cancel this pickup?"
                            : "Expire this pickup?"
                    }
                    message={
                        confirming === "cancel"
                            ? "The order is canceled and flagged to be refunded by hand, its items going back to their shop if already sent."
                            : "The order is canceled and flagged to be refunded by hand, its items going back to their shop."
                    }
                    confirmLabel={
                        confirming === "cancel" ? "Cancel pickup" : "Expire"
                    }
                    icon={closeCircleOutline}
                    onConfirm={() => act(confirming)}
                    onCancel={() => setConfirming(null)}
                />
            )}
        </div>
    );
};

/**
 * The page of a pickup, started over at every visit to it (e.g. by the
 * scan of another pickup, or of the one that is open), so that nothing
 * of the previous visit reaches the next one (e.g. an open confirmation,
 * a code typed by hand or an action that is still running).
 */
export const PickupShow: FC = () => {
    const location = useLocation();
    return <PickupPage key={location.key} />;
};
