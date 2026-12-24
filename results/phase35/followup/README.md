# Phase 3.5 follow-up | Recovery before GNN training

**On 80 new photos, exact recovery improved from 397/434 (91.47%) to 432/434 (99.54%) intact targets.** Both readers made zero wrong complete claims in this comparison. The revised reader returned two intact targets as partial files. A subsequent fix recovered both on replay. Use **99.54%** when citing the independent evaluation.

[Original reader](https://github.com/sudip-005/Q-Recover/commit/624aeb5c1759fc49711d8415686ee842e5520620) · [Frozen reader](https://github.com/sudip-005/Q-Recover/commit/82e4a74a40df9cbfa1b3a2b5a52ae946ce6ed5f7) · [Manifest hashes](release-seal.json) · [Scenario counts](summary.csv)

## Independent release check

We froze the reader and manifest hashes before either reader scanned these volumes. The check used 40 new Oxford-IIIT Pet and 40 new Imagenette photos. Each appeared in eight layouts, for 640 targets on 64 volumes. We excluded all 360 photos evaluated earlier in Phase 3.5. Across the resulting 440 photos, all decoded pixel hashes were distinct and the minimum difference-hash distance was 11 bits.

| Layout | Intact | Original exact | Frozen exact | Frozen partial | No export |
|---|---:|---:|---:|---:|---:|
| Clean four-piece | 80 | 80 | 80 | 0 | 0 |
| One random gap | 80 | 79 | 80 | 0 | 0 |
| Mixed gaps | 80 | 78 | 79 | 1 | 0 |
| Shuffled | 80 | 62 | 80 | 0 | 0 |
| Shuffled with mixed gaps | 80 | 64 | 79 | 1 | 0 |
| 512-byte overwrite | 0 | 0 | 0 | 80 | 0 |
| 4,096-byte overwrite | 0 | 0 | 0 | 80 | 0 |
| NTFS deletion and reuse | 34 | 34 | 34 | 6 | 40 |
| **All** | **434** | **397** | **432** | **168** | **40** |

All 168 partial exports matched original prefixes. Of 206 damaged targets, 166 yielded partial files and 40 lost their headers. The NTFS allocator fragmented 25 of the 80 files in its workload. All 600 exports passed source checks, including checks for allocated clusters and overlapping claims. The independent comparison used a single seed and two familiar sources. It cannot establish a universal error rate.

## Fix after the release check

Two random gap clusters contained JPEG end-marker bytes before other incompatible markers. Each extended a valid run by one cluster. The reader now tries a shorter run only after the original search and metadata retries fail, and only when the final cluster shows evidence of unrelated data. It preserves prior claims, validates the new chain and records rescued headers in `false_endings_recovered`.

On the **same 64 volumes**, the patched reader matched 434/434 intact targets. It returned 166 verified partials, made zero incorrect complete claims and exported nothing for the 40 lost headers. Only the two previously missed targets required the new retry. This is a regression result. The complete patched reader still needs a future blind evaluation. The 20-photo reserve and 45-photo Phase 7 partition remain unused.

[Replay on Pet](post-pets.json) · [Replay on Imagenette](post-imagenette.json)

## Phase 4 starting point

The frozen reader reproduced all 532 intact targets in the original three-source benchmark, including both previously missed clean cases and all 120 shuffled cases. On the [Flowers audit](flowers-audit.json) it recovered all 150 shuffled and 150 nonzero-gap cases. The [pilot training](pilot-train.json) and [validation](pilot-validation.json) replays matched 1,260/1,260 and 270/270 intact targets respectively. These are development results. The new retry had no eligible candidate on those volumes.

For Phase 4, measure candidate availability before ranking. The initial lists included 3,662/3,780 training joins and 787/810 validation joins. Additional searches and metadata retries supplied missing candidates. A GNN restricted to the initial lists would never see some correct edges. Keep splits at the original photo level, preserve the separate reserve, and track false completions alongside exact recovery. No GNN was trained in this phase.

## What the earlier checks found

We started from the [original Phase 3.5 reader](https://github.com/sudip-005/Q-Recover/commit/624aeb5c1759fc49711d8415686ee842e5520620). The [protocol](PROTOCOL.md) records the decision after each run. Each new group below contained 40 Oxford-IIIT Pet and 40 Imagenette photographs, with different photos and different fragmentation seeds each time. Each comparison used the same volumes for both versions.

| First use of new photos | Previous Phase 3.5 exact | Frozen revision exact | Wrong complete claims in revision | What we learned |
|---|---:|---:|---:|---|
| [A · coefficient checks](https://github.com/sudip-005/Q-Recover/commit/c8354b3ec8b97fa36fbe75a45c2796c9a65e9b35) | 388/427 | 421/427 | 1 | The main photo decoded with a damaged embedded thumbnail. Unrelated data interrupted long metadata. |
| [B · metadata correction](https://github.com/sudip-005/Q-Recover/commit/8a33c2afa84a2902610cfc4d2453cbe66f0109bd) | 415/437 | 437/437 | 2 | The widest search used the same wrong fragment chain for two damaged versions of one photo. |
| [C · conflict safeguard](https://github.com/sudip-005/Q-Recover/commit/5e01194763dcb61e84591989fd48455b17259e81) | 369/432 | 418/432 | 0 | A single unfinished header hid the remaining runs on a mixed volume. The combined edge limit also rejected a sharp photograph. |

The first two groups used smaller allocation holes and less free space. For C and the release check we used the original NTFS workload. One C volume ran out of usable space in the tighter configuration before evaluation. We rebuilt with the same selection and seed.

### What changed in the reader

- **JPEG validation.** The [decoder](../../../baseline/decoder.c) checks block means as it reads a prefix. For complete candidates it reconstructs samples before the decoder clips them to the display range. This can expose splices that still produce a viewable JPEG. The quantization tolerance is a heuristic.
- **Natural edges.** The reader estimates the photograph's texture from row changes away from JPEG block boundaries. The strongest interior change and the next two largest edge changes each have their own limit. A single strong edge no longer consumes the allowance for all three.
- **Fragment ownership.** The [search](../../../baseline/carve.py) rechecks nonlocal winners before assigning fragments. A wider retry can use distant unclaimed runs. If it must jump backward across another unresolved header, the reader withholds that candidate and records the conflict in `report.json`. Two neighboring JPEG tails can now be separated at an end marker.
- **Metadata.** An unfinished header no longer hides every later fragment in the same unallocated region. A separate pass preserves potential XML padding, recognizes likely random or repeated text residue, and retries long headers. Photoshop APP13 JPEG previews undergo an independent decode check. Opaque metadata can still contain undetectable edits.

## How to interpret these results

Only byte-for-byte matches on intact, unallocated originals count as exact recoveries. The scorer independently checks that each output reproduces its recorded disk offsets. A partial file contains at most one original cluster. A damaged file with a missing header may have no export. There is no mechanism to recover overwritten bytes. The false complete rate uses all complete claims as its denominator.

The evaluated sources, resizing conventions, file sizes and layout families are limited. Each photo contributes eight correlated targets. The two shuffled layouts use the same fragment order with different gap contents. In the NTFS workload, ntfs-3g performs the writes and deletions. The other layouts are controlled placements in free space on small NTFS volumes. Windows allocation, TRIM, large disks, progressive JPEGs and different file formats remain outside this benchmark.

### Replay and result files

Use the [Phase 3.5 setup and archives](../../../PHASE35.md#replay). Keep prior manifests in `../b35` and use new paths for the following commands. The final builder accepts one `--exclude` per earlier follow-up group. It checks the previous manifests against their seals and rejects repeated source groups. Earlier pre-release command-line options have been consolidated.

```bash
make
python -m pytest -q
python -m benchmark.followup ../sources35 ../b35 ../a
python -m benchmark.followup ../sources35 ../b35 ../b --exclude ../a
python -m benchmark.followup ../sources35 ../b35 ../c --exclude ../a --exclude ../b
python -m benchmark.followup ../sources35 ../b35 ../release --exclude ../a --exclude ../b --exclude ../c
for source in pets imagenette; do
  python -m benchmark.robust_run ../release "../out-$source" "$source" --jobs 4
  python -m benchmark.robust_score ../release "../out-$source" "$source" > "../result-$source.json"
done
```

Use the same release directory with separate builds and fresh output paths to compare versions. NTFS allocation and metadata may vary across builds. The published seals identify the original runs. The isolated reader receives the volume and its own output directory. The answer keys stay outside the reader.

[All scenario counts](summary.csv) · [New Pet results](release-after-pets.json) · [New Imagenette results](release-after-imagenette.json) · [Regression tests](../../../test_followup.py)

The CSV uses `reference` and `revised` for A, `final-before` and `final-after` for B, `check-before` and `check-after` for C, and `release-before` and `release-after` for the release check. The intermediate corrections on A and B are `corrected` and `guarded`. Rows beginning with `shipped` are replays on known data.

The `post` rows show the end-marker fix on the already evaluated release images. The current branch runs this fix by default. To reproduce the frozen comparison exactly, run the two linked reader revisions against the same release images.
