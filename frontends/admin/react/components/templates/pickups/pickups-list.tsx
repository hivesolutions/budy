import React, {
    FC,
    FormEvent,
    useEffect,
    useMemo,
    useRef,
    useState
} from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
    barcodeOutline,
    chevronBackOutline,
    chevronForwardOutline,
    printOutline,
    searchOutline
} from "ionicons/icons";

import { useAPI, useScan } from "../../../hooks";
import {
    BudyAPI,
    Pickup,
    PickupCounts,
    PickupList,
    PrintResult,
    Store
} from "../../../api/budy";
import { Button, Card, Icon, Link, Status, TextInput } from "../../atoms";
import {
    ContentHeader,
    DataTable,
    ErrorBox,
    FilterTabs
} from "../../molecules";
import {
    BOARD_STAGES,
    PICKUP_TABS,
    PickupTab,
    findPickupTab,
    formatCount,
    formatMoney,
    formatPickupStatus,
    formatQuantity,
    pickupRoute,
    pickupWaiting
} from "../../../utils";
import { SEARCH_DELAY, parsePage } from "../orders/orders-list";

import "./pickups-list.css";

/**
 * The number of pickups shown in each page of the lists of the
 * stages, as the orders are.
 */
export const PAGE_SIZE = 25;

/**
 * The number of pickups shown in each column of the board, the
 * oldest ones of the stage, the others being in its tab.
 */
export const BOARD_SIZE = 5;

/**
 * The outcome of the printing of the tags of some pickups, the
 * ones printed by the label printers of the stores and the ones
 * that couldn't be printed (e.g. as their store has no printer),
 * to be printed from their PDF instead.
 */
export interface PrintOutcome {
    printed: number[];
    failed: PrintResult[];
}

/**
 * Prints the tags of the pickups through Colony Print, the request
 * failing as a whole (e.g. as the server is unreachable) being the
 * failure of every tag, so that all of them fall back to the PDF.
 */
export const printPickups = async (
    api: Pick<BudyAPI, "printTags">,
    ids: number[]
): Promise<PrintOutcome> => {
    const results = await api.printTags(ids).catch((err) =>
        ids.map((id) => ({
            id: id,
            printed: false,
            message: err instanceof Error ? err.message : "Request failed"
        }))
    );
    return {
        printed: results
            .filter((result) => result.printed)
            .map((result) => result.id),
        failed: results.filter((result) => !result.printed)
    };
};

/**
 * Shows the outcome of the printing of the tags, the ones that
 * couldn't be printed with the reason and the link to their PDF.
 */
export const PrintNotice: FC<{ outcome: PrintOutcome; pdfUrl: string }> = ({
    outcome,
    pdfUrl
}) => {
    const printed = outcome.printed.length;
    const failed = outcome.failed.length;
    const reasons = Array.from(
        new Set(outcome.failed.map((result) => result.message).filter(Boolean))
    );
    return (
        <div
            className={
                failed
                    ? "pickups-list-notice pickups-list-notice-warning"
                    : "pickups-list-notice"
            }
            role="status"
        >
            <Icon icon={printOutline} size="sm" />
            <span>
                {printed > 0 &&
                    `${printed} ${printed === 1 ? "tag" : "tags"} sent to the label printer. `}
                {failed > 0 && (
                    <>
                        {`${failed} ${failed === 1 ? "tag" : "tags"} not printed`}
                        {reasons.length ? ` (${reasons.join(", ")})` : ""}
                        {", "}
                        <a
                            href={pdfUrl}
                            target="_blank"
                            rel="noopener noreferrer"
                        >
                            print from the PDF
                        </a>
                    </>
                )}
            </span>
        </div>
    );
};

/**
 * Opens the pickups of the barcodes scanned by the readers (or typed
 * by hand), the tag of a parcel in transit to the store being received
 * by its scan, the address of the list (with its filters) being the
 * one the page of the pickup goes back to, with the store the back
 * office is viewing as (the one that receives the parcels).
 */
