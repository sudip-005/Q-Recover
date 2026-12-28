# System audit after Phase 7

## New camera-tag check

This is a development follow-up. Preserve the [original locked evaluation](results/phase7/README.md) at commit 691883f. No evaluation photos are training inputs. Keep the released prefix checkpoints, 512-call beam and disabled automatic approval policy. The six deduplicated training runs are experiments only.

Check the 3,000 previous original digests against the historical photos and pinned archives. Select at most 40 new eligible native baseline JPEGs with one distinct normalized EXIF model tag per photo, excluding all observed previous tags and exact, pixel and near-duplicate matches. Use seed 71073 and files of 16,384 to 512,000 bytes from the pinned Pets and Imagenette collections. The selection produced 32 photos in four groups. Only 34 historical photos carried readable model tags. This checks novelty among observed labels. It cannot establish camera independence where metadata is missing.

For every group, create a new shuffled variable layout and a matching image with one random scan bit changed after the first cluster in every photo. Record the private manifest before recovery. Count all intact and damaged targets, review candidates, incorrect candidates, warnings, saved ranges and withheld files. Run the ordinary blind reader first. In a separate process, test recovery using the trusted pre-loss digest catalog. Check exact content, saved offsets, allocation, overlap and coverage independently. Never use the catalog in the blind run or combine its results with blind recall. Do not revise either algorithm in response to the new evaluation scores.

## Findings and fixes by phase

| Phase | What changed |
|---|---|
| 1 | Reject inconsistent JPEG component and scan headers, malformed NTFS runs, invalid file flags and unsupported streams. Validate allocation and image bounds before copying. |
| 2 | Score intact and damaged targets individually when a file is missing. Count surviving bytes within the actual file length, including a short final cluster. Check duplicate targets and headers. |
| 3 and 3.5 | Check reported PhotoRec sizes, output status and actual source extents. Reject overlapping ranges and reuse of allocated or already claimed clusters. |
| 4 | Reject conflicting graph labels, split overlap, malformed graphs and nonfinite values. Check source, pixel and near-duplicate identities when new provenance is available. Deduplicate within each split and bound context probing. |
| 5 | Compare paths by their physical extents. A cut search cannot block another header by claiming its continuation. Validate budgets and resolve frozen model paths from the package. |
| 6 | Keep blind candidates in review regardless of confidence. Recheck input references before publication and account for shared clusters across partial outputs. Flag possible embedded previews in the viewer. |
| 7 | Check archived counters against individual outcomes and image pairings. Expand bounded raw recovery across distant gaps. Add independent indexed recovery and reproducible regression checks. |

### Rechecks

- **240 tests passed.** On 99 prior NTFS images, all 1,084 output decisions matched the archive on status, digest, warning and physical extents. The 83 primary images still gave 721/743 exact intact placements in blind review. The 54 incorrect full candidates remain in review. The other 16 images are copy controls.
- With a simulated pre-loss index on those 83 images, **741/743** intact placements were byte-exact and mapped to the correct header. Of these, 735 passed as JPEGs and six placements of one original stayed in separate `.verified` files. Two intact placements had ambiguous first clusters. Of 192 damaged placements, 179 yielded verified partials and 13 were withheld. No incorrect complete file or mismatched saved range was observed.
- The NIST raw regression now recovers **6/6** intact placements, up from 4/6. Levels 2 and 5 improved. The incomplete level 3 object stayed withheld, with zero extra outputs across the six cases. These cases reuse two objects and informed debugging. The [original score](results/phase7/README.md) stands.
- Different gap layouts repeated the same graph inputs within the development splits. Deduplication reduced training from 242 to 232 and validation from 37 to 34 graphs. This repetition did not demonstrate train/validation leakage. Across seeds 42–44, the local model ranked 929–935 of 1,099 available joins first and the prefix model ranked 1,047–1,049 first. These are development results. Legacy archives lack the new per-photo provenance and no deployed weights changed.

### New camera-tag results

The recovery code and selection protocol were fixed at [31a675e](https://github.com/sudip-005/Q-Recover/commit/31a675ecb79c8f8ee1a7e93ffd1b474a47ba238a) before scoring. The trial used 32 distinct photos in two paired conditions on eight NTFS images. See [aggregate counts](results/phase71/audit.json).

| Condition | Blind review | Independent pre-loss index |
|---|---|---|
| 32 intact photos, 2–6 fragments | 20 exact (62.5%), 12 missed, one extra preview | 32 exact, no extra files |
| Same 32 with single-bit damage | 15 damaged full candidates and one extra preview | 32 partials, no complete files, 3,113,504 of 3,129,571 bytes verified (99.49%) |

Nine intact misses exhausted the search budget, two involved ranking and one lacked a retrieval candidate. On a subsequent inspection, the added viewer advisory identified the same 5,500-byte embedded preview in both conditions. It leaves decisions and scores unchanged. Physical containment alone cannot establish file ownership.

**Blind generalization and silent corruption remain open.** No blind output was automatically approved. The error rate among accepted blind files is therefore undefined, and the 1% requirement remains unmet. A valid decode can hide a changed bit. The sample is small, uses two previously seen collections and cannot establish performance on unrelated devices. Reusing these cases for further development requires a fresh independent evaluation for any subsequent generalization claim.

## Recovery options

Use the [reader setup](PHASE6.md) and a read-only image copy. Use a fresh output directory for each run.

```bash
python -m phase6.reader volume.img artifacts/review
```

For data you can inventory **before loss**, store a trusted catalog separately. The indexed command can locate matching bytes even when the blind ranker never found the right path.

```bash
python -m phase6.catalog trusted.json originals/*.jpg
python -m phase7.indexed volume.img trusted.json artifacts/verified
```

The indexed path targets controlled NTFS images up to 256 MiB, 4 KiB clusters and baseline JPEGs up to 4 MiB. It requires a unique placement with at least 75% matching sector checks per cluster, skips allocated clusters and excludes conflicting assignments. Every exported sector is independently matched, including short final sectors. Missing or ambiguous initial sectors withhold the file. A gap splits output into separate `.partial` ranges. A complete digest match still requires JPEG validation. A failed continuity or XMP check keeps those exact bytes under `.verified`. Matching content cannot prove ownership or restore absent bytes. A catalog built from a recovery candidate cannot serve as independent evidence.

## Reproduce

Extract the private audit ZIP so that `../records71/inventory.json` exists. Rebuild the numerical summary with the research environment from the repository root.

```bash
python -m pytest -q
python -m phase7.verify71 ../records71 ../recomputed71
cmp results/phase71/audit.json ../recomputed71/audit.json
```

The inventory detects changed records. Rechecking original bytes requires the private fixtures. With the [Phase 7 inputs](PHASE7.md) and empty output paths, the following commands rerun the trials. Use the frozen commit for the exact pre-advisory camera reports.

```bash
python -m phase7.cameras ../sources35 ../pilot ../b35 ../prior7/prior.json ../wave7 ../evidence7/seal.json ../cameras71
python -m phase7.recheck ../cameras71 ../cam-results71
python -m phase7.recheck ../wave7 ../recheck71 --seal ../evidence7/seal.json
python -m phase7.replay ../wave7 ../evidence7 ../blindreplay71
python -m phase7.nist ../nist7 ../nist71
```
