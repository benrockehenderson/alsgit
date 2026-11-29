import { useState } from "react";
import type { SubmitEvent } from "react";
import type { ApiError, User } from "./api/types";

export default function RegisterForm({
  onLogin,
  onShowLogin,
}: {
  onLogin: (user: User) => void;
  onShowLogin: () => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    const credentials = JSON.stringify({ email, password });
    try {
      const registerRes = await fetch("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: credentials,
      });
      if (!registerRes.ok) {
        const body: ApiError = await registerRes.json();
        setError(body.error);
        return;
      }
      const loginRes = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: credentials,
      });
      if (!loginRes.ok) {
        const body: ApiError = await loginRes.json();
        setError(body.error);
        return;
      }
      const user: User = await loginRes.json();
      onLogin(user);
    } catch {
      setError("Server unreachable");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="login" onSubmit={handleSubmit}>
      <h3>Create an alsgit account</h3>
      <p className="lede">
        Save every version of your Live Sets, see what changed, and merge work with collaborators.
      </p>
      <label htmlFor="register-email">Email</label>
      <input
        id="register-email"
        type="email"
        required
        value={email}
        onChange={(event) => setEmail(event.target.value)}
      />
      <label htmlFor="register-password">Password</label>
      <input
        id="register-password"
        type="password"
        required
        value={password}
        onChange={(event) => setPassword(event.target.value)}
      />
      <button type="submit" disabled={submitting}>
        {submitting ? "Creating…" : "Create account"}
      </button>
      {error && <p className="error">{error}</p>}
      <button type="button" className="link" onClick={onShowLogin}>
        Already have an account? Log in
      </button>
    </form>
  );
}
