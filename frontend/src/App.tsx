import { useEffect, useState } from "react";
import { Route, Routes } from "react-router";
import type { User } from "./api/types";
import LoginForm from "./LoginForm";
import MergeScreen from "./MergeScreen";
import NewProjectForm from "./NewProjectForm";
import ProjectList from "./ProjectList";
import ProjectPage from "./ProjectPage";
import RegisterForm from "./RegisterForm";

type AuthState = { kind: "checking" } | { kind: "loggedOut" } | { kind: "loggedIn"; user: User };

export default function App() {
  const [auth, setAuth] = useState<AuthState>({ kind: "checking" });
  const [registering, setRegistering] = useState(false);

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
      <header>
        <h1>alsgit</h1>
        {auth.kind === "loggedIn" && (
          <p>
            Logged in as {auth.user.email} <button onClick={handleLogout}>Log out</button>
          </p>
        )}
      </header>
      <main>
        {auth.kind === "checking" && <p>Loading...</p>}
        {auth.kind === "loggedOut" && !registering && (
          <LoginForm
            onLogin={(user) => setAuth({ kind: "loggedIn", user })}
            onShowRegister={() => setRegistering(true)}
          />
        )}
        {auth.kind === "loggedOut" && registering && (
          <RegisterForm
            onLogin={(user) => {
              setRegistering(false);
              setAuth({ kind: "loggedIn", user });
            }}
            onShowLogin={() => setRegistering(false)}
          />
        )}
        {auth.kind === "loggedIn" && (
          <>
            <Routes>
              <Route
                path="/"
                element={
                  <>
                    <section className="hero">
                      <h2>Projects</h2>
                      <p>A project holds every version, branch and merge of one Live Set.</p>
                    </section>
                    <NewProjectForm />
                    <h3 className="section">Your projects</h3>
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
      </main>
    </>
  );
}