export const PickupScanner: FC<{ list?: string }> = ({ list }) => {
    const api = useAPI();
    const navigate = useNavigate();
    const [typing, setTyping] = useState(false);
    const [code, setCode] = useState("");
    const [error, setError] = useState<string | null>(null);
    const filters = new URLSearchParams(list?.split("?")[1]);
    const store = parseInt(filters.get("store") || "", 10) || null;

    // keeps the number of the last scan, so that a scan that is not the
    // last one (or whose page was left meanwhile) opens no pickup
    const scan = useRef(0);
    useEffect(
        () => () => {
            scan.current++;
        },
        []
    );

    const open = async (barcode: string) => {
        const value = barcode.trim();
        if (!value) return;
        const current = ++scan.current;
        try {
            const result = await api.scanPickup(value, store);
            if (scan.current !== current) return;
            setError(null);
            setTyping(false);
            setCode("");
            navigate(`/pickups/${result.pickup.id}`, {
                state: { list: list, scan: result.action }
            });
        } catch (err) {
            if (scan.current !== current) return;
            setError(err instanceof Error ? err.message : "Scan failed");
        }
    };
    useScan(open);

    const onSubmit = (event: FormEvent) => {
        event.preventDefault();
        open(code);
    };

    return (
        <span className="pickups-list-scanner">
            {typing ? (
                <form className="pickups-list-code" onSubmit={onSubmit}>
                    <TextInput
                        autoFocus
                        aria-label="Barcode"
                        placeholder="Tag, order or transfer"
                        value={code}
                        onChange={(e) => setCode(e.target.value)}
                        style={["pickups-list-code-input"]}
                    />
                    <Button type="submit" size="sm">
                        Open
                    </Button>
                </form>
            ) : (
                <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => setTyping(true)}
                >
                    Type a code
                </Button>
            )}
            <span
                className="pickups-list-ready"
                title="Scan the barcode of a tag, an order or a transport slip"
            >
                <Icon icon={barcodeOutline} size="sm" />
                Scanner ready
            </span>
            {error && (
                <span className="pickups-list-scan-error" role="alert">
                    {error}
                </span>
            )}
        </span>
    );
};

/**
 * Builds the columns of a table of pickups, the selected ones
 * (by their identifier) being checked, the address of the list
 * (with its filters) being the one their pages go back to.
 */
export const pickupColumns = (
    now: number,
    selected: Set<number>,
    onSelect: (pickup: Pickup) => void,
    list?: string
) => [
    {
        key: "select",
        header: "",
        render: (pickup: Pickup) => (
            <input
                type="checkbox"
                aria-label={`Select ${pickup.order.reference}`}
                checked={selected.has(pickup.id)}
                onClick={(e) => e.stopPropagation()}
                onChange={() => onSelect(pickup)}
            />
        )
    },
    {
        key: "order",
        header: "Order",
        render: (pickup: Pickup) => (
            <Link
                to={`/pickups/${pickup.id}`}
                state={list === undefined ? undefined : { list: list }}
                style={["pickups-list-id"]}
            >
                {pickup.order.reference}
            </Link>
        )
    },
    {
        key: "customer",
        header: "Customer",
        render: (pickup: Pickup) => (
            <span className="pickups-list-stack">
                <span className="pickups-list-customer">
                    {pickup.order.customer || pickup.order.email || "-"}
                </span>
                {pickup.order.customer && pickup.order.email && (
                    <span className="pickups-list-detail">
                        {pickup.order.email}
                    </span>
                )}
            </span>
        )
    },
    {
        key: "route",
        header: "Route",
        render: (pickup: Pickup) => (
            <span className="pickups-list-stack">
                <span>{pickupRoute(pickup)}</span>
                {pickup.transfer_code && (
                    <span className="pickups-list-detail">
                        {pickup.transfer_code}
                    </span>
                )}
            </span>
        )
    },
    {
        key: "status",
        header: "Status",
        render: (pickup: Pickup) => {
            const [label, variant] = formatPickupStatus(pickup);
            return (
                <span className="pickups-list-stack">
                    <Status variant={variant}>{label}</Status>
                    <span className="pickups-list-detail">
                        {pickupWaiting(pickup, now)}
                    </span>
                </span>
            );
        }
    },
    {
        key: "quantity",
        header: "Items",
        align: "right" as const,
        render: (pickup: Pickup) => formatQuantity(pickup.order.quantity)
    },
    {
        key: "total",
        header: "Total",
        align: "right" as const,
        render: (pickup: Pickup) =>
            formatMoney(pickup.order.total, pickup.order.currency)
    }
];

