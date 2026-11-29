import { useEffect, useState } from "react";
import { Link, useParams } from "react-router";
import type { Project } from "./api/types";
import AddMemberForm from "./AddMemberForm";
import BranchView from "./BranchView";

type PageState =
  { kind: "loading" } | { kind: "error"; message: string } | { kind: "ready"; project: Project };

export default function ProjectPage() {
  const { projectId } = useParams<"projectId">();
  const [state, setState] = useState<PageState>({ kind: "loading" });

  useEffect(() => {
    let ignore = false;

    async function loadProject() {
      setState({ kind: "loading" });
      try {
        const response = await fetch(`/api/projects/${projectId}`);
        if (!response.ok) {
          let message = `HTTP ${response.status}`;
          if (response.status === 401) message = "Please log in";
          if (response.status === 404) message = "Project not found";
          if (!ignore) setState({ kind: "error", message });
          return;
        }
        const project: Project = await response.json();
        if (!ignore) setState({ kind: "ready", project });
      } catch {
        if (!ignore) setState({ kind: "error", message: "Server unreachable" });
      }
    }

    loadProject();
    return () => {
      ignore = true;
    };
  }, [projectId]);

  return (
    <>
      <Link to="/">All projects</Link>
      {state.kind === "loading" && <p>Loading…</p>}
      {state.kind === "error" && <p className="error">{state.message}</p>}
      {state.kind === "ready" && (
        <>
          <h2>{state.project.name}</h2>
          <BranchView projectId={state.project.id} />
          <AddMemberForm projectId={state.project.id} />
        </>
      )}
    </>
  );
}
