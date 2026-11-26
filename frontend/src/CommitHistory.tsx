import { useEffect, useState } from "react";
import type { History, HistoryCommit } from "./api/types";

type HistoryState =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "ready"; commits: HistoryCommit[] };

export default function CommitHistory({
  projectId,
  branch,
}: {
  projectId: number;
  branch: string;
}) {
  const [state, setState] = useState<HistoryState>({ kind: "loading" });

  useEffect(() => {
    let ignore = false;

    async function loadHistory() {
      setState({ kind: "loading" });
      try {
        const res = await fetch(`/api/projects/${projectId}/branches/${branch}/commits`);
        if (!res.ok) {
          if (!ignore) setState({ kind: "error", message: `HTTP ${res.status}` });
          return;
        }
        const body: History = await res.json();
        if (!ignore) setState({ kind: "ready", commits: body.commits });
      } catch {
        if (!ignore) setState({ kind: "error", message: "Server unreachable" });
      }
    }

    loadHistory();
    return () => {
      ignore = true;
    };
  }, [projectId, branch]);

  if (state.kind === "loading") return <p>Loading history…</p>;
  if (state.kind === "error") return <p>{state.message}</p>;
  return (
    <ul>
      {state.commits.map((commit) => (
        <li key={commit.id}>
          <strong>{commit.message}</strong> #{commit.id}
          <br />
          {commit.author}, {new Date(commit.created_at).toLocaleString()}
        </li>
      ))}
    </ul>
  );
}
