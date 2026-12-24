# Phase 4 | Ranking fragmented JPEGs

The frozen graph neural network (GNN) and search recovered **509 of 512 intact targets** byte for byte on 72 new NTFS images. All 509 complete claims matched their originals. Of 208 damaged targets, 164 yielded verified prefixes and 44 yielded no file. The three other prefixes came from missed intact targets. Across all 720 targets, exact recovery was **70.69%**.

**Decision for Phase 5.** Fix the GNN ensemble as the research scorer. It met the validation error limit and beat the validation winner, boosted trees, on the fresh test. Keep the smaller multilayer perceptron (MLP) as a control. Only one file separated these two neural models. This experiment leaves the value of message passing uncertain. The original Phase 3.5 command remains available.

[Protocol](PROTOCOL.md) · [Frozen code and weights](https://github.com/sudip-005/Q-Recover/commit/1dbe8fa60bb08576a5941ae9c44b60995ecb45f9) · [Validation](validation.csv) · [Fresh test by source and workload](fresh.csv) · [Paired intervals](paired.json)

## What improved

The fresh test used 40 new Oxford-IIIT Pet and 40 new Imagenette photos. Each group of ten appeared in nine workloads. All six readers processed exactly the same inputs. Wrong complete claims and impure partials were zero for every reader. Percentages below use intact targets.

| Reader | Validation / 379 | Fresh / 512 | Fresh recall | Scatter / 80 | GNN gain, 95% interval in percentage points |
|---|---:|---:|---:|---:|---:|
| Phase 3.5 adaptive | 360 | 449 | 87.70% | 17 | +11.72 [10.55, 12.84] |
| Layout only | 367 | 505 | 98.63% | 75 | +0.78 [0.00, 1.95] |
| Content only | 363 | 505 | 98.63% | 75 | +0.78 [0.00, 1.95] |
| Boosted trees | 377 | 503 | 98.24% | 75 | +1.17 [0.19, 2.36] |
| MLP | 372 | 508 | 99.22% | 76 | +0.20 [0.00, 0.59] |
| GNN | 374 | 509 | 99.41% | 77 | — |

**All 60 additional recoveries over Phase 3.5 came from scatter.** On the other eight workloads both readers recovered 432/432 intact targets. The shared graph and search alone brought layout-only scoring to 505 recoveries. The baseline uses adaptive retries, so the full gain cannot be attributed to the GNN.

We resampled eight independent photo groups 10,000 times, keeping repeated layouts together. The GNN beat trees in three groups and tied in five. It beat the MLP in one group and tied in seven. The intervals are descriptive and sensitive to a small number of groups. The two networks also used different selected training sets. A claim about architecture alone needs equal training data and additional independent groups.

## Does it overfit?

**There is a measurable ranking gap.** On the same sources and eight common workloads, top-1 accuracy fell 7.94 percentage points between training and fresh data. The file-level result stayed high because search can test other candidates and verify the assembled JPEG. A high exact recovery rate alone cannot establish that the ranker generalizes.

| Comparable subset | Photos | Correct first choice | Correct in first five |
|---|---:|---:|---:|
| Training | 60 | 905/1,118 (80.95%) | 94.36% |
| Validation | 20 | 291/379 (76.78%) | 93.67% |
| Fresh | 80 | 1,090/1,493 (73.01%) | 91.43% |

The [matched comparison](matched.json) uses Pets and Imagenette in all three partitions, excluding mixed shuffle and extra training cohorts with different workload mixes. Aggregate top-1 rates across **all** available joins were 77.07% in expanded training, 80.15% in validation and 69.94% on fresh data. Most validation joins came from Flowers. Source and layout differences complicate the interpretation of these aggregate numbers.

On fresh data the GNN ranked the right join first only 89/240 times on scatter. It chose a continuation on 72/166 missing-successor decisions and stopped prematurely on 83/1,733 available joins before search. A first-ranked stop only blocks expansion at the frozen 0.98 probability threshold. The reader also uses decoder and conflict checks. There were no false complete exports in this test. These observations do not guarantee an error rate on other drives.

### Controls against leakage

- The initial training set used 270 distinct photos, expanded training used 590, and validation used 65. The 80 test photos were held out through model selection. The development and test splits were checked across 735 photos for identical bytes, decoded pixels, near matches by difference hash and repeated volumes. These checks may miss related captures. Both test sources were familiar.
- We selected each scorer from two development trials. The GNN retained 374 validation recoveries and improved first-choice accuracy from 78.81% to 80.15%, so the expanded version won its tie. The initial tree and MLP fits had higher validation file counts. Both trials used identical validation graphs. Validation was reused for model selection.
- Normalization used training data only. The two directed message-passing layers aggregate incoming and outgoing messages separately. The MLP omits both layers. Training used grouped successor loss, dropout 0.15, AdamW with weight decay 0.01, gradient clipping and a validation loss checkpoint for each seed. GNN seeds 42, 43 and 44 selected epochs 27, 30 and 30. All three logits contribute equally. Portable NumPy scores were checked against native models on every validation volume.
- Graph export ran on read-only inputs with private answers excluded. Offline supervision distinguishes true links, valid endings, real damage and unavailable links. Counts include unavailable joins even though their decisions are excluded from training. All five graph scorers produced identical candidate arrays per volume. We froze the comparison before running 432 fresh reader jobs. We made no model or search changes after that run.
- The 20-photo reserve and 45-photo Phase 7 partition remain unused. Treat these 80 test photos as evaluated from now on. Camera sources, larger drives, other cluster sizes and unrelated real-world NTFS workloads remain open questions.

[Training histories for the initial](initial-training.json) and [expanded trials](expanded-training.json) · [Trial selection](selection.json) · [Environment and checkpoints](freeze.json) · [Manifest fingerprints](seal.json)

## Retrieval, failures and cost

The Flowers pilot reproduced the initial 3,662/3,780 training and 787/810 validation joins. Expanding the candidate graph covered all 4,590. The new graphs could represent all 5,309 links from 1,884 complete reference paths checked on the original development workloads. Expanded training covered 7,352/7,408 joins. The remaining 56 were 52 sector-overwrite and four scatter joins. Validation covered 1,189/1,190.

Fresh graphs had 2,762 runs and 123 overlapping pairs. Expanding 46,776 initial links to 84,267 possible non-stop links raised retrieval from 1,510 to 1,733 of 1,742 eligible joins (99.48%). The nine unavailable joins occurred on sector-overwritten targets. GNN top-1 and top-5 including misses were 69.58% and 90.01%. Conditional on retrieval they were 69.94% and 90.48%.

| Fresh miss diagnostic | Count | Evidence |
|---|---:|---|
| Missing required run or link on intact files | 0 | All three true paths existed |
| Forced stop or computed edge limit on those paths | 0 | No such threshold violation |
| At least one required link ranked below fourth | 3 | One Pet file and two Imagenette files, all on scatter |

The affected volumes were `1bc339f1ea743f3acff0` and `188e39cc96f36bb7c1f6`. The static ranks identify a possible search failure. The decoder and cumulative path score also affect beam order, so static ranks cannot establish the exact pruning step. Phase 5 can trace beam survival on development graphs with the scorer fixed.

The GNN used 128,482 decoder probes, 42.82 reader seconds/GiB and 53,340 KiB peak resident memory, with 634 exact recoveries per reader minute. The adaptive reference used 382,051 probes and 104.79 seconds/GiB. These timings sum per-reader elapsed time under six concurrent workers on small 16 MiB fixtures. They exclude process startup, diagnostic serialization and offline verification. Timing differences among the graph methods are too small for a reliable speed ranking here.

[Development retrieval](retrieval.json) · [Candidate fingerprints](candidates.json) · [Failure diagnostics](failures.json) · [Setup and reproduction](../../PHASE4.md)
