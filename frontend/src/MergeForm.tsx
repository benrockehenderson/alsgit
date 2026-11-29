import { useState } from "react";
import type { SubmitEvent } from "react";
import { useNavigate } from "react-router";
import type { ApiError, Branch, Merge } from "./api/types";

function describe(merge: Merge, target: string): string {
  if (merge.status === "open")
    return `${merge.unresolved} conflict(s) to resolve (merge #${merge.id})`;
  if (merge.merge_commit_id === merge.theirs_id)
    return `Fast-forward: ${target} now points to #${merge.theirs_id}`;
  return `Merged cleanly as commit #${merge.merge_commit_id}`;
}

export default function MergeForm({
  projectId,
  branches,
  onMerged,
}: {
  projectId: number;
  branches: Branch[];
  onMerged: () => void;
}) {
  const [target, setTarget] = useState(branches[0].name);
  const [source, setSource] = useState(branches[1].name);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<string | null>(null);
  const navigate = useNavigate();

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    setResult(null);

    try {
      const res = await fetch(`/api/projects/${projectId}/merges`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ target, source }),
      });
      if (!res.ok) {
        const body: ApiError = await res.json();
        setError(body.error);
        return;
      }

      const body: Merge = await res.json();
      if (body.status === "open") {
        navigate(`/projects/${projectId}/merges/${body.id}`);
        return;
      }
      setResult(describe(body, target));
      if (body.status === "done") onMerged();
    } catch {
      setError("Server unreachable");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <label htmlFor="merge-source">Merge</label>
      <select id="merge-source" value={source} onChange={(event) => setSource(event.target.value)}>
        {branches.map((branch) => (
          <option key={branch.name} value={branch.name}>
            {branch.name}
          </option>
        ))}
      </select>
      <label htmlFor="merge-target">into</label>
      <select id="merge-target" value={target} onChange={(event) => setTarget(event.target.value)}>
        {branches.map((branch) => (
          <option key={branch.name} value={branch.name}>
            {branch.name}
          </option>
        ))}
      </select>
      <button type="submit" disabled={submitting}>
        {submitting ? "Merging…" : "Merge"}
      </button>
      {error && <p className="error">{error}</p>}
      {result && <p className="notice">{result}</p>}
    </form>
  );
}
