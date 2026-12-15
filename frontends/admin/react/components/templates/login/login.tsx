import React, {
    FC,
    FormEvent,
    useCallback,
    useContext,
    useEffect,
    useRef,
    useState
} from "react";
import { useNavigate } from "react-router-dom";
import { eyeOffOutline, eyeOutline } from "ionicons/icons";

import { useAPI } from "../../../hooks";
import { DataContext } from "../../../contexts";
import { Button, Icon, Logo, Text, TextInput, Title } from "../../atoms";
import { ErrorBox, Form } from "../../molecules";

import "./login.css";

export const Login: FC = () => {
    const api = useAPI();
    const navigate = useNavigate();
    const { setUsername: setGlobalUsername } = useContext(DataContext);

    const [username, setUsername] = useState("");
    const [password, setPassword] = useState("");
    const [error, setError] = useState<string | null>(null);
    const [loading, setLoading] = useState(false);
    const [showPassword, setShowPassword] = useState(false);
    const [healthy, setHealthy] = useState<boolean | null>(null);

    // keeps the number of the last health check, so that the one of a
    // check that is not the last one is ignored once done, instead of
    // replacing the current one
    const check = useRef(0);

    // the health of the server is the one of its (public) ping, so that
    // a server that can't be reached is told apart from a failed login
    const fetchHealth = useCallback(async () => {
        const current = ++check.current;
        setHealthy(null);
        const pingData = await api.ping().catch(() => null);
        if (check.current !== current) return;
        setHealthy(pingData !== null);
    }, [api]);

    useEffect(() => {
        fetchHealth();
    }, [fetchHealth]);

    const onSubmit = async (e: FormEvent) => {
        e.preventDefault();
        setError(null);
        setLoading(true);
        try {
            const result = await api.login(username, password);
            localStorage.setItem("sessionId", result.session_id);
            localStorage.setItem("username", result.username);
            setGlobalUsername(result.username);
            navigate("/", { replace: true });
        } catch (err) {
            const message =
                err instanceof Error ? err.message : "Login failed";
            setError(message);
        } finally {
            setLoading(false);
        }
    };

    const status =
        healthy === null
            ? "loading"
            : healthy
              ? "healthy"
              : "unreachable";

    return (
        <div className="login-page">
            <section className="login-hero" aria-label="Budy">
                <h1 className="login-brand">
                    <Logo height={48} />
                </h1>
                <div className="login-pitch">
                    <p className="login-tagline">
                        The orders of the store, from the payment to the
                        delivery, in one console.
                    </p>
                    <Text variant="secondary" style={["login-subtitle"]}>
                        Sign in with an administrator account of this Budy
                        server.
                    </Text>
                </div>
                <div className="login-status">
                    <span className="login-status-label">
                        <span
                            className={`login-status-dot login-status-${status}`}
                        />
                        {healthy === null
                            ? "Connecting"
                            : healthy
                              ? "API healthy"
                              : "API unreachable"}
                    </span>
                    <span className="login-status-server">
                        {window.location.host}
                    </span>
                </div>
            </section>
            <main className="login-main">
                <Form onSubmit={onSubmit} style={["login-form"]}>
                    <div className="login-header">
                        <Title level={2}>Sign in</Title>
                        <Text variant="secondary">
                            Welcome back, sign in to manage the store.
                        </Text>
                    </div>
                    {error && <ErrorBox message={error} />}
                    <TextInput
                        id="username"
                        label="Username"
                        placeholder="Enter your username"
                        value={username}
                        onChange={(e) => setUsername(e.target.value)}
                        autoFocus
                    />
                    <div className="login-password">
                        <TextInput
                            id="password"
                            label="Password"
                            type={showPassword ? "text" : "password"}
                            placeholder="Enter your password"
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                        />
                        <button
                            className="login-reveal"
                            type="button"
                            onClick={() => setShowPassword(!showPassword)}
                            aria-label={
                                showPassword ? "Hide password" : "Show password"
                            }
                        >
                            <Icon
                                icon={showPassword ? eyeOffOutline : eyeOutline}
                            />
                        </button>
                    </div>
                    <Button type="submit" loading={loading}>
                        Sign in
                    </Button>
                </Form>
            </main>
        </div>
    );
};
