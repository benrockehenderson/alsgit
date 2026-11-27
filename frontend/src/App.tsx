import { useEffect, useState } from "react";
import { Route, Routes } from "react-router";
import type { User } from "./api/types";
import LoginForm from "./LoginForm";
import MergeScreen from "./MergeScreen";
import NewProjectForm from "./NewProjectForm";
import ProjectList from "./ProjectList";
import ProjectPage from "./ProjectPage";

type AuthState = { kind: "checking" } | { kind: "loggedOut" } | { kind: "loggedIn"; user: User };

export default function App() {
  const [auth, setAuth] = useState<AuthState>({ kind: "checking" });

  useEffect(() => {
    let ignore = false;
    async function checkLogin() {
      try {
        const response = await fetch("/api/auth/me");
        if (!response.ok) {
          if (!ignore) setAuth({ kind: "loggedOut" });
          return;
        }
        const user: User = await response.json();
        if (!ignore) setAuth({ kind: "loggedIn", user: user });
      } catch {
        if (!ignore) setAuth({ kind: "loggedOut" });
      }
    }
    checkLogin();

    return () => {
      ignore = true;
    };
  }, []);

  async function handleLogout() {
    await fetch("/api/auth/logout", { method: "POST" });
    setAuth({ kind: "loggedOut" });
  }

  return (
    <>
      <h1>alsgit</h1>
      {auth.kind === "checking" && <p>Loading...</p>}
      {auth.kind === "loggedOut" && (
        <LoginForm onLogin={(user) => setAuth({ kind: "loggedIn", user })} />
      )}
      {auth.kind === "loggedIn" && (
        <>
          <p>
            Logged in as {auth.user.email} <button onClick={handleLogout}>Log out</button>
          </p>
          <Routes>
            <Route
              path="/"
              element={
                <>
                  <NewProjectForm />
                  <ProjectList />
                </>
              }
            />
            <Route path="/projects/:projectId" element={<ProjectPage />} />
            <Route path="/projects/:projectId/merges/:mergeId" element={<MergeScreen />} />
            <Route path="*" element={<p>Page not found</p>} />
          </Routes>
        </>
      )}
    </>
  );
}
