import { useEffect, useState } from "react";
import type { CommitDiff } from "./api/types";
import { formatValue } from "./formatValue";

type DiffState =
  { kind: "loading" } | { kind: "error"; message: string } | { kind: "ready"; result: CommitDiff };

export default function DiffView({ projectId, commitId }: { projectId: number; commitId: number }) {
  const [state, setState] = useState<DiffState>({ kind: "loading" });

  useEffect(() => {
    let ignore = false;

    async function loadDiff() {
      setState({ kind: "loading" });
      try {
        const res = await fetch(`/api/projects/${projectId}/commits/${commitId}/diff`);
        if (!res.ok) {
          if (!ignore) setState({ kind: "error", message: `HTTP ${res.status}` });
          return;
        }
        const body: CommitDiff = await res.json();
        if (!ignore) setState({ kind: "ready", result: body });
      } catch {
        if (!ignore) setState({ kind: "error", message: "Server unreachable" });
      }
    }
    loadDiff();
    return () => {
      ignore = true;
    };
  }, [projectId, commitId]);

  if (state.kind === "loading") return <p>Loading changes...</p>;
  if (state.kind === "error") return <p className="error">{state.message}</p>;
  if (state.result.diff === null) return <p>First commit: nothing to compare</p>;

  const diff = state.result.diff;
  const changeCount =
    diff.other_changes.length +
    diff.parameters_changed.length +
    diff.tracks_added.length +
    diff.tracks_deleted.length +
    diff.tracks_renamed.length;

  if (changeCount === 0) return <p>No changes</p>;

  return (
    <>
      <p>Changes since #{state.result.base_id}:</p>
      <ul className="diff">
        {diff.tracks_added.map((track) => (
          <li className="added" key={`added-${track.id}`}>
            Added {track.kind} track {track.name}
          </li>
        ))}
        {diff.tracks_renamed.map((rename) => (
          <li className="renamed" key={`renamed-${rename.id}`}>
            Renamed {rename.old_name} to {rename.new_name}
          </li>
        ))}
        {diff.tracks_deleted.map((track) => (
          <li className="deleted" key={`deleted-${track.id}`}>
            Deleted {track.kind} track {track.name}
          </li>
        ))}
        {diff.parameters_changed.map((param) => (
          <li className="param" key={`param-${param.pointee_id}`}>
            {param.track_name ?? "Main"}: {param.name} {formatValue(param.name, param.old)} →{" "}
            {formatValue(param.name, param.new)}
          </li>
        ))}
        {diff.other_changes.map((change) => (
          <li className="other" key={`other-${change.location}`}>
            {change.location}: {change.old ?? "(none)"} to {change.new ?? "(none)"}
          </li>
        ))}
      </ul>
    </>
  );
}
