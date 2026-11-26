import { useEffect, useState } from "react";
import type { Branch, BranchList } from "./api/types";
import CommitHistory from "./CommitHistory";

type BranchesState =
  { kind: "loading" } | { kind: "error"; message: string } | { kind: "ready"; branches: Branch[] };

export default function BranchView({ projectId }: { projectId: number }) {
  const [state, setState] = useState<BranchesState>({ kind: "loading" });
  const [selected, setSelected] = useState<string | null>(null);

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
  }, [projectId]);

  if (state.kind === "loading") return <p>Loading branches…</p>;
  if (state.kind === "error") return <p>{state.message}</p>;
  if (state.branches.length === 0) return <p>No uploads yet</p>;
  const current = selected ?? state.branches[0].name;
  return (
    <>
      <label htmlFor="branch">Branch</label>
      <select id="branch" value={current} onChange={(event) => setSelected(event.target.value)}>
        {state.branches.map((branch) => (
          <option key={branch.name} value={branch.name}>
            {branch.name}
          </option>
        ))}
      </select>
      <CommitHistory projectId={projectId} branch={current} />
    </>
  );
}
