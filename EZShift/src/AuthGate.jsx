
import React, { useState, useEffect } from "react";
import Login from "./Login.jsx";
import App from "./App.jsx";
import EmployeeDashboard from "./EmployeeDashboard.jsx";

const API_URL =
    import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

function AuthGate() {
    const [token, setToken] = useState(null);
    const [user, setUser] = useState(null);
    const [checkingSession, setCheckingSession] = useState(true);

    // Check saved login when the page loads
    useEffect(() => {
        const savedToken = sessionStorage.getItem("ezshiftToken");

        if (!savedToken) {
            setCheckingSession(false);
            return;
        }

        let cancelled = false;

        async function validateSession() {
            try {
                const response = await fetch(`${API_URL}/me`, {
                    headers: {
                        Authorization: `Bearer ${savedToken}`,
                    },
                });

                if (!response.ok) {
                    throw new Error("Session expired");
                }

                const account = await response.json();

                if (!["manager", "employee"].includes(account.permission_role)) {
                    throw new Error("Invalid account role");
                }

                if (!cancelled) {
                    setToken(savedToken);
                    setUser(account);
                }
            } catch (error) {
                if (!cancelled) {
                    sessionStorage.removeItem("ezshiftToken");
                    sessionStorage.removeItem("ezshiftUser");

                    setToken(null);
                    setUser(null);
                }
            } finally {
                if (!cancelled) {
                    setCheckingSession(false);
                }
            }
        }

        validateSession();

        return () => {
            cancelled = true;
        };
    }, []);

    // Handle successful login
    async function handleLogin(newToken) {
        const response = await fetch(`${API_URL}/me`, {
            headers: {
                Authorization: `Bearer ${newToken}`,
            },
        });

        if (!response.ok) {
            throw new Error("Could not verify your account");
        }

        const account = await response.json();

        if (!["manager", "employee"].includes(account.permission_role)) {
            throw new Error("Invalid account role");
        }

        // Save token for page refreshes
        sessionStorage.setItem("ezshiftToken", newToken);

        setToken(newToken);
        setUser(account);
    }

    // Handle logout
    function handleLogout() {
        sessionStorage.removeItem("ezshiftToken");
        sessionStorage.removeItem("ezshiftUser");

        setToken(null);
        setUser(null);
    }

    // Wait while checking saved authentication
    if (checkingSession) {
        return (
            <div className="login-page">
                <p>Checking your session...</p>
            </div>
        );
    }

    // Show login page
    if (!token || !user) {
        return <Login onLogin={handleLogin} />;
    }

    // Employee dashboard
    if (user.permission_role === "employee") {
        return (
            <EmployeeDashboard
                token={token}
                user={user}
                onLogout={handleLogout}
            />
        );
    }

    // Manager dashboard
    return (
        <App
            token={token}
            user={user}
            onLogout={handleLogout}
        />
    );
}

export default AuthGate;
