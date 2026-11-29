import { useState } from "react";
import type { SubmitEvent } from "react";
import type { ApiError, Member } from "./api/types";

export default function AddMemberForm({ projectId }: { projectId: number }) {
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [added, setAdded] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    setAdded(null);
    try {
      const res = await fetch(`/api/projects/${projectId}/members`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email }),
      });
      if (!res.ok) {
        const body: ApiError = await res.json();
        if (res.status === 404) setError("No account with that email");
        else if (res.status === 409) setError(`${email} is already a member`);
        else setError(body.error);
        return;
      }
      const member: Member = await res.json();
      setAdded(member.email);
      setEmail("");
    } catch {
      setError("Server unreachable");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <h3>Add a collaborator</h3>
      <label htmlFor="member-email">Email</label>
      <input
        id="member-email"
        type="email"
        required
        value={email}
        onChange={(event) => setEmail(event.target.value)}
      />
      <button type="submit" disabled={submitting}>
        Add
      </button>
      {error && <p className="error">{error}</p>}
      {added && <p className="notice">Added {added}</p>}
    </form>
  );
}
