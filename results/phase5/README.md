# Phase 5 | Search results

**Use width-four beam search with the 512-evaluation limit for reproducible experiments.** It recovered 936 of 962 intact JPEGs (97.30%) and made zero false complete claims. Under the primary 75 ms search limit it recovered 935 (97.19%) with zero false claims. Both runs left all 478 damaged targets incomplete. These are measured results on controlled NTFS volumes. Complete exports still need independent verification.

[Run the reader](../../PHASE5.md) · [Frozen protocol](PROTOCOL.md) · [Per-run results](fresh.csv) · [Workloads](by_layout.csv) · [Paired intervals](paired.csv)

## Comparison on new photos

The [frozen code](https://github.com/sudip-005/Q-Recover/tree/c5dbe70315a8f760ebdfc6b954df9cab36db8d3b) used one GNN ensemble and one candidate graph per volume. Each budget applies per header across both passes. Each row counts the same 962 intact and 478 damaged targets across 144 volumes. Entries with three values show seeds 42, 43 and 44 in order. A repeated error across seeds counts only once when identifying distinct failure cases.

| Method | Exact, 75 ms | False complete, 75 ms | Exact, 512 evaluations | False complete, 512 evaluations |
|---|---:|---:|---:|---:|
| Greedy | 893 | 1 | 893 | 1 |
| Beam | **935** | **0** | **936** | **0** |
| Simulated annealing | 894 / 897 / 889 | 1 / 0 / 1 | 901 / 906 / 900 | 1 / 0 / 1 |
| Genetic | 895 / 895 / 889 | 2 / 1 / 2 | 901 / 904 / 903 | 2 / 1 / 1 |
| Quantum-inspired (QIEA) | 892 / 893 / 892 | 2 / 1 / 1 | 897 / 899 / 899 | 1 / 0 / 0 |

**QIEA did not earn promotion.** Its mean exact recovery was 4.44 percentage points below beam under equal time (95% paired interval 3.21 to 5.70 points below) and 3.92 points below under equal evaluations (2.80 to 5.03 below). The earlier Phase 4.2 search ran without the new caps and recovered 941 intact targets but made one false claim. Compared with that reference, fixed-call beam recovered two additional targets and missed seven that the reference got right. The difference in recall is inconclusive. Beam is the only one of the five solvers with no false complete claim across both budgets and all tested seeds.

## Does performance depend on seeing the photos before?

The [validation results](validation.csv) reached 379/379 intact targets with beam. Those five development groups were reused to choose the common budget and search schedule. The 2.70-point drop on the fresh fixed-call test mixes a change in workload difficulty with a change in photos. Perfect validation is not an estimate of real-world performance.

As a supplementary check, we compared 240 familiar training photos and 240 new photos under the same six layout rules and seeds. Each side has 24 groups of ten photos. Group sizes match, but some NTFS allocations differ. Results below are for fixed-call beam and its frozen GNN. Positive differences favor familiar photos.

| Metric | Familiar | Fresh | Familiar minus fresh, 95% paired interval |
|---|---:|---:|---:|
| Exact intact recovery | 937/965 (97.10%) | 936/962 (97.30%) | −0.20 points [−2.92, +2.21] |
| First-choice accuracy when the join is available | 2,646/3,241 (81.64%) | 2,700/3,256 (82.92%) | −1.28 points [−5.31, +2.96] |

There is no clear overall advantage from familiar photos. Per-source variation remains. On Pets, familiar photos led by 1.50 points in recovery. On Imagenette they trailed by 1.86 points. Both intervals include zero. The new set had no exact-file or decoded-pixel overlap with the 1,415 previous photos, and the smallest cross-set difference-hash distance was ten bits. These checks can miss related captures. Both collections and the simulator are familiar. This experiment cannot rule out overfitting to cameras, sources, layouts or the selection of small baseline JPEGs.

[By-source comparison](memorization.csv) · [Group counts](groups.csv). The intervals resample complete photo groups within each source, keeping seeds and layouts together. Run `python -m phase5.recheck` after setup to reproduce all 16 intervals without private photos.

## Where the reader struggles

| Layout | Exact / intact, fixed-call beam | Damaged | Partial | No export |
|---|---:|---:|---:|---:|
| Interleaved with unrelated data | 236 / 240 | 0 | 4 | 0 |
| Overwritten sector | — | 240 | 240 | 0 |
| NTFS deletion and reuse | 93 / 98 | 142 | 25 | 122 |
| Fully scattered | 234 / 240 | 0 | 6 | 0 |
| Variable fragmentation | 235 / 240 | 0 | 5 | 0 |
| Mixed intact and overwritten | 138 / 144 | 96 | 102 | 0 |
| **Total** | **936 / 962** | **478** | **382** | **122** |

Across all 1,440 target instances, 65.00% were recovered exactly. All 382 partials were byte-identical original prefixes. The offline scorer checked exported extents, allocation, overlap and copied bytes for every configuration. Among 26 missed intact targets, four had ambiguous candidates, three were withheld due to competing headers, one hit its evaluation limit and 18 had no accepted path without a logged veto or cutoff. A cutoff alone cannot establish why a path was missed. The graph contained 3,256 of 3,298 eligible true joins (98.73%).

The alternative searches produced three distinct false reconstructions on **intact** targets. One took a fragment from another file, one included unrelated gap bytes despite decoding to the correct pixels and one swapped runs from the same photo. Beam recovered the first and third correctly and withheld the ambiguous second file. No configuration marked a damaged target complete. Both older [Phase 4.2 regressions](regressions.json) yielded correct 4 KiB partials in all 23 configurations. Future comparisons should include the three new cases as development regressions, then use new data for confirmation.

## Efficiency and checks

For fixed-call beam, 142,273 prefix evaluations and 924,472 total decoder probes yielded 936 exact files. Search and export took 44.04 seconds. Total charged reader time was 395.29 seconds (175.69 seconds/GiB, 142.07 exact files/minute). Graph preparation and scoring accounted for about 89%. Timed beam exceeded its aggregate per-header allowances by 0.167 seconds summed over individual overruns. The process peak of 67,156 KiB is shared by all arms. These timings sum concurrent work on a shared CPU host. Use call budgets to compare repeatable decisions.

On [128 tiny directed graphs](tiny.csv), independent subset enumeration and exhaustive search agreed in all cases. Sixteen had no eligible ending. With a separate 64-call budget, beam attained the optimum on 127 graphs, greedy on 50, and QIEA on 107, 108 and 109. The table includes gaps and elapsed times. These synthetic scores are separate from JPEG recovery. No quantum hardware was used.

The 20-photo reserve and 45-photo Phase 7 partition remain unused. Treat these 240 new photos as evaluated going forward. No model weights or decision thresholds changed after testing. A subsequent batch-directory check prevents stale diagnostic files from being reused and leaves search decisions unchanged.
