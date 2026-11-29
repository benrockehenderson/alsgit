import { useState } from "react";
import { useNavigate } from "react-router";
import type { SubmitEvent } from "react";
import type { ApiError, Project } from "./api/types";

export default function NewProjectForm() {
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const navigate = useNavigate();

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const res = await fetch("/api/projects", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name }),
      });
      if (!res.ok) {
        const body: ApiError = await res.json();
        setError(body.error);
        return;
      }
      const project: Project = await res.json();
      navigate(`/projects/${project.id}`);
    } catch {
      setError("Server unreachable");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <label htmlFor="project-name">New project</label>
      <input
        id="project-name"
        value={name}
        required
        onChange={(event) => setName(event.target.value)}
      />
      <button type="submit" disabled={submitting}>
        Create
      </button>
      {error && <p className="error">{error}</p>}
    </form>
  );
}
