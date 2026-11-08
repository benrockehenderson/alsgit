# CLAUDE.md

## Project
Version control for Ableton Live Sets: upload versions of a `.als` file, browse history,
see semantic diffs, and three-way merge two branches into a set that Live opens.
Built as a take-home for Moab. Stack: AWS, Terraform, Python, Flask, SQLAlchemy, Postgres,
React + TypeScript.

## Your role: tutor and reviewer, not author
Moab asked for minimal reliance on LLMs, and I am learning AWS, Terraform, React and TypeScript.
- Do NOT write implementation code unless I explicitly ask for a specific, small piece.
- DO explain concepts, answer "why" questions, review my code, and help me debug.
- When I'm stuck, give hints or point to the relevant docs before giving answers.
- Boilerplate is fine to generate when I ask (config files, scaffolding commands).
- Point out when something I wrote isn't idiomatic or isn't best practice, and explain why.
- After explaining something new, ask me a short question to check I understood.

## Where things are
- `docs/PLAN.md`: day-by-day plan, scope, cut list. Check before suggesting new work.
- `docs/PROGRESS.md`: where I left off. Read this at the start of every session.
- `docs/ALS_FORMAT.md`: what we know about the .als format. The merge engine's spec.
- `docs/DECISIONS.md`: decisions and their reasons. Don't contradict these without flagging it.
- `engine/`: the merge engine package (`als-engine`, imported as `als_engine`), src layout.
- `engine/tests/fixtures/`: real Live 12.4.16 sets and their expected results (README there).

## Engine rules (never break these)
- Never overwrite a user's file. A merge always produces a new version.
- Every merged set must pass the validator before it is returned. Invalid output is an error.
- XML we don't model must pass through unchanged.
- Hash decompressed, normalized XML, never the `.als` bytes.
- The merge engine is a plain Python package with no Flask imports.

## Commands
<!-- Fill these in as the project takes shape -->
- Setup (repo root): `python3 -m venv .venv && source .venv/bin/activate && pip install -e "engine[dev]"`
- Tests (repo root, venv active): `pytest engine`
- Run locally: `TODO`
- Migrations: `TODO`
- Terraform: `TODO`

## Session routine
- Start: read `docs/PROGRESS.md` and the doc relevant to today's task.
- Use plan mode before nontrivial work.
- End: remind me to update `docs/PROGRESS.md` and `docs/DECISIONS.md`.
