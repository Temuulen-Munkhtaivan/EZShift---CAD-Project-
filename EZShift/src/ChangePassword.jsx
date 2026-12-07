import React, { useState } from "react";

const API_URL =
    import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

function ChangePassword({ token, onPasswordChanged, themeColor }) {
    const [open, setOpen] = useState(false);
    const [currentPassword, setCurrentPassword] = useState("");
    const [newPassword, setNewPassword] = useState("");
    const [confirmPassword, setConfirmPassword] = useState("");
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(false);

    function closePopup() {
        setOpen(false);
        setCurrentPassword("");
        setNewPassword("");
        setConfirmPassword("");
        setError("");
    }

    async function handleSubmit(event) {
        event.preventDefault();
        setError("");

        if (newPassword.length < 12) {
            setError("New password must be at least 12 characters.");
            return;
        }

        if (newPassword !== confirmPassword) {
            setError("New passwords do not match.");
            return;
        }

        if (currentPassword === newPassword) {
            setError("Choose a different password.");
            return;
        }

        setLoading(true);

        try {
            const response = await fetch(
                `${API_URL}/change-password`,
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        Authorization: `Bearer ${token}`,
                    },
                    body: JSON.stringify({
                        current_password: currentPassword,
                        new_password: newPassword,
                    }),
                }
            );

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.detail || "Could not change password."
                );
            }

            closePopup();

            // Log out so the user signs in with the new password
            onPasswordChanged();
        } catch (err) {
            setError(err.message);
        } finally {
            setLoading(false);
        }
    }

    return (
        <>

            <button
                type="button"
                className="business-edit-button"
                style={{ color: themeColor }}
                onClick={() => setOpen(true)}
            >

                Change Password
            </button>

            {open && (
                <div className="customize-overlay">
                    <div
                        className="customize-modal"
                        role="dialog"
                        aria-modal="true"
                        aria-labelledby="change-password-title"
                    >
                        <h2 id="change-password-title">
                            Change Password
                        </h2>

                        <p>Update your EZShift account password.</p>

                        <form onSubmit={handleSubmit}>
                            <label htmlFor="current-password">
                                Current Password
                            </label>
                            <input
                                id="current-password"
                                type="password"
                                autoComplete="current-password"
                                value={currentPassword}
                                onChange={(e) =>
                                    setCurrentPassword(e.target.value)
                                }
                                required
                            />

                            <label htmlFor="new-password">
                                New Password
                            </label>
                            <input
                                id="new-password"
                                type="password"
                                autoComplete="new-password"
                                value={newPassword}
                                onChange={(e) =>
                                    setNewPassword(e.target.value)
                                }
                                minLength={12}
                                required
                            />

                            <label htmlFor="confirm-password">
                                Confirm New Password
                            </label>
                            <input
                                id="confirm-password"
                                type="password"
                                autoComplete="new-password"
                                value={confirmPassword}
                                onChange={(e) =>
                                    setConfirmPassword(e.target.value)
                                }
                                required
                            />

                            {error && (
                                <p className="login-error">{error}</p>
                            )}

                            <div className="customize-actions">
                                <button
                                    type="button"
                                    className="cancel-button"
                                    onClick={closePopup}
                                    disabled={loading}
                                >
                                    Cancel
                                </button>

                                <button type="submit" disabled={loading}>
                                    {loading
                                        ? "Updating..."
                                        : "Update Password"}
                                </button>
                            </div>
                        </form>
                    </div>
                </div>
            )}
        </>
    );
}

export default ChangePassword;
