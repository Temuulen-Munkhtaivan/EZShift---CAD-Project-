import React, { useEffect, useState } from "react";
import ChangePassword from "./ChangePassword.jsx";

const API_URL =
    import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

function EmployeeDashboard({ token, user, onLogout }) {

    const [theme, setTheme] = useState("blue");

    const themeColors = {
        blue: "#2563eb",
        green: "#16a34a",
        purple: "#7c3aed",
        orange: "#ea580c",
    };

    const themeGradients = {
        blue: "linear-gradient(120deg, #1d4ed8, #2563eb)",
        green: "linear-gradient(120deg, #166534, #16a34a)",
        purple: "linear-gradient(120deg, #581c87, #7c3aed)",
        orange: "linear-gradient(120deg, #9a3412, #ea580c)",
    };

    const [shifts, setShifts] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    useEffect(() => {
        async function loadShifts() {
            try {
                const response = await fetch(`${API_URL}/my-shifts`, {
                    headers: {
                        Authorization: `Bearer ${token}`,
                    },
                });

                if (!response.ok) {
                    throw new Error("Could not load your shifts");
                }

                const data = await response.json();
                setShifts(data);
            } catch (err) {
                setError(err.message);
            } finally {
                setLoading(false);
            }
        }

        loadShifts();
    }, [token]);

    // Load the shared theme from the database
    useEffect(() => {
        let active = true;

        async function loadTheme() {
            try {
                const response = await fetch(
                    `${API_URL}/business-settings`,
                    {
                        headers: {
                            Authorization: `Bearer ${token}`,
                        },
                    }
                );

                if (!response.ok) {
                    throw new Error("Failed to load theme");
                }

                const data = await response.json();

                if (active && themeColors[data.theme]) {
                    setTheme(data.theme);
                }
            } catch (error) {
                console.error("Error loading business theme:", error);
            }
        }

        // Load immediately
        loadTheme();

        // Check for updates every 15 seconds
        const interval = setInterval(loadTheme, 15000);

        return () => {
            active = false;
            clearInterval(interval);
        };
    }, [token]);


    return (
        <main className="employee-dashboard">

            <header className="employee-dashboard-header" style={{ background: themeGradients[theme], }}>
                <div>
                    <h1>EZShift</h1>
                    <p>Welcome, {user.username}!</p>
                    <small>My Work Schedule</small>
                </div>

                <div className="employee-header-actions">
                    <ChangePassword token={token} onPasswordChanged={onLogout} themeColor={themeColors[theme]} />

                    <button
                        onClick={onLogout}
                        style={{ color: themeColors[theme] }} > Sign Out
                    </button>
                </div>
            </header>

            <section className="employee-shifts-panel">
                <h2>My Assigned Shifts</h2>

                {loading && <p>Loading shifts...</p>}

                {error && <p className="login-error">{error}</p>}

                {!loading && !error && shifts.length === 0 && (
                    <p>You have no assigned shifts yet.</p>
                )}

                {!loading && !error && shifts.length > 0 && (
                    <ul>
                        {shifts.map((shift) => (
                            <li key={shift.id}>
                                <strong>{shift.date}</strong>

                                <span>
                                    {shift.startTime} - {shift.endTime}
                                </span>
                            </li>
                        ))}
                    </ul>
                )}
            </section>
        </main>
    );
}

export default EmployeeDashboard;
