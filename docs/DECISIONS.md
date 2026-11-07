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
