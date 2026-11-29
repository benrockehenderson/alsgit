import { useEffect, useState } from "react";
import { Link } from "react-router";
import type { Project, ProjectList as ProjectListResponse } from "./api/types";

type ResponseState =
  { kind: "loading" } | { kind: "error"; message: string } | { kind: "ready"; projects: Project[] };

export default function ProjectList() {
  const [state, setState] = useState<ResponseState>({ kind: "loading" });

  useEffect(() => {
    let ignore = false;

    async function loadProjects() {
      try {
        const response = await fetch("/api/projects");
        if (!response.ok) {
          const message = response.status === 401 ? "Please log in" : `HTTP ${response.status}`;
          if (!ignore) setState({ kind: "error", message });
          return;
        }
        const data: ProjectListResponse = await response.json();
        if (!ignore) setState({ kind: "ready", projects: data.projects });
      } catch {
        if (!ignore) setState({ kind: "error", message: "Server unreachable" });
      }
    }

    loadProjects();
    return () => {
      ignore = true;
    };
  }, []);

  if (state.kind === "loading") return <p>Loading…</p>;
  if (state.kind === "error") return <p className="error">{state.message}</p>;
  if (state.projects.length === 0)
    return (
      <div className="empty">
        <p>No projects yet. Here's how it works:</p>
        <ol>
          <li>
            <strong>Create a project</strong>
            Name it after the track you're working on.
          </li>
          <li>
            <strong>Upload a Live Set</strong>
            Every upload is saved as a version you can download again.
          </li>
          <li>
            <strong>Branch and merge</strong>
            Try an idea on a branch, then merge it back into main.
          </li>
        </ol>
      </div>
    );

  return (
    <ul className="projects">
      {state.projects.map((project) => (
        <li key={project.id}>
          <Link to={`/projects/${project.id}`}>{project.name}</Link>
        </li>
      ))}
    </ul>
  );
}
