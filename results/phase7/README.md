# Phase 7 · First locked evaluation

**26 December 2026** · [Frozen plan and instructions](../../PHASE7.md) · [Summary and intervals](summary.json) · [Scenarios](scenarios.csv) · [Collections](sources.csv) · [Solver trials](solvers.csv) · [NIST graphics](nist.csv)

Q-Recover returned a byte-exact review candidate for **721 of 743 intact placements (97.04%)**. Of 775 full review candidates, **54 differed from the original**. All 54 came from the single-bit workload. The blind reader automatically accepted **zero**. Its error rate among accepted files is undefined. The 1% requirement remains unmet for unverified recovery.

## Scope and independence

The reader and protocol were frozen at [6d92009](https://github.com/sudip-005/Q-Recover/commit/6d920094d6e09d3d0a3ed057ffccaaa7b59a2821) before opening the two reserves for recovery. No fitting, cutoff changes or selection on this wave. The 45 Flowers and 20 Caltech reserve photos are now spent. The 160 new Pets and Imagenette photos passed file, decoded-pixel and perceptual duplicate checks against those reserves and 2,775 historical photos. The cumulative study reached 3,000 original photographs. This wave contains **225 distinct held-out photos** in 21 groups. The many placements, changes in encoding and duplicate copies are correlated.

The 83 primary 16 MiB NTFS images contain 935 placements, 743 intact and 192 damaged or unavailable. The 16 paired-copy controls increase the total to 99 images. All damage labels were checked against the actual allocation bitmap and source bytes. The experiments use controlled layouts, a small number of real deletion workloads, known collections and limited JPEG profiles. Photographer separation within Flowers cannot establish camera-model independence. Reserve new sources and camera groups for any future claim of generalization.

## Blind end-to-end comparison

| Engine | Exact / intact | Wrong full outputs | Partial exports | Wall seconds | Peak RSS, MiB |
|---|---:|---:|---:|---:|---:|
| Q-Recover review | 721 / 743 | 54 | 149 | 256.17 | 92.66 |
| Phase 3 baseline | 461 / 743 | 12 | 451 | 262.35 | 47.30 |
| PhotoRec 7.2 | 54 / 743 | 0 | 0 | 4.37 | 12.16 |

Full output is scored regardless of whether the tool designates it for review. The blind candidate mismatch fraction was 54/775 (6.97%). The 149 Q-Recover partials all matched the corresponding prefix. The evaluator checked source extents independently. PhotoRec also wrote two embedded thumbnail sidecars, tracked separately below. It ran in JPEG-only free-space mode on these NTFS fixtures. These workloads concentrate on fragmentation and do not estimate relative performance on arbitrary disks.

The paired advantage in exact recall was **34.99 percentage points** over the baseline (95% group bootstrap interval 31.67 to 38.22) and **89.77 points** over PhotoRec (87.62 to 91.66). Differences use 10,000 within-collection resamples of entire photo groups. These are conditional on this source and workload mix. On the older reserved volumes alone, Q-Recover and the baseline returned 353 and 352 exact files out of 359. Most of the overall difference came from the new scattered workloads.

| Primary workload | Exact / intact | Wrong full candidates |
|---|---:|---:|
| Flowers, seven layouts | 264 / 270 | 0 |
| Caltech, seven layouts | 89 / 89 | 0 |
| Fresh variable scatter | 152 / 160 | 0 |
| Fresh scatter with single-bit damage | 57 / 64 | 54 |
| Optimized 4:4:4 | 80 / 80 | 0 |
| Optimized 4:2:0 with restart rows | 79 / 80 | 0 |

The primary graph contained 2,402 of 2,494 eligible physical joins. The correct next action ranked first for 2,173 of those 2,402. Among 22 missed intact placements, two lacked required graph actions, five exhausted search budgets, one triggered a guard, twelve had ranking errors and two were otherwise unresolved. Categories follow the first observable obstacle in the scorer. A separate post-run probe found that one Flowers original failed strict decoder checks even with its exact input bytes. It contributed six misses across layouts, overlapping the ranking and unresolved counts. It remains in every denominator. No guard was relaxed.

## Integrity checks

| Evidence available | Outcome |
|---|---|
| One blind read | 2 of 54 incorrect full candidates warned, 14 warnings on 721 exact candidates |
| Extra copy on the same image, separate control | 55 of 55 decodable altered copies flagged, along with all 55 intact partners. The remaining 25 altered copies produced partials. |
| Controlled comparison to a clean read | 54 of 54 incorrect full candidates showed sector disagreement. No exact full candidate had a read conflict. The two existing visual warnings on intact controls persisted. |
| Independent pre-loss index | All 54 errors localized. The reader retained 3,130,161 of 3,157,809 bytes (99.12%) as verified ranges. Across the two indexed scenarios 209 of 224 intact files verified completely. Zero wrong full exports and zero erroneous saved ranges were observed. |

A copy conflict cannot identify the right version. Two reads can share the same persistent error. A verified range omits the entire affected sector. The reference experiments assume independent information that may be absent after deletion. The optional multi-read repair command came after the freeze and has synthetic regression coverage only. None of its outputs contribute to the table.

## Solvers and external fixtures

All 368 solver trials finished on 16 shared native scatter graphs, with identical candidate and score arrays per image. Beam recovered 152/160 under both budgets. Greedy recovered 144. Annealing, genetic search and QIEA returned 143–145 across seeds and budgets. Under 512 calls the paired beam advantage over mean QIEA was 4.79 points (95% interval 1.25 to 8.96). All methods had access to the common acceptance policy, including beam confirmation for alternatives. The comparison characterizes guarded pipelines. It cannot establish superiority over unrestricted implementations. The 75 ms runs are sensitive to system load.

On the six official [NIST CFReDS graphics fixtures](https://cfreds-archive.nist.gov/FileCarving/index.html), the standalone sector adapter and PhotoRec whole-space mode each returned 4 of 6 intact JPEG placements exactly. Both recovered L0, L1 and both L4 targets. Both missed L2 and L5 and withheld the incomplete L3 target. There were no extra outputs. These cases reuse two objects, have no NTFS allocation model and are excluded from all paired estimates.

## Audit notes

- The original wall timings include startup and export. Jobs shared one available CPU. Speed differences are descriptive. The initial outer memory readings captured the wrapper. A separate in-namespace profiling replay reproduced every exported filename and byte across 249 original tool runs and 12 NIST runs. The public tables use executable peaks. Blank memory values denote unprofiled diagnostics.
- Two PhotoRec JPEGs were absent from its XML. Each matched a thumbnail embedded in the same parent photo on two layouts. There were two possible byte locations per image. The scorer records every possible location without asserting unique provenance. Both count as extra previews, outside the XML full candidates. Unknown sidecars still fail verification.
- The original audit code incorrectly rejected nonoverlapping saved pieces from one file sharing a cluster. It now checks byte overlap within a file and cluster reuse across files separately. Corrections affected measurement and postprocessing only. No failed or missed recovery was removed.
- Python 3.12.16, NumPy 2.3.5, Pillow 13.0.0, dissect.ntfs 3.16, mkntfs 2022.10.3, Bubblewrap 0.12.0, Linux x86-64. The private evidence bundle reproduces the five numerical tables. Original images, photos, private seals and per-volume reports stay outside the public repository.