/**
 * Runs an action on each of the pickups, one by one, the failure of
 * one of them not stopping the others, returning the pickups it was
 * run on and the failures, each one with the order of its pickup.
 */
export const runAll = async (
    pickups: Pickup[],
    run: (pickup: Pickup) => Promise<unknown>
): Promise<{ done: Pickup[]; failures: string[] }> => {
    const done: Pickup[] = [];
    const failures: string[] = [];
    for (const pickup of pickups) {
        try {
            await run(pickup);
            done.push(pickup);
        } catch (err) {
            const message =
                err instanceof Error ? err.message : "Request failed";
            failures.push(`${pickup.order.reference}: ${message}`);
        }
    }
    return { done: done, failures: failures };
};

export const PickupsList: FC = () => {
    const api = useAPI();
    const navigate = useNavigate();
    const [params, setParams] = useSearchParams();
    const [pickups, setPickups] = useState<Pickup[]>([]);
    const [board, setBoard] = useState<Map<string, PickupList>>(new Map());
    const [total, setTotal] = useState<number | null>(null);
    const [counts, setCounts] = useState<PickupCounts | null>(null);
    const [stores, setStores] = useState<Store[]>([]);
    const [selected, setSelected] = useState<Map<number, Pickup>>(new Map());
    const [outcome, setOutcome] = useState<PrintOutcome | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [failure, setFailure] = useState<string | null>(null);
    const [loading, setLoading] = useState(true);
    const [busy, setBusy] = useState(false);
    const [refresh, setRefresh] = useState(0);

    // the tab, the search, the page and the store (the one viewed as)
    // are kept in the address of the page, as the ones of the orders
    const tab = findPickupTab(params.get("tab"));
    const query = params.get("query") || "";
    const search = query.trim();
    const page = parsePage(params.get("page"));
    const store = parseInt(params.get("store") || "", 10) || null;
    const list = `/pickups${params.toString() ? `?${params}` : ""}`;
    const setFilters = (
        tab: PickupTab,
        query: string,
        page = 1,
        viewing = store
    ) =>
        setParams(
            {
                ...(tab === "board" ? {} : { tab: tab }),
                ...(query ? { query: query } : {}),
                ...(page > 1 ? { page: String(page) } : {}),
                ...(viewing ? { store: String(viewing) } : {})
            },
            { replace: true }
        );

    // keeps the numbers of the last fetches of the pickups and of their
    // counts, so that the ones of a fetch that is not the last one are
    // ignored
    const fetch = useRef(0);
    const count = useRef(0);

    useEffect(() => {
        api.listStores()
            .then(setStores)
            .catch(() => setStores([]));
    }, [api]);

    useEffect(() => {
        const current = ++count.current;
        const onCounts = (counts: PickupCounts | null) => {
            if (count.current === current) setCounts(counts);
        };
        api.countPickups(store)
            .then(onCounts)
            .catch(() => onCounts(null));
    }, [api, store, refresh]);

    useEffect(() => {
        const current = ++fetch.current;
        setLoading(true);
        setSelected(new Map());
        const fetchPickups = async () => {
            let failure: string | null = null;
            const onError = (err: unknown) => {
                failure = err instanceof Error ? err.message : "Request failed";
                return { total: 0, pickups: [] } as PickupList;
            };
            if (tab.value === "board") {
                const columns = await Promise.all(
                    BOARD_STAGES.map((column) =>
                        api
                            .listPickups({
                                stage: column.stage,
                                query: search,
                                store: store,
                                limit: BOARD_SIZE
                            })
                            .catch(onError)
                    )
                );
                if (fetch.current !== current) return;
                setBoard(
                    new Map(
                        BOARD_STAGES.map((column, index) => [
                            column.stage,
                            columns[index]
                        ])
                    )
                );
            } else {
                const data = await api
                    .listPickups({
                        stage: tab.stage,
                        query: search,
                        store: store,
                        skip: (page - 1) * PAGE_SIZE,
                        limit: PAGE_SIZE
                    })
                    .catch(onError);
                if (fetch.current !== current) return;
                setPickups(data.pickups);
                setTotal(failure ? null : data.total);
            }
            setError(failure);
            setLoading(false);
        };

        // the search is only run once the typing stops, the other
        // changes (e.g. of the tab or the page) are run right away
        if (!search) {
            fetchPickups();
            return;
        }
        const timeout = setTimeout(fetchPickups, SEARCH_DELAY);
        return () => clearTimeout(timeout);
    }, [api, tab, search, page, store, refresh]);

    const now = Date.now() / 1000;
    const onSelect = (pickup: Pickup) =>
        setSelected((selected) => {
            const next = new Map(selected);
            if (next.has(pickup.id)) next.delete(pickup.id);
            else next.set(pickup.id, pickup);
            return next;
        });
    const ids = useMemo(() => new Set(selected.keys()), [selected]);
    const columns = useMemo(
        () => pickupColumns(now, ids, onSelect, list),
        [ids, list]
    );
    const pages =
        total === null ? page : Math.max(Math.ceil(total / PAGE_SIZE), 1);

    // a page past the last one (e.g. of an old link) is replaced by the
    // last one, once the number of pages is known
    useEffect(() => {
        if (!loading && tab.value !== "board" && page > pages) {
            setFilters(tab.value, query, pages);
        }
    }, [loading, page, pages]);

    // runs an action on the selected pickups, refreshing the pickups
    // (and their counts) once it's done, whatever its outcome, the
    // failures of the action being kept apart from the ones of the load
    const runSelected = async (action: (ids: number[]) => Promise<void>) => {
        setBusy(true);
        setOutcome(null);
        setFailure(null);
        try {
            await action(Array.from(selected.keys()));
        } finally {
            setBusy(false);
            setRefresh((refresh) => refresh + 1);
        }
    };
    const selection = Array.from(selected.values());
    const dispatchable = selection.filter(
        (pickup) => pickup.status === "to_dispatch"
    );
    const preparable = selection.filter((pickup) =>
        ["at_store", "reserved"].includes(pickup.status)
    );
    const dispatch = () =>
        runSelected(async () => {
            // only the parcels dispatched have their tags printed, as
            // the others are not to be packed
            const { done, failures } = await runAll(dispatchable, (pickup) =>
                api.actPickup(pickup.id, "dispatch")
            );
            if (failures.length) setFailure(failures.join(", "));
            if (!done.length) return;
            const ids = done.map((pickup) => pickup.id);
            setOutcome(await printPickups(api, ids));
        });
    const markReady = (pickups: Pickup[]) =>
        runSelected(async () => {
            const { failures } = await runAll(pickups, (pickup) =>
                api.actPickup(pickup.id, "ready")
            );
            if (failures.length) setFailure(failures.join(", "));
        });
    const print = () =>
        runSelected(async (ids) => setOutcome(await printPickups(api, ids)));

    const shop = counts?.shop ?? null;
    const description = counts
        ? `${formatCount(counts.active)} need action${
              shop ? ` at ${shop.name}` : ""
          }, oldest first`
        : "Store pickups run by budy, oldest first";
    const tabs = PICKUP_TABS.map((tab) => ({
        value: tab.value,
        label: tab.label,
        count: counts ? formatCount(counts[tab.count]) : undefined
    }));
    const from = pickups.length ? (page - 1) * PAGE_SIZE + 1 : 0;
    const to = (page - 1) * PAGE_SIZE + pickups.length;

    // the cards of the board can't be selected nor acted on while they're
    // being replaced (e.g. by the ones of another store)
    const card = (pickup: Pickup) => (
        <li
            key={pickup.id}
            className={
                selected.has(pickup.id)
                    ? "pickups-list-card pickups-list-card-selected"
                    : "pickups-list-card"
            }
        >
            <span className="pickups-list-card-head">
                <input
                    type="checkbox"
                    aria-label={`Select ${pickup.order.reference}`}
                    checked={selected.has(pickup.id)}
                    disabled={loading}
                    onChange={() => onSelect(pickup)}
                />
                <Link
                    to={`/pickups/${pickup.id}`}
                    state={{ list: list }}
                    style={["pickups-list-id"]}
                >
                    {pickup.order.reference}
                </Link>
                {pickup.overdue && <Status variant="error">Overdue</Status>}
            </span>
            <span className="pickups-list-customer">
                {pickup.order.customer || pickup.order.email || "-"}
            </span>
            <span className="pickups-list-detail">{pickupRoute(pickup)}</span>
            <span className="pickups-list-detail">
                {pickupWaiting(pickup, now)}
            </span>
            {pickup.stage === "to_source" && (
                <Link
                    to={`/pickups/${pickup.id}`}
                    state={{ list: list }}
                    style={["pickups-list-card-action"]}
                >
                    Assign source
                </Link>
            )}
            {pickup.stage === "to_prepare" && (
                <Button
                    variant="secondary"
                    size="sm"
                    disabled={busy || loading}
                    onClick={() => markReady([pickup])}
                >
                    Mark ready
                </Button>
            )}
        </li>
    );

    const filters = (
        <div className="pickups-list-filters">
            <FilterTabs
                label="Filter by stage"
                variant="underline"
                value={tab.value}
                onChange={(value) => setFilters(value, query)}
                tabs={tabs}
            />
            <span className="pickups-list-search">
                <Icon icon={searchOutline} size="sm" />
                <TextInput
                    type="search"
                    aria-label="Filter pickups"
                    placeholder="Order, email or transfer"
                    value={query}
                    onChange={(e) => setFilters(tab.value, e.target.value)}
                    style={["pickups-list-query"]}
                />
            </span>
        </div>
    );
    const bulk = (
        <span className="pickups-list-footer">
            <span>{formatCount(selection.length)} selected</span>
            <span className="pickups-list-bulk">
                {dispatchable.length > 0 && (
                    <Button size="sm" disabled={busy} onClick={dispatch}>
                        Dispatch and print
                    </Button>
                )}
                {preparable.length > 0 && (
                    <Button
                        variant="secondary"
                        size="sm"
                        disabled={busy}
                        onClick={() => markReady(preparable)}
                    >
                        Mark ready
                    </Button>
                )}
                <Button
                    variant="secondary"
                    size="sm"
                    disabled={busy}
                    onClick={print}
                >
                    Print tags
                </Button>
                <a
                    className="button button-secondary button-sm"
                    href={api.tagsPdfUrl(Array.from(selected.keys()))}
                    target="_blank"
                    rel="noopener noreferrer"
                >
                    PDF
                </a>
            </span>
        </span>
    );
    const pagination = (
        <span className="pickups-list-footer">
            <span>
                {pickups.length
                    ? `${formatCount(from)}–${formatCount(to)}`
                    : "0"}
                {total !== null && ` of ${formatCount(total)}`}
            </span>
            <span className="pickups-list-pages">
                <button
                    type="button"
                    className="pickups-list-page"
                    aria-label="Previous page"
                    disabled={page <= 1}
                    onClick={() => setFilters(tab.value, query, page - 1)}
                >
                    <Icon icon={chevronBackOutline} size="sm" />
                </button>
                <span>
                    {formatCount(page)} / {formatCount(pages)}
                </span>
                <button
                    type="button"
                    className="pickups-list-page"
                    aria-label="Next page"
                    disabled={
                        total === null
                            ? pickups.length < PAGE_SIZE
                            : page >= pages
                    }
                    onClick={() => setFilters(tab.value, query, page + 1)}
                >
                    <Icon icon={chevronForwardOutline} size="sm" />
                </button>
            </span>
        </span>
    );

    return (
        <div className="pickups-list">
            <ContentHeader
                title="Store pickups"
                description={description}
                actions={
                    <>
                        {shop ? (
                            <span className="pickups-list-viewing">
                                Viewing as <strong>{shop.name}</strong>
                            </span>
                        ) : (
                            <label className="pickups-list-viewing">
                                Viewing as
                                <select
                                    className="pickups-list-select"
                                    value={store ?? ""}
                                    onChange={(e) =>
                                        setFilters(
                                            tab.value,
                                            query,
                                            1,
                                            parseInt(e.target.value, 10) || null
                                        )
                                    }
                                >
                                    <option value="">All shops</option>
                                    {stores.map((store) => (
                                        <option key={store.id} value={store.id}>
                                            {store.name}
                                        </option>
                                    ))}
                                </select>
                            </label>
                        )}
                        <PickupScanner list={list} />
                    </>
                }
            />
            {error && (
                <ErrorBox message={`Couldn't load the pickups: ${error}`} />
            )}
            {failure && <ErrorBox message={failure} />}
            {outcome && (
                <PrintNotice
                    outcome={outcome}
                    pdfUrl={api.tagsPdfUrl(
                        outcome.failed.map((result) => result.id)
                    )}
                />
            )}
            {tab.value === "board" ? (
                <Card style={["data-table-card"]}>
                    {filters}
                    <div className="pickups-list-board">
                        {BOARD_STAGES.map((column) => {
                            const data = board.get(column.stage);
                            const more = data
                                ? data.total - data.pickups.length
                                : 0;
                            return (
                                <section
                                    key={column.stage}
                                    className="pickups-list-column"
                                    aria-label={column.label}
                                >
                                    <header className="pickups-list-column-head">
                                        <Status variant={column.variant}>
                                            {column.label}
                                        </Status>
                                        <span className="pickups-list-detail">
                                            {data
                                                ? formatCount(data.total)
                                                : ""}
                                        </span>
                                    </header>
                                    <ul className="pickups-list-cards">
                                        {data?.pickups.map(card)}
                                    </ul>
                                    {(!data || !data.total) && (
                                        <span className="pickups-list-none">
                                            {loading ? "Loading…" : "None"}
                                        </span>
                                    )}
                                    {more > 0 && (
                                        <button
                                            type="button"
                                            className="pickups-list-more"
                                            onClick={() =>
                                                setFilters(
                                                    column.stage as PickupTab,
                                                    query
                                                )
                                            }
                                        >
                                            {formatCount(more)} more
                                        </button>
                                    )}
                                </section>
                            );
                        })}
                    </div>
                    {selection.length > 0 && (
                        <div className="data-table-footer">{bulk}</div>
                    )}
                </Card>
            ) : (
                <DataTable
                    header={filters}
                    columns={columns}
                    data={pickups}
                    loading={loading}
                    emptyMessage="Nothing matches these filters"
                    onRowClick={(pickup) =>
                        navigate(`/pickups/${pickup.id}`, {
                            state: { list: list }
                        })
                    }
                    footer={selection.length ? bulk : pagination}
                />
            )}
        </div>
    );
};
