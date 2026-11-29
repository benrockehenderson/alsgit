import { useState } from "react";
import type { SubmitEvent } from "react";
import type { ApiError, User } from "./api/types";

export default function LoginForm({
  onLogin,
  onShowRegister,
}: {
  onLogin: (user: User) => void;
  onShowRegister: () => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      if (!res.ok) {
        const body: ApiError = await res.json();
        setError(body.error);
        return;
      }
      const body: User = await res.json();
      onLogin(body);
    } catch {
      setError("Server unreachable");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="login" onSubmit={handleSubmit}>
      <h3>Log in to alsgit</h3>
      <p className="lede">Version control for Ableton Live Sets.</p>
      <label htmlFor="email">Email</label>
      <input
        id="email"
        type="email"
        value={email}
        onChange={(event) => setEmail(event.target.value)}
      ></input>
      <label htmlFor="password">Password</label>
      <input
        id="password"
        type="password"
        value={password}
        onChange={(event) => setPassword(event.target.value)}
      ></input>
      <button type="submit" disabled={submitting}>
        Log in
      </button>
      {error && <p className="error">{error}</p>}
      <button type="button" className="link" onClick={onShowRegister}>
        No account? Create one
      </button>
    </form>
  );
}
