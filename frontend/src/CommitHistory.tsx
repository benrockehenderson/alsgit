import { useEffect, useState } from "react";
import type { History, HistoryCommit } from "./api/types";
import DiffView from "./DiffView";

type HistoryState =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "ready"; commits: HistoryCommit[] };

export default function CommitHistory({
  projectId,
  branch,
  headCommitId,
}: {
  projectId: number;
  branch: string;
  headCommitId: number;
}) {
  const [state, setState] = useState<HistoryState>({ kind: "loading" });
  const [openDiffId, setOpenDiffId] = useState<number | null>(null);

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
  }, [projectId, branch, headCommitId]);

  if (state.kind === "loading") return <p>Loading history…</p>;
  if (state.kind === "error") return <p className="error">{state.message}</p>;
  return (
    <ul className="commits">
      {state.commits.map((commit) => (
        <li key={commit.id}>
          <strong>{commit.message}</strong> #{commit.id}
          <br />
          <span className="meta">
            {commit.author}, {new Date(commit.created_at).toLocaleString()}
          </span>
          <br />
          <a href={`/api/projects/${projectId}/commits/${commit.id}/file`}>Download</a>{" "}
          <button onClick={() => setOpenDiffId(openDiffId === commit.id ? null : commit.id)}>
            {openDiffId === commit.id ? "Hide changes" : "Show changes"}
          </button>
          {openDiffId === commit.id && <DiffView projectId={projectId} commitId={commit.id} />}
        </li>
      ))}
    </ul>
  );
}
