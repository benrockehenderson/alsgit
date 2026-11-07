# The .als format: what we know

Labels: **[verified]** tested in Live by me. **[observed]** seen in a real file, not tested
in Live. **[research]** reported by others, not yet tested by me. **[open]** unknown.

## Container
- `.als` is gzip-compressed XML. **[observed]**
- Gzip headers can contain a timestamp, so identical XML can produce different `.als` bytes.
  Always hash the decompressed, normalized XML. **[observed]**
- The test file (Tiga set) had CRLF line endings, saved on Windows. Preserve line endings
  when writing. **[observed]**
- The root element records the creating version, e.g.
  `<Ableton MajorVersion="5" MinorVersion="11.0_436" Creator="Ableton Live 11.1.5" ...>`.
  **[observed]**
- Live refuses sets saved by a newer version. Pin one Live version. **[research]**
- **Pinned version: Ableton Live 12.4.16 Intro.** All fixtures are saved and all results
  verified in this version.
- Parse → serialize with lxml → recompress produced a set Live opened. **[verified]**

## Two ID spaces

### 1. List IDs (local)
Tracks, clips, clip slots, envelopes, events, scenes etc. carry small `Id` attributes,
e.g. `<MidiTrack Id="20">`, `<ClipEnvelope Id="3">`. Unique within their own list.
- Duplicate track IDs → Live: *"is corrupt and cannot be loaded. (Non-unique list ids)"*
  **[verified]**
- Group membership refers to a group track's list ID: `<TrackGroupId Value="22" />`.
  Remap this if a group track's ID changes. **[observed]**

### 2. Pointee IDs (global)
Every element whose tag contains `Target`, plus `<Pointee>`, carries an ID that must be unique
across the whole set. Examples: `AutomationTarget`, `ModulationTarget`,
`VolumeModulationTarget`, and dotted tags like `ControllerTargets.1` (a third-party plugin).
- **Gotcha:** a `\w+` regex misses dotted tags. Match `[\w.]+`. **[observed]**
- **Gotcha:** read the `Id` attribute, not "any number on the line". `ControllerTargets.12`
  has a number in its tag name; grabbing it produced 131 fake "duplicate" IDs. **[observed]**
- `<NextPointeeId Value="N" />` near the top of `<LiveSet>` must be greater than every
  pointee ID. In the Tiga set: 2,469 pointee IDs, max 26564, NextPointeeId 26565. **[observed]**
- Live rejects a stale NextPointeeId. **[verified]** (spike 11, Live 12.4.16):
  *"is corrupt and cannot be loaded. (NextPointeeId is too low: 26871 must be bigger than
  27557)"*. A merge must always raise NextPointeeId above the highest pointee ID.
- Whether Live rejects duplicate pointee IDs on their own: **[open]**. Spike 10 was meant to
  test this, but its NextPointeeId was also too low, so Live rejected it for that reason first
  (*"NextPointeeId is too low: 26871 must be bigger than 27251"*). Needs a file with duplicate
  pointee IDs and a correct NextPointeeId (spike 10b). Not blocking: the engine renumbers
  anyway and the validator rejects duplicates.

### References into the pointee space
Automation envelopes point at targets: `<PointeeId Value="25998" />`. When renumbering
a copied track, remap these to the new IDs or automation silently detaches.
All refs in the Tiga set resolved to existing targets. **[observed]**

### Note IDs
MIDI notes carry IDs within a clip (`NoteId="..."`) and there is a `NoteIdGenerator`.
Live refuses sets with non-unique note IDs. **[research]** Only matters for note-level merges.

## Other content
- Third-party plugin state: hex-encoded binary in `<Buffer>` elements. Treat as one opaque
  value: if both branches changed it, it's a conflict. Tiga set: 2 buffers, ~3 KB. Other
  plugins can be far larger. **[observed]**
- Samples are referenced by path (`<FileRef>` with `<RelativePath>`), relative to the project
  folder. Audio is not inside the `.als`. **[observed]**
- Mixer values: e.g. `<Mixer>` → `<Volume>` → `<Manual Value="0.25" />` (linear gain,
  1.0 = 0 dB, 0.25 ≈ −12 dB); `<Pan>` → `<Manual Value="-0.5" />`. Editing both from
  different branches and merging worked. **[verified]**
- Routing targets are strings (`AudioOut/GroupTrack`, `AudioOut/Master`), not track IDs.
  **[observed]**

## Size (Tiga set)
1.25 MB XML → 82 KB gzipped (~15:1). Dense tracks dominate: the two bass tracks and Dist Perc
are ~75% of the XML. A full snapshot per commit is fine at this scale.

