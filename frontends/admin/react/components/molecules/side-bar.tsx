import React, {
    FC,
    ReactNode,
    useCallback,
    useContext,
    useEffect,
    useMemo,
    useRef,
    useState
} from "react";
import { useLocation } from "react-router-dom";
import {
    homeOutline,
    logOutOutline,
    receiptOutline,
    storefrontOutline
} from "ionicons/icons";

import { useAPI, useLogout } from "../../hooks";
import { DataContext } from "../../contexts";
import { Icon, Link, Logo } from "../atoms";
import { findOrderTab } from "../../utils";
import { ConfirmDialog } from "./confirm-dialog";

import "./side-bar.css";

interface SideBarItem {
    label: string;
    path: string;
    icon: string;
}

interface SideBarGroup {
    label?: string;
    items: SideBarItem[];
}

interface SideBarProps {
    open?: boolean;
    onClose?: () => void;
}

const GROUPS: SideBarGroup[] = [
    {
        items: [{ label: "Home", path: "/", icon: homeOutline }]
    },
    {
        label: "Store",
        items: [
            { label: "Orders", path: "/orders", icon: receiptOutline },
            {
                label: "Store pickups",
                path: "/pickups",
                icon: storefrontOutline
            }
        ]
    }
];

/**
 * The tabs of the orders that need action, counted in the badge
 * of the orders: the ones to invoice and the ones to ship.
 */
const ORDERS_ACTION = [findOrderTab("invoice"), findOrderTab("ship")];

export const SideBar: FC<SideBarProps> = ({ open, onClose }) => {
    const api = useAPI();
    const location = useLocation();
    const { username } = useContext(DataContext);
    const [healthy, setHealthy] = useState<boolean | null>(null);
    const [orders, setOrders] = useState<number | null>(null);
    const [pickups, setPickups] = useState<number | null>(null);

    // keeps the number of the navigation whose status is retrieved, so
    // that the status of a navigation (or of a side bar) that is gone
    // is ignored once retrieved, instead of replacing the current one
    const navigation = useRef(0);

    // the health of the API is the one of its (public) ping, the
    // count of the orders requires the session, so that an expired
    // session is not shown as an unreachable server
    const fetchStatus = useCallback(async () => {
        const current = navigation.current;
        const [pingData, pickupsData, ...counts] = await Promise.all([
            api.ping().catch(() => null),
            api.countPickups().catch(() => null),
            ...ORDERS_ACTION.map((tab) =>
                api.countOrders({ filters: tab.filters }).catch(() => null)
            )
        ]);
        if (navigation.current !== current) return;
        setHealthy(pingData !== null);
        setPickups(pickupsData ? pickupsData.active : null);
        setOrders(
            counts.every((count) => count !== null)
                ? counts.reduce((total, count) => total + count, 0)
                : null
        );
    }, [api]);

    // refreshes the status on every navigation, so that the count
    // of the orders follows the ones shown in the pages
    useEffect(() => {
        fetchStatus();
        return () => {
            navigation.current++;
        };
    }, [fetchStatus, location.pathname]);

    const badges = useMemo(() => {
        const badges = new Map<string, ReactNode>();
        if (orders) {
            badges.set(
                "/orders",
                <span
                    className="side-bar-badge"
                    title={`${orders} orders to invoice or ship`}
                >
                    {orders}
                </span>
            );
        }
        if (pickups) {
            badges.set(
                "/pickups",
                <span
                    className="side-bar-badge"
                    title={`${pickups} store pickups that need action`}
                >
                    {pickups}
                </span>
            );
        }
        return badges;
    }, [orders, pickups]);

    const classes = useMemo(
        () =>
            ["side-bar", open ? "side-bar-open" : ""]
                .filter(Boolean)
                .join(" "),
        [open]
    );
    const session = [username, getHost(api.baseUrl)]
        .filter(Boolean)
        .join(" · ");

    return (
        <nav className={classes} aria-label="Main">
            <div className="side-bar-brand">
                <Logo height={20} />
                {session && (
                    <span className="side-bar-session">{session}</span>
                )}
            </div>
            {GROUPS.map((group, index) => (
                <div key={group.label ?? index} className="side-bar-group">
                    {group.label && (
                        <span className="side-bar-group-label">
                            {group.label}
                        </span>
                    )}
                    <ul className="side-bar-list">
                        {group.items.map((item) => (
                            <SideBarLink
                                key={item.path}
                                item={item}
                                badge={badges.get(item.path)}
                                active={
                                    item.path === "/"
                                        ? location.pathname === "/"
                                        : location.pathname.startsWith(
                                              item.path
                                          )
                                }
                                onClick={onClose}
                            />
                        ))}
                    </ul>
                </div>
            ))}
            <SideBarFooter healthy={healthy} />
        </nav>
    );
};

const SideBarLink: FC<{
    item: SideBarItem;
    active: boolean;
    badge?: ReactNode;
    onClick?: () => void;
}> = ({ item, active, badge, onClick }) => {
    const classes = useMemo(
        () =>
            ["side-bar-link", active ? "side-bar-link-active" : ""]
                .filter(Boolean)
                .join(" "),
        [active]
    );
    return (
        <li>
            <Link
                to={item.path}
                style={[classes]}
                onClick={onClick}
                aria-current={active ? "page" : undefined}
            >
                <Icon icon={item.icon} />
                {item.label}
                {badge}
            </Link>
        </li>
    );
};

const SideBarFooter: FC<{
    healthy: boolean | null;
}> = ({ healthy }) => {
    const logout = useLogout();
    const { username } = useContext(DataContext);
    const [confirming, setConfirming] = useState(false);

    const status =
        healthy === null
            ? "loading"
            : healthy
              ? "healthy"
              : "unreachable";

    return (
        <div className="side-bar-footer">
            <div className="side-bar-status">
                <span className="side-bar-status-label">
                    <span
                        className={`side-bar-status-dot side-bar-status-${status}`}
                    />
                    {healthy === null
                        ? "Connecting"
                        : healthy
                          ? "API healthy"
                          : "API unreachable"}
                </span>
            </div>
            {username && (
                <div className="side-bar-user">
                    <span className="side-bar-avatar" aria-hidden="true">
                        {username.slice(0, 2).toUpperCase()}
                    </span>
                    <span className="side-bar-user-name">{username}</span>
                    <button
                        className="side-bar-logout"
                        type="button"
                        onClick={() => setConfirming(true)}
                        aria-label="Log out"
                    >
                        <Icon icon={logOutOutline} />
                    </button>
                </div>
            )}
            {confirming && (
                <ConfirmDialog
                    title="Log out of Budy?"
                    message={`You're signed in as ${username}. You'll need to sign in again to manage the orders of the store.`}
                    confirmLabel="Log out"
                    icon={logOutOutline}
                    onConfirm={() => {
                        setConfirming(false);
                        logout();
                    }}
                    onCancel={() => setConfirming(false)}
                />
            )}
        </div>
    );
};

/**
 * Retrieves the host of the server of the API, the one serving the
 * admin when it's served from the same origin (no base URL).
 */
const getHost = (baseUrl: string): string => {
    if (!baseUrl) return window.location.host;
    try {
        return new URL(baseUrl).host;
    } catch {
        return baseUrl;
    }
};
