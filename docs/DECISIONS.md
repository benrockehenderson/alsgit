# Decisions

Format: what I decided, why, what I rejected. Newest at the bottom.

## D1. Build version control with semantic merge for Ableton Live Sets
**Why:** Real, recurring producer problem. Splice Studio offered versioning but shut down in 2023;
current tools either work with stems only or diff locally. Nobody has published a working
merge. A naive merge is rejected by Live (verified), so a semantic engine is required.
**Rejected:** plugin audit tool (several exist), sample license tracker (less technical depth),
audio-to-preset matching (crowded, needs ML), MIDI library search (strong backup idea).

## D2. Ableton, not Logic or REAPER
**Why:** .als is gzipped XML, readable and writable; merged output verified in Live.
**Rejected:** Logic (undocumented binary ProjectData, only partly reverse-engineered);
REAPER (easier format with GUIDs, but less used by electronic producers).

## D3. Version the .als only, not audio
**Why:** Fits the time budget; removes large uploads. Producers share samples once via
"Collect All and Save".
**Trade-off:** Collaborators must have the samples. Storage stays generic so audio can be added.

## D4. Merge engine is a standalone Python package
**Why:** Testable without a web server or database; reusable from a CLI or worker later.

## D5. Supported merge subset; everything else is a conflict
**Why:** A small correct merge beats a broad buggy one. Supported: added/deleted tracks,
mixer and device parameters. Plugin state blobs are opaque: both changed → conflict.

## D6. Validator gates all output
**Why:** Never hand back a set Live would reject or that silently breaks automation.
Rules come from ALS_FORMAT.md.

## D7. Content-addressed storage, hashing normalized XML
**Why:** Identical content stored once. Hash decompressed XML because gzip headers vary.
**Next step (not now):** store each track and large plugin state as separate objects,
like git trees, so a one-fader change doesn't store the whole set again.

## D8. Merges run synchronously, with a status record
**Why:** Sets are ~100 KB and merge in under a second; a queue adds infrastructure with no
benefit at this scale. A `merges.status` column keeps the door open to SQS + a worker.

## D9. EC2 + Docker, RDS Postgres, S3, all in Terraform
**Why:** Smallest setup I can fully explain while learning AWS.
**Rejected for now:** ECS/Fargate, CDN. Described in README as how I'd scale.

## D10. Login with Flask sessions + Werkzeug password hashing
**Why:** Collaboration needs users; no extra libraries beyond Flask's own dependencies.

## D11. Secrets in AWS Secrets Manager; Terraform state in encrypted private S3
**Why:** No passwords in code or config. Terraform state can contain secrets.

## D12. Pin one Live version
**Why:** Live refuses sets saved by newer versions. Fixtures and support target one version.
**Version:** Ableton Live 12.4.16 Intro.

## D13. Match tracks and parameters by ID
**Why:** The stability test showed Live keeps track list IDs and pointee IDs unchanged across
save and close/reopen (ALS_FORMAT.md). Matching by ID is simpler and more reliable than
matching by structure or name.
**Rejected:** matching by track name (users rename tracks, names can repeat) or position
(tracks get reordered).
**Caveat:** IDs only match within one history. Two branches can give *different* new tracks
the same ID, so a new ID in both branches is two added tracks, not one shared track.

## D14. Diffs ignore non-musical noise (hash: open)
**Why:** Every save changes selection, scroll and playhead state. A change only counts if it
changes what you hear. The noise list lives in ALS_FORMAT.md.
**Open:** should the content hash ignore noise too? Yes: re-saving with a different
selection isn't a new version. No: the stored file should be exactly what was uploaded.
Decide before building the upload endpoint.

## D15. Docs live in the repo
**Why:** They record verified format facts and decisions, and are backed up with the code.
An early `.gitignore` had `*.md`, which would also have blocked the README. Removed.

## D16. Engine is its own installable project: `engine/`, src layout, one shared venv
**Why:** `engine/pyproject.toml` lists only what the engine needs (lxml; pytest for dev),
so the "no Flask in the engine" rule (D4) is written into the packaging. The backend
installs the engine like any other dependency. The src layout means tests run against the
installed package, not whatever sits in the current folder.
**Names:** folder `engine/`, distribution `als-engine`, import `als_engine`.
**Trade-off:** one `.venv` at the repo root for everything is simpler, but once Flask is
installed there it hides a stray `import flask` in the engine. CI enforces the boundary
instead: the engine job installs only `engine[dev]` in a fresh environment.
**Rejected:** one package containing both engine and web code (boundary by convention only);
a venv per part (enforces locally, but constant switching).
**Also:** fixtures moved from `tests/fixtures/` to `engine/tests/fixtures/`, next to the
tests that use them.