## Spike results (Tiga set, open-only)
First run in a Live 12 trial. 06, 09, 10 and 11 rechecked in Live 12.4.16 Intro.
| File | What it tests | Result |
|---|---|---|
| 01_roundtrip_raw | decompress → recompress | **[verified]** opens |
| 02_roundtrip_parsed | lxml parse → serialize | **[verified]** opens |
| 03_branch_A / 04_branch_B | track copies, renumbered IDs, colliding with each other | valid per validator |
| 05_merge_naive | B's track pasted into A unchanged | **[verified]** rejected: Non-unique list ids |
| 06_merge_AB | track ID + pointee IDs renumbered, NextPointeeId raised | **[verified]** opens, both tracks (12.4.16) |
| 09_merge_CD | Vox volume from C + Bass 1 pan from D | **[verified]** both changes present (12.4.16) |
| 10_pointee_dups_only | unique track ID, 306 duplicate pointee IDs | **[verified]** rejected, but for stale NextPointeeId; duplicates untested |
| 11_stale_next_pointee_id | all IDs unique, NextPointeeId not raised | **[verified]** rejected: NextPointeeId is too low |

## ID stability test (Live 12.4.16, new set: 2 MIDI, 2 audio, 2 return tracks)
Files in `~/Desktop/stability_base Project/`: `base` (Reverb on track 1), `changed` (Save As
in the same session after moving the 3-Audio volume fader), `deleted` (base reopened, Reverb
deleted, Save As).

- **Track list IDs and pointee IDs are stable across save, and across close/reopen/save.**
  None changed in either diff. Match tracks and parameters by ID. **[observed]**
- Volume change = one line: `3-Audio` → `Mixer` → `Volume` → `Manual` `1` → `0.0708`.
  **[observed]**
- Deleting the Reverb removed its 54 pointee IDs (22192–22245). `NextPointeeId` stayed at
  22246, leaving a gap. Live doesn't lower the counter, and gaps are fine. **[observed]**
- **Not all IDs are stable:** `<NoteAlgorithms>` → `NamedRemoteableKeyMidi Id` (MIDI tool
  parameters, set-level) were renumbered in `deleted` (e.g. 15–19 → 20–24) but not in
  `changed`. Likely renumbered on load. Not modeled: treat as noise and pass through.
  **[observed]**
- The two ID spaces really are separate: `<AudioTrack Id="8">` and the Main track's tempo
  `<AutomationTarget Id="8">` coexist. **[observed]**
- Tempo and time signature targets on the Main track have small IDs (8, 10), not from the
  high counter range. Automation on them: `<PointeeId Value="10" />`. **[observed]**
- Live 12 calls the master track `<MainTrack>` (no `Id`). There is also a `<PreHearTrack>`.
  **[observed]**

### Live keeps ID counters in memory between files **[observed]**
Two "add a track" branches made from the same base in one Live session got track IDs 14 and
15 and different pointee ranges. After quitting Live and remaking the second one, both got
track `Id="14"` and the same 159 pointee IDs (25863–26021). Real collaborators on separate
machines will clash like this. Build clash fixtures in a fresh Live session.

### Noise: changes on save that aren't musical **[observed]**
`IsContentSelectedInDocument`, `TrackUnfolded`, `SelectedDevice`, `SelectedEnvelope`,
`CurrentTime`, `AnchorTime`, `OtherTime`, `HighlightedTrackIndex`,
`LastSelectedTimeableIndex`, `LastSelectedClipEnvelopeIndex`, `ScrollerPos`, `ClientSize`,
`MixerInArrangement`, `NextColorIndex`, `NoteAlgorithms/*/NamedRemoteableKeyMidi/@Id`,
and the Drum Rack's `SourceContext/OriginalFileRef/FileRef/@Id` (31 → 32 on reopen).
The diff engine ignores these.
- `NextColorIndex` is a counter for auto-colouring new tracks. Not musical, but a merge that
  adds tracks could take the higher value.
Open: should the content hash ignore them too? See DECISIONS.md.

## Open questions
- [x] **ID stability:** track and pointee IDs are stable. Match by ID. See above.
- [ ] Save the same set twice with **no** change after a reopen. Is the diff only noise?
- [x] Results of spike files 10 and 11.
- [ ] Spike 10b: does Live reject duplicate pointee IDs when NextPointeeId is correct?
- [ ] What else changes on every save (timestamps, view state)? Exclude noise from diffs.
      Started: see the noise list above. Grows as we see more saves.
