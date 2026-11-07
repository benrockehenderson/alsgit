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
- Built and checked fixtures in `tests/fixtures/` (base, add_track a/b, param a/b,
  conflict a/b). Expected results in `tests/fixtures/README.md`.
- Repo created; docs, gitignore and fixtures committed.

## Next
Days 2–3 in PLAN.md: parse and diff.
1. Engine package skeleton and pytest setup (fill in the Tests command in CLAUDE.md).
2. Decompress + normalize; round-trip test on `base.als`.
3. Model tracks (list ID, name) and parameters (`Manual` + `AutomationTarget` Id).
4. Diff two versions, ignoring the noise list in ALS_FORMAT.md. Test against fixtures.

## Blockers / questions
- Should the content hash ignore noise (D14, open)? Decide before the upload endpoint.
- Spike 10b (optional): duplicate pointee IDs with a correct NextPointeeId.
- Untested: reopen and save with no change. Is the diff only noise?
