import { useEffect, useState } from "react";
import type { Branch, BranchList, NewCommit } from "./api/types";
import CommitHistory from "./CommitHistory";
import MergeForm from "./MergeForm";
import UploadForm from "./UploadForm";

type BranchesState =
  { kind: "loading" } | { kind: "error"; message: string } | { kind: "ready"; branches: Branch[] };

export default function BranchView({ projectId }: { projectId: number }) {
  const [state, setState] = useState<BranchesState>({ kind: "loading" });
  const [selected, setSelected] = useState<string | null>(null);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    let ignore = false;

    async function loadBranches() {
      try {
        const res = await fetch(`/api/projects/${projectId}/branches`);
        if (!res.ok) {
          if (!ignore) setState({ kind: "error", message: `HTTP ${res.status}` });
          return;
        }
        const body: BranchList = await res.json();
        if (!ignore) setState({ kind: "ready", branches: body.branches });
      } catch {
        if (!ignore) setState({ kind: "error", message: "Server unreachable" });
      }
    }

    loadBranches();

    return () => {
      ignore = true;
    };
  }, [projectId, version]);

  function handleUploaded(commit: NewCommit) {
    setSelected(commit.branch);
    refresh();
  }

  function refresh() {
    setVersion((v) => v + 1);
  }

  if (state.kind === "loading") return <p>Loading branches…</p>;
  if (state.kind === "error") return <p className="error">{state.message}</p>;
  if (state.branches.length === 0)
    return (
      <>
        <p>No uploads yet</p>
        <UploadForm
          projectId={projectId}
          branch="main"
          parentId={null}
          onUploaded={handleUploaded}
          onConflict={refresh}
        />
      </>
    );

  const current = state.branches.find((branch) => branch.name === selected) ?? state.branches[0];
  return (
    <>
      <label htmlFor="branch">Branch</label>
      <select
        id="branch"
        value={current.name}
        onChange={(event) => setSelected(event.target.value)}
      >
        {state.branches.map((branch) => (
          <option key={branch.name} value={branch.name}>
            {branch.name}
          </option>
        ))}
      </select>

      <div className="actions">
        <UploadForm
          projectId={projectId}
          branch={current.name}
          parentId={current.head_commit_id}
          onUploaded={handleUploaded}
          onConflict={refresh}
        />
        {state.branches.length >= 2 && (
          <MergeForm projectId={projectId} branches={state.branches} onMerged={refresh} />
        )}
      </div>
      <CommitHistory
        projectId={projectId}
        branch={current.name}
        headCommitId={current.head_commit_id}
      />
    </>
  );
}
