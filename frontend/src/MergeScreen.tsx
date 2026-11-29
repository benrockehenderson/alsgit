import { useState, useEffect } from "react";
import { Link, useParams } from "react-router";
import type { ApiError, Merge, Side, Conflict } from "./api/types";
import { formatValue } from "./formatValue";

type ScreenState =
  { kind: "loading" } | { kind: "error"; message: string } | { kind: "ready"; merge: Merge };

function conflictId(conflict: Conflict): string {
  return `${conflict.kind}:${conflict.key}`;
}

function showValue(conflict: Conflict, raw: string | null, missing: string): string {
  if (raw === null) return missing;
  if (conflict.kind !== "parameter") return raw;
  return formatValue(conflict.tag, raw);
}

function conflictTitle(conflict: Conflict): string {
  if (conflict.kind === "parameter") return conflict.label ?? `Parameter ${conflict.key}`;
  if (conflict.kind === "track_rename") return `Track ${conflict.key} renamed on both sides`;
  if (conflict.kind === "track_delete") return `Track "${conflict.base}" deleted on one side`;
  return `Other change at ${conflict.key}`;
}

export default function MergeScreen() {
  const { projectId, mergeId } = useParams<"projectId" | "mergeId">();
  const [state, setState] = useState<ScreenState>({ kind: "loading" });
  const [choices, setChoices] = useState<Record<string, Side>>({});
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  useEffect(() => {
    let ignore = false;

    async function loadMerge() {
      setState({ kind: "loading" });
      try {
        const response = await fetch(`/api/projects/${projectId}/merges/${mergeId}`);
        if (!response.ok) {
          let message = `HTTP ${response.status}`;
          if (response.status === 401) message = "Please log in";
          if (response.status === 404) message = "Merge not found";
          if (!ignore) setState({ kind: "error", message });
          return;
        }
        const merge: Merge = await response.json();
        if (!ignore) setState({ kind: "ready", merge });
      } catch {
        if (!ignore) setState({ kind: "error", message: "Server unreachable" });
      }
    }

    loadMerge();
    return () => {
      ignore = true;
    };
  }, [projectId, mergeId]);

  if (state.kind === "loading") return <p>Loading merge...</p>;
  if (state.kind === "error") return <p className="error">{state.message}</p>;
  const { merge } = state;
  if (merge.status === "stale") {
    return (
      <>
        <Link to={`/projects/${projectId}`}>Back to project</Link>
        <p>This merge is out of date: the target branch moved. Start a new merge</p>
      </>
    );
  }
  if (merge.status === "done") {
    return (
      <>
        <Link to={`/projects/${projectId}`}>Back to project</Link>
        <p>Merged as commit #{merge.merge_commit_id}</p>
        <a href={`/api/projects/${projectId}/commits/${merge.merge_commit_id}/file`}>
          Download merged set
        </a>
      </>
    );
  }
  function choose(conflict: Conflict, side: Side) {
    setChoices((old) => ({ ...old, [conflictId(conflict)]: side }));
  }
  const allChosen = merge.conflicts.every((conflict) => choices[conflictId(conflict)]);
  async function handleFinish() {
    setSaving(true);
    setSaveError(null);

    try {
      const res = await fetch(`/api/projects/${projectId}/merges/${merge.id}/resolutions`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          resolutions: merge.conflicts.map((conflict) => ({
            kind: conflict.kind,
            key: conflict.key,
            side: choices[conflictId(conflict)],
          })),
        }),
      });
      if (!res.ok) {
        const body: ApiError = await res.json();
        setSaveError(body.error);
        return;
      }
      const body: Merge = await res.json();
      setState({ kind: "ready", merge: body });
    } catch {
      setSaveError("Server unreachable");
    } finally {
      setSaving(false);
    }
  }
  return (
    <>
      <Link to={`/projects/${projectId}`}>Back to project</Link>
      <h3>
        Merge #{merge.id}: #{merge.theirs_id} into #{merge.ours_id} (base #{merge.base_id})
      </h3>
      <ul className="conflicts">
        {merge.conflicts.map((conflict) => {
          const id = conflictId(conflict);
          return (
            <li key={id}>
              <div className="conflict-head">
                <strong>{conflictTitle(conflict)}</strong>
                <span className="base">Base {showValue(conflict, conflict.base, "(none)")}</span>
              </div>
              <div className="sides">
                <label>
                  <input
                    type="radio"
                    name={id}
                    checked={choices[id] === "ours"}
                    onChange={() => choose(conflict, "ours")}
                  />
                  <span className="side">Ours</span>
                  <span className="value">{showValue(conflict, conflict.ours, "(deleted)")}</span>
                </label>
                <label>
                  <input
                    type="radio"
                    name={id}
                    checked={choices[id] === "theirs"}
                    disabled={conflict.kind === "unmodeled"}
                    onChange={() => choose(conflict, "theirs")}
                  />
                  <span className="side">Theirs</span>
                  <span className="value">{showValue(conflict, conflict.theirs, "(deleted)")}</span>
                </label>
              </div>
            </li>
          );
        })}
      </ul>
      <button type="button" onClick={handleFinish} disabled={!allChosen || saving}>
        {saving ? "Merging..." : "Finish Merge"}
      </button>
      {saveError && <p className="error">{saveError}</p>}
    </>
  );
}
