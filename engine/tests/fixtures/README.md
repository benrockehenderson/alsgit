# Fixtures

Real sets saved by **Ableton Live 12.4.16 Intro**. Every branch was made by opening `base.als`,
making one change, and using Save As. Never edit these by hand: they are the ground truth for
what Live writes.

## base.als

| Track | Type | List Id | Devices |
|---|---|---|---|
| Drums | MIDI | 12 | Drum Rack (kit) |
| Bass | MIDI | 13 | Drift |
| Vox | Audio | 8 | Reverb |
| A-Reverb, B-Delay | Return | 2, 3 | Live defaults |

`NextPointeeId` = 25863 (highest pointee ID 25862). All volumes at 1.0 (0 dB).

## Branches and expected results

| Pair | Change in a | Change in b | Expected merge |
|---|---|---|---|
| `add_track_a` + `add_track_b` | adds MIDI track **Keys** | adds MIDI track **Pad** | clean: both tracks present |
| `param_a` + `param_b` | Drums volume 1 → 0.251188606 (−12 dB) | Vox Reverb `DecayTime` 1200.00012 → 6528.69434 | clean: both changes present |
| `conflict_a` + `conflict_b` | Bass volume 1 → 0.5011872053 (−6 dB) | Bass volume 1 → 0.251188606 (−12 dB) | one conflict on Bass volume |
| `rename_a` + `rename_b` | renames Vox (track 8) → **Lead Vox** | renames Vox → **Main Vox** | one `track_rename` conflict on track 8 |

Rename changes both `Name/EffectiveName` and `Name/UserName`. `base` + `base` + `rename_a`
(only theirs renamed) should merge cleanly to a set with Vox called Lead Vox.

**Save all fixtures from the same folder.** Sample and preset `RelativePath`s are written
relative to where the set is saved, so a Save As into a different folder rewrites them all
(ALS_FORMAT.md).

## Deliberate ID clash in the add-track pair

`add_track_b` was made after quitting and reopening Live, as a second collaborator would be.
Both new tracks therefore have list `Id="14"`, and both use the same 159 pointee IDs
(25863–26021), with `NextPointeeId` 26022. A merge must renumber one track's list ID and all
its pointee IDs, remap its `PointeeId` references, and raise `NextPointeeId`.

## Noise

Every branch also contains non-musical changes (selection, scroll position, playhead, etc.).
The full list is in `docs/ALS_FORMAT.md` under "Noise". Diffs should ignore them.
