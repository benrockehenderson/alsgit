# Plan

Budget: 1–2 weeks at 1–2 hours a day (roughly 15–25 hours). New to me: AWS, Terraform,
React, TypeScript. Strong ground: Python, Flask, SQLAlchemy, Postgres.

Strategy: hardest problem first on my strongest skills, deploy early so AWS surprises show up
with time to spare, and cut features (never foundations) if I fall behind.

## Scope

**In scope**
- Version the `.als` file only. Audio is shared via Live's "Collect All and Save".
- Users and login (Flask sessions + Werkzeug password hashing).
- Projects, branches, commits with parent links (a commit graph).
- Semantic diff between two commits.
- Three-way merge for: added/deleted tracks, changed mixer parameters, changed device parameters.
  Anything else is a conflict where the user picks a side.
- Validator that refuses to output an invalid set.
- Deployed to AWS with Terraform. Tests run in GitHub Actions.

**Out of scope (for now)**: audio versioning, async queue, clip/note-level merges, ECS, CDN.
See "Add back" below.

## Foundations to build right from day one (so features can be added later)
- Merge logic lives in the engine package; endpoints only call it.
- A `merges` table with a `status` column, even though merges finish immediately.
- Branches exist in the data model even if the UI is minimal.
- Conflicts are structured data (path, base value, ours, theirs).
- Storage is generic: a `blobs` table keyed by hash, and commits list the files they contain.

## Learning goals: be able to explain, without notes
- **Python**: why the engine is a separate package; how it's tested.
- **Flask**: microframework philosophy, app factory, blueprints, request context.
- **SQLAlchemy**: session as unit of work, relationships and loading strategies (N+1), Alembic.
- **Postgres**: why relational fits a commit graph; recursive CTE for the merge base;
  transactions and how branch updates avoid lost writes.
- **Terraform**: declarative desired state, plan/apply, state file, remote state.
- **AWS**: what each resource does, IAM least privilege, why the DB isn't public, secrets.
- **React**: UI as a function of state, one-way data flow, components and props.
- **TypeScript**: structural typing, typing API responses, what it catches at compile time.

## Week 1: engine and backend

- [x] **Day 1: setup.** Buy Live Intro; note exact version. Run the ID stability test
      (save a set twice with one small change, diff the XML). Build fixtures: base set,
      branches adding different tracks, branches changing different parameters, one true
      conflict. Create repo, add these docs. Open spike files 10 and 11 and record results
      in ALS_FORMAT.md.
- [ ] **Days 2–3: parse and diff.** Decompress and normalize. Model tracks and parameters.
      Diff two versions. pytest against fixtures as I go.
- [ ] **Day 4: merge and validate.** Three-way merge for the supported subset, ID renumbering
      (including PointeeId remapping), validator. Open some results in Live.
      Add GitHub Actions running pytest. The engine CI job installs only `engine[dev]`,
      so a stray Flask import fails the build (D16).
- [ ] **Days 5–6: Flask + SQLAlchemy.** App factory, blueprints, models (users, projects,
      branches, commits, blobs, merges), Alembic, Postgres in Docker. Login.
      Endpoints: upload commit, history, diff, merge, download. Store XML in S3 by hash.
      Branch updates use a transaction that checks the head hasn't moved.
- [ ] **Day 7: first deploy.** AWS account, billing alert, no root user. HashiCorp's
      "Get Started with AWS" Terraform tutorial. Deploy a bare "hello" API to EC2.

## Week 2: infrastructure, frontend, presentation

- [ ] **Day 8: finish infrastructure.** RDS (password managed in Secrets Manager), S3,
      IAM role for EC2 (no stored keys), security groups (DB only reachable from app),
      remote Terraform state in an encrypted private S3 bucket. Deploy real backend.
- [ ] **Day 9: learn React + TypeScript.** react.dev "Quick Start" and "Thinking in React",
      TypeScript handbook for JavaScript programmers. Vite react-ts scaffold. Fetch project list.
- [ ] **Days 10–11: UI.** Project list, commit history, diff view, merge screen with conflicts.
      API response types defined in one place. Plain styling.
- [ ] **Day 12: end to end on AWS.** Serve built frontend. Full flow on deployed app.
- [ ] **Day 13: presentation.** README (problem, architecture, why each tool, decisions,
      de-risking story, limitations, how I used AI). Video of a merged set opening in Live.
- [ ] **Day 14: buffer.** Confirm infra can be destroyed and recreated with Terraform.

## If behind, cut in this order
1. Per-conflict UI → "all mine" / "all theirs".
2. Device parameters → only added/deleted tracks and mixer changes.
3. Branch UI → "merge these two uploads against a chosen base" (keep branches in the DB).

**Never cut**: tests, validator, Terraform, login, README.

## If ahead, add back in this order
1. Per-conflict resolution UI.
2. SQS queue + worker for merges.
3. Clip-level merges.
4. Audio versioning (direct browser-to-S3 uploads).
