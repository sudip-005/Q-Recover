# Phase 7.2 · Recovery without a pre-loss catalog

## Results

The [frozen reader](https://github.com/sudip-005/Q-Recover/commit/f8966b5677238dcd55528a56a095b97021ccab60) recovered **113/128 intact photos (88.28%)** with deep review and **94/128 (73.44%)** with standard review. All 94 previous successes were retained. Nineteen additional photos were exact and 15 remained partial. Neither reader produced an incorrect full candidate on these intact volumes. No full candidate was automatically accepted.

| New photos | Standard | Deep |
|---|---:|---:|
| Flowers, long metadata | 28/48 | 38/48 |
| Pets, long metadata | 34/48 | 43/48 |
| Imagenette, ordinary headers | 32/32 | 32/32 |

The paired gain was 14.84 percentage points. The stratified 95% bootstrap interval was 9.38 to 20.31 points across the 16 groups. This describes the selected conditions. The photos come from familiar collections and the trial oversamples large headers. It cannot establish new-device performance or rule out overfitting. It is not directly comparable to the original 97.04% Phase 7 figure. Checkpoints stayed fixed throughout.

### Corruption and the cost of extra recall

Every row below has 128 targets. A full candidate can decode while still being wrong. Exact content was checked against the original file at the same header after recovery.

| Condition | Exact full files | Incorrect full files | Wrong files with warnings | Wrong files without warnings | Partial |
|---|---:|---:|---:|---:|---:|
| One damaged read, standard | 0 | 71 | 2 | 69 | 57 |
| One damaged read, deep | 0 | 81 | 2 | 79 | 47 |
| One damaged read with a spare cluster, deep | 3 | 67 | 67 | 0 | 58 |
| Three independently damaged reads, deep | 113 | 0 | 0 | 0 | 15 |

**Single-read silent corruption remains unresolved.** The deeper search also exposes more damaged content. The additional visual test did not improve the number of warnings in the new single-read trial. Keep deep review optional. Every full result stays unverified without external proof. The automatic error rate is undefined at zero acceptances, so the 1% requirement is unmet.

In the artificial spare-cluster condition, two of the three exact outputs also drew warnings because conflicting bytes survived. The original placement scoring counts every output from a damaged target as wrong. After observing this discrepancy, the audit compared all output bytes and recomputed separate `content_exact`, `content_wrong` and associated warning counts. The published JSON preserves both metrics. This scoring correction did not change the reader.

With three differently corrupted reads, 379 disputed sectors were resolved and all 16 combined volumes matched the intact image bytes. All 113 full files carried read-disagreement warnings. A post-trial negative control repeated the same damaged image three times. **All 128 shared errors survived** the comparison. A majority can be wrong and identical copies provide no independent evidence.

### Historical 32-photo replay

Standard review recovered 20/32 intact photos and one extra thumbnail. Deep review recovered 30/32 and excluded the declared thumbnail. Under single-bit damage, the earlier 15 changed photos and one preview became 23 damaged full candidates, three flagged and 20 unflagged. These photos helped identify the metadata issue and are development evidence only.

## Protocol fixed before new scoring

Use the frozen Phase 4.1 checkpoints and the 512-call first pass. Preserve the earlier locked results. The 32-photo camera-tag check informed development. Report its replay separately. Never use it as confirmation. No new model is fitted. The additional DC warning uses the upper 97.5% order statistic of the 210 intact pilot training photos, with no damaged examples used to set the cutoff.

Use seed 720301 and the three pinned archives. Exclude the previous 3,032 photos and check digest, RGB identity and perceptual hash distances above five. Seal 48 previously unused Flowers and 48 Pets JPEGs with scan offsets beyond 4 KiB, plus 32 ordinary-header Imagenette controls. This is a stress test within existing collections. Camera independence is unknown.

Each group of eight gets one variable shuffled layout of 2–6 fragments. Compare the old and new readers on the same intact image and on a copy with one random scan bit changed per photo after the first cluster. Separately test three simulated acquisitions of the stationary image with independently drawn single-bit changes in every file on every read. The reader sees only those three damaged inputs. As a separate redundancy experiment, put one intact copy of each affected cluster into unallocated space on the first damaged image. These are deliberately favorable conditions for detecting disagreements. They do not represent the availability of duplicates on real devices.

Run the reader in isolation from originals and labels. Check physical extents, output digests, allocation, overlap and partials. Count exact placements, misses, extra files, every incorrect full candidate, warnings on correct and incorrect candidates, and approvals. Check the three-read combined image against the clean image after recovery and independently verify majority support and physical source sectors. Keep the 1% acceptance gate closed. Never present rejection as a correct recovery.

Report paired differences by group and source. Use 10,000 stratified bootstrap replicates of whole groups with seed 720301 for the intact recall difference. Do not tune after opening these results. The first unscored temporary manifest began with 57c1700b. After the workspace reset the fixture builder reran with the same sources and seeds on newly formatted NTFS images. Freeze the replacement manifest 302e57645b2b073b15e09ea4169a5d77db18e6d558001e17e248b9d35d9482f6 before any new scoring.

## Run the reader

Use the [Phase 6 setup](PHASE6.md) and a fresh output folder for each run. Work on read-only image copies. The existing reader command stays available to reproduce the earlier studies.

```bash
python -m phase6.reader disk.img artifacts/deep --deep
python -m phase6.reader read-a.img artifacts/three --read-set read-b.img read-c.img
```

- **One image.** Deep review adds a bounded search for headers split inside long application segments. It parses JPEG segment lengths and EXIF thumbnail locations, checks embedded streams, and rechecks physical ranges. A competing claim, tied path or unfinished search leaves the original decision in place. The retry allows 8,192 probes and 128 MiB of candidate data per header, with a volume guard after 1 GiB. It can take longer than standard review.
- **Warnings.** A change in the brightness or color predictor can shift a sequence of decoded blocks. A new check looks for that step across the scan order. A separate check compares full 512-byte scan sectors against other free clusters. A one-bit disagreement with an identical, varied neighboring sector triggers a warning. A short sector, low-variation neighbor, overwritten duplicate or unmatched position can defeat this check. The report identifies limited scans. A disagreement cannot identify which version is correct.
- **Three images.** Use three independent acquisitions of one stationary NTFS volume. The mode requires matching geometry and allocation. It rejects changes in allocated space, excessive differences and unsupported sectors. Each selected sector must exist in full in an input and each byte must agree with at least two reads. The report records all three input digests and the source indices for disputed sectors, numbered from zero. Other sectors agree in every read. If two whole images are identical while the third differs, the reader refuses to use a possible copy as a deciding vote.
- **Interpretation.** The reader saves unverified full files in the review directory with the extension `.candidate`. A clear screen or agreement between reads cannot certify the original. If a trusted pre-loss digest or catalog exists, use the [independent verification path](AUDIT.md#recovery-options) separately. Do not create evidence from the file under review. The current scope is controlled NTFS images up to 256 MiB with 4 KiB clusters and baseline JPEGs up to 4 MiB.

## Reproduce the checks

The [aggregate results](results/phase72/results.json) contain no private source identities. Extract the evidence ZIP to a folder named `records72` alongside this repository. With the project environment and compiled decoder, run these commands from the repository root.

```bash
python -m pytest -q
python -m phase7.report72 ../records72 ../recomputed72
cmp results/phase72/results.json ../recomputed72/results.json
```

This checks the record inventory and recomputes the tables from individual outcomes. To repeat the physical recovery trial, obtain the pinned archives from [Phase 2](PHASE2.md) and [Phase 3.5](PHASE35.md). Use the Linux research environment with NTFS tools and Bubblewrap. The builder verifies the exclusion list and recomputes the photo identities, cluster maps and damage locations. Independent NTFS formatting can change whole-image hashes.

```bash
python -m phase7.rebuild72 ../records72 ../sources35 ../flower_photos.tgz ../transfer72
python -m phase7.trial72 ../transfer72 ../trials72 --jobs 2
python -m phase6.shift ../pilot
```

The last command checks the warning cutoff on the original pilot training split. The optional historical camera replay uses the [earlier private inputs](AUDIT.md#reproduce) and `python -m phase7.trial72 ../cameras71 ../replay72 --camera`. The post-trial repeated-error control is available as `phase7.rebuild72.persistent`. It tests the comparison step using three copies of each damaged image. The combined bytes are identical to those scored in the single-read trial.
