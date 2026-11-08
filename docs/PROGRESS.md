# Progress

## Last session (Day 1, 2026-11-07): done
- Pinned Live 12.4.16 Intro.
- Spikes rechecked in 12.4.16: 06 and 09 open. 11 rejected (stale NextPointeeId, verified).
  10 also rejected for stale NextPointeeId, so duplicate pointee IDs on their own are still
  untested (spike 10b).
- ID stability test: track list IDs and pointee IDs are stable across save and reopen.
  Match by ID (D13). Some unmodeled IDs (NoteAlgorithms, a Drum Rack FileRef) change on
  reopen: noise.
- Found that Live keeps ID counters in memory between files in one session. Clash fixtures
  must be made in a fresh Live session.
- Built and checked fixtures in `engine/tests/fixtures/` (base, add_track a/b, param a/b,
  conflict a/b). Expected results in `engine/tests/fixtures/README.md`.
- Repo created; docs, gitignore and fixtures committed.

## Day 2 started (2026-11-07)
- Engine scaffolding: `engine/` with `pyproject.toml`, `src/als_engine/`, smoke tests
  (2 passed). Fixtures moved to `engine/tests/fixtures/`. Layout reasoning in D16.
- Learned: lxml (why a parser beats text search), how `import` finds installed packages,
  editable installs, why one shared venv needs CI to enforce the engine boundary.

## Next
Days 2–3 in PLAN.md: parse and diff.
1. ~~Engine package skeleton and pytest setup.~~ Done.
2. `load_als(path)`: decompress + parse. First decide: return raw XML text or an lxml tree?
   Then normalize; round-trip test on `base.als`.
3. Model tracks (list ID, name) and parameters (`Manual` + `AutomationTarget` Id).
4. Diff two versions, ignoring the noise list in ALS_FORMAT.md. Test against fixtures.

## Blockers / questions
- Should the content hash ignore noise (D14, open)? Decide before the upload endpoint.
- Spike 10b (optional): duplicate pointee IDs with a correct NextPointeeId.
- Untested: reopen and save with no change. Is the diff only noise?
