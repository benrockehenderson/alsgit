import { useState } from "react";
import type { SubmitEvent } from "react";
import type { ApiError, NewCommit } from "./api/types";

type UploadFormProps = {
  projectId: number;
  branch: string;
  parentId: number | null;
  onUploaded: (commit: NewCommit) => void;
  onConflict: () => void;
};

export default function UploadForm({
  projectId,
  branch,
  parentId,
  onUploaded,
  onConflict,
}: UploadFormProps) {
  const [file, setFile] = useState<File | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [newBranch, setNewBranch] = useState("");

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (file === null) {
      return;
    }
    const formElement = event.currentTarget;
    const targetBranch = newBranch.trim() || branch;
    const form = new FormData();
    form.append("file", file);
    form.append("message", message);
    if (parentId !== null) form.append("parent_id", String(parentId));
    setSubmitting(true);
    setError(null);
    try {
      const res = await fetch(`/api/projects/${projectId}/branches/${targetBranch}/commits`, {
        method: "POST",
        body: form,
      });
      if (!res.ok) {
        const body: ApiError = await res.json();
        if (res.status === 409) {
          setError(`${body.error}. Updated, try again.`);
          onConflict();
        } else {
          setError(body.error);
        }
        return;
      }
      const commit: NewCommit = await res.json();
      formElement.reset();
      setFile(null);
      setMessage("");
      setNewBranch("");
      onUploaded(commit);
    } catch {
      setError("Server unreachable");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <h3>Upload a new version to {branch}</h3>
      <input
        type="file"
        accept=".als"
        required
        onChange={(event) => setFile(event.target.files?.[0] ?? null)}
      />
      <label htmlFor="message">Message</label>
      <input
        id="message"
        value={message}
        required
        onChange={(event) => setMessage(event.target.value)}
      />
      <label htmlFor="new-branch">New branch (optional)</label>
      <input
        id="new-branch"
        value={newBranch}
        onChange={(event) => setNewBranch(event.target.value)}
      />
      <button type="submit" disabled={submitting}>
        Upload
      </button>
      {error && <p>{error}</p>}
    </form>
  );
}
