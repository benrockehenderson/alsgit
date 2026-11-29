export type User = {
  user_id: number;
  email: string;
};

export type ApiError = {
  error: string;
  head_commit_id?: number;
};

export type Project = {
  id: number;
  name: string;
};

export type ProjectList = {
  projects: Project[];
};

export type Member = {
  project_id: number;
  user_id: number;
  email: string;
};

export type NewCommit = {
  id: number;
  branch: string;
  parent_id: number | null;
  message: string;
  path: string;
};

export type HistoryCommit = {
  id: number;
  message: string;
  author: string;
  created_at: string;
  parent_id: number | null;
};

export type History = {
  commits: HistoryCommit[];
};

export type Branch = {
  name: string;
  head_commit_id: number;
};

export type BranchList = {
  branches: Branch[];
};

export type TrackSummary = {
  id: number;
  name: string;
  kind: string;
};

export type TrackRename = {
  id: number;
  old_name: string;
  new_name: string;
};

export type ParameterChange = {
  pointee_id: number;
  name: string;
  track_id: number | null;
  track_name: string | null;
  old: string;
  new: string;
};

export type OtherChange = {
  location: string;
  old: string | null;
  new: string | null;
};

export type Diff = {
  tracks_added: TrackSummary[];
  tracks_deleted: TrackSummary[];
  tracks_renamed: TrackRename[];
  parameters_changed: ParameterChange[];
  other_changes: OtherChange[];
};

export type CommitDiff =
  | { commit_id: number; base_id: null; diff: null }
  | { commit_id: number; base_id: number; diff: Diff };

export type MergeStatus = "open" | "done" | "stale";

export type ConflictKind = "parameter" | "track_rename" | "track_delete" | "unmodeled";

export type Side = "ours" | "theirs";

export type Conflict = {
  kind: ConflictKind;
  key: number | string;
  base: string | null;
  ours: string | null;
  theirs: string | null;
  label?: string;
  tag?: string;
};

export type Resolution = {
  kind: ConflictKind;
  key: number | string;
  side: Side;
};

export type Merge = {
  id: number;
  status: MergeStatus;
  base_id: number;
  ours_id: number;
  theirs_id: number;
  merge_commit_id: number | null;
  conflicts: Conflict[];
  resolutions: Resolution[];
  unresolved: number;
};
