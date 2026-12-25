# Phase 6.1 | Silent corruption and surviving byte ranges

**Keep automatic acceptance disabled without independent verification.** A JPEG can open and look normal after a bit changes. On fresh stress volumes, the visual detector flagged 6 of 190 wrong full candidates from the bit-damage workloads. An independently supplied block index isolated the damaged sectors of all 190, retaining 12,174,585 of 12,272,324 candidate bytes (99.20%) in verified ranges. None of those 190 files was declared complete.

[Run the reader](../../PHASE61.md) · [Protocol](PROTOCOL.md) · [Pre-confirmation commit](https://github.com/sudip-005/Q-Recover/commit/d359aa8d72368b01f180720935ee73353701fad1) · [Validation](validation.json) · [Confirmation](confirmation.json) · [Replay](replay.json)

## What was measured

The study used 480 new photos, split equally across Pets and Imagenette. We excluded 2,295 previous photos and checked exact, decoded and perceptual hashes. Each group of ten stayed together across three NTFS layouts with identical physical placement. The two stress variants each damaged six of the ten files. Single-bit flips occurred in the scan after the first cluster. Three-bit changes occurred in a 16-byte scan window that could include the first cluster. The 20-photo reserve and 45-photo Phase 7 partition were left untouched.

The screen measures discontinuities on several sides of an 8 × 8 block relative to other boundaries in the same image. It also tests for sustained changes across chroma rows. It uses native spacing for the common sampling patterns. The detector runs on full candidates and skips unsupported colors, very small images and images over four megapixels. It cannot detect every plausible coefficient change. On the older fitting data, 90 of 108 altered images that still decoded changed at most 64 pixels each.

The detector was developed using earlier fitting photos. On 160 new validation photos, the warning threshold was set at the 99th percentile of the 155 exact candidates in the intact control. One of those 155 triggered a false alarm. We [locked the cutoff](lock.json) before the 320-photo confirmation. The GNN, beam search, confidence estimator and automatic abstention policy did not change. A separate offline scorer checked source ranges, ownership and exact bytes. The screen had no access to originals, clean controls or reference indexes.

## Frozen confirmation

| Workload | Exact / intact | Wrong full candidates | Warnings on wrong | False alarms on exact | Impure / all partials |
|---|---:|---:|---:|---:|---:|
| Intact control | 302 / 320 | 1 | 0 | 2 | 0 / 17 |
| Single bit | 118 / 128 | 125 | 4 | 1 | 0 / 77 |
| Three bits | 112 / 128 | 65 | 2 | 2 | 4 / 138 |
| Total | **532 / 576** | **191** | **6** | **5** | **4 / 232** |

- Blind search reconstructed 92.36% of intact targets exactly. It produced 723 full candidates, 232 partials and 5 targets without output. The hypothetical strategy of accepting every unflagged full file would make **185 errors in 712 claims (25.98%)**. That exceeds the 1% limit. Actual unassisted complete coverage was **0/960** and the error rate was undefined.
- The visual detector flagged **3.16%** of wrong candidates in the two bit workloads (group bootstrap 95% interval 1.15% to 5.10%). False alarms occurred on 5 of 532 exact candidates (0.94%, interval 0% to 2.44%). Five of the six warnings had an unflagged exact control at the same header. The sixth had no such comparison. Resampling preserved all variants of each group, with 16 groups sampled with replacement per collection and 10,000 draws. See [group counts](groups.csv) and [intervals](intervals.json).
- These rates describe an intentionally severe mixture of faults on small controlled images. They cannot estimate real drive prevalence, prove generalization to new cameras or guarantee a false alarm limit. Validation caught 5 of 97 incorrect candidates versus 6 of 191 on confirmation. Accuracy remains weak without a trusted reference.

## Independent block inventory

This diagnostic simulated a complete, trusted inventory created from the originals. It ran **after** the blind decisions. The index carries whole-file and 512-byte SHA-256 digests. It is private and does not include original bytes. Its results depend on external information that is often unavailable for deleted photos.

| Confirmation case | Full digest matches | Damaged files with verified ranges | Verified bytes / candidate bytes | Incorrect saved ranges |
|---|---:|---:|---:|---:|
| Single bit | 118 | 125 | 7,969,054 / 8,033,001 | 0 / 249 |
| Three bits | 112 | 65 | 4,205,531 / 4,239,323 | 0 / 130 |

The frozen indexed diagnostic verified 532 complete files (55.42% coverage), with zero wrong files among those claims. It rejected a mismatched control and all four incorrect partial prefixes. The ordinary whole-file inventory already discarded mismatches. The new index preserves independently matching parts that would otherwise be lost. A match establishes byte equality to the inventory at the given offsets. It cannot establish original ownership or the history of a disk.

On the **historical 62 failures**, 3 triggered a visual warning, 59 did not. All 62 were localized using the trusted inventory. The 123 saved ranges contained 3,880,241 of 3,911,819 bytes (99.19%), with every saved byte checked. This is a replay, not independent evidence.

## Metadata failure and subsequent regression

An intact control yielded a JPEG with the correct scan and two unrelated clusters inside EXIF. The application segment declared its length, so decoding skipped the corrupted bytes. After recording the frozen result, we added a separate metadata guard. It identifies independently joined, high-entropy runs inside opaque application or comment segments using the existing residue test. Natural metadata can look random. Without an index this produces a warning only.

When a supplied index identifies exactly one possible original from all unaffected bytes, the reader can look for each suspect metadata cluster in unused, unallocated space. It requires a unique location per cluster, a fresh decoder and XMP check, a verified source map and a whole-file digest match. It rejects ambiguous, missing, overlapping and allocated replacements. The scan never changes. The policy cannot promote a partial or an earlier veto.

The [post-fix regression](regression.json) flagged the control error and recovered the exact JPEG with the index. Across those same 96 confirmation volumes the integrated indexed reader then verified **533/576 intact files** and 533/960 overall, with zero wrong complete claims. All saved ranges and prefixes were rechecked on disk. This one-file gain is retrospective. It needs fresh independent confirmation. The 16 older stress volumes were also replayed. No confirmation labels were used to tune the visual threshold.

Additional safeguards reject inconsistent block indexes, missing or altered data partitions, non-finite validation scores, inconsistent search lengths and changed test indexes. The previous Phase 6 fit and original numerical tables still reproduce.
