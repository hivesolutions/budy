import React, { FC, useCallback, useEffect, useState } from "react";
import {
    BrowserRouter,
    Routes,
    Route,
    Navigate,
    useLocation
} from "react-router-dom";

import { BudyAPI } from "./api/budy";
import { APIContext, DataContext } from "./contexts";
import { TopBar, SideBar, Content, ProtectedRoute } from "./components/molecules";
import { useAPI, useLogout } from "./hooks";
import { Login } from "./components/templates/login/login";
import { Home } from "./components/templates/home/home";
import { OrdersList } from "./components/templates/orders/orders-list";
import { OrderShow } from "./components/templates/orders/order-show";
import { PickupsList } from "./components/templates/pickups/pickups-list";
import { PickupShow } from "./components/templates/pickups/pickup-show";

import "./app.css";

export const App: FC = () => {
    const [api] = useState<BudyAPI>(
        () =>
            new BudyAPI({
                sessionId: localStorage.getItem("sessionId"),
                username: localStorage.getItem("username")
            })
    );
    const [username, setUsername] = useState<string | null>(
        localStorage.getItem("username")
    );

    return (
        <APIContext.Provider value={api}>
            <DataContext.Provider value={{ username, setUsername }}>
                <BrowserRouter
                    basename={
                        window.location.pathname.startsWith("/admin-ui")
                            ? "/admin-ui"
                            : "/"
                    }
                >
                    <Routes>
                        <Route
                            path="/login"
                            element={<Login />}
                        />
                        <Route
                            path="/*"
                            element={
                                <ProtectedRoute>
                                    <Layout />
                                </ProtectedRoute>
                            }
                        />
                    </Routes>
                </BrowserRouter>
            </DataContext.Provider>
        </APIContext.Provider>
    );
};

const Layout: FC = () => {
    const location = useLocation();
    const [sidebarOpen, setSidebarOpen] = useState(false);
    const [refreshKey, setRefreshKey] = useState(0);

    const toggleSidebar = useCallback(
        () => setSidebarOpen((prev) => !prev),
        []
    );
    const closeSidebar = useCallback(() => setSidebarOpen(false), []);

    // refreshes the shown page (and the side bar) by mounting it
    // again, so that all of its data is fetched again
    const refresh = useCallback(() => setRefreshKey((prev) => prev + 1), []);

    useEffect(() => {
        setSidebarOpen(false);
    }, [location.pathname]);

    // logs out (back to the login) once a request finds the session
    // to be no longer valid (e.g. as it expired), instead of showing
    // the pages with none of their data
    const api = useAPI();
    const logout = useLogout();
    useEffect(() => {
        api.onExpired = () => logout();
        return () => {
            api.onExpired = null;
        };
    }, [api, logout]);

    return (
        <div className="layout">
            {sidebarOpen && (
                <div
                    className="layout-overlay"
                    onClick={closeSidebar}
                />
            )}
            <SideBar
                key={refreshKey}
                open={sidebarOpen}
                onClose={closeSidebar}
            />
            <div className="layout-body">
                <TopBar onToggleSidebar={toggleSidebar} onRefresh={refresh} />
                <Content>
                    <Routes key={refreshKey}>
                        <Route path="/" element={<Home />} />
                        <Route path="/orders" element={<OrdersList />} />
                        <Route
                            path="/orders/:id"
                            element={<OrderShow />}
                        />
                        <Route path="/pickups" element={<PickupsList />} />
                        <Route
                            path="/pickups/:id"
                            element={<PickupShow />}
                        />
                        <Route
                            path="*"
                            element={<Navigate to="/" replace />}
                        />
                    </Routes>
                </Content>
            </div>
        </div>
    );
};
