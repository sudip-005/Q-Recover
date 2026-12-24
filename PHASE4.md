# Phase 4 plan | Ranking JPEG fragment joins with a GNN

**Status — planned, weeks 8–11.** Training has not started.

**Research question.** Can a graph neural network (GNN) recover more intact JPEGs byte for byte than the Phase 3.5 reader and a boosted-tree scorer under the same search budget, while keeping incorrect complete claims at or below 1% on validation?

The [Phase 3.5 reference](https://github.com/sudip-005/Q-Recover/commit/c641a9b9b5c43eaa4e8dd75965ce5b1bf3cdec20) includes the false end-marker fix. The [independent check](results/phase35/followup/README.md) scored 432/434 before that fix. The subsequent 434/434 came from a replay. Rerun the reference alongside each model on the same new volumes.

## Milestones

| Week | Work | Evidence required to move on |
|---|---|---|
| 8 | Export candidate graphs, label joins offline and audit retrieval. | Reproduce pilot counts, explain missing joins and verify that the reader cannot access the private labels. |
| 9 | Build the comparison suite and create harder development cases. | Save identical candidate lists for each scorer. Measure the Phase 3.5 reader, layout-only and content-only scores, and boosted trees under a fixed beam search. |
| 10 | Train a directed edge scorer in PyTorch Geometric. | Save checkpoints and validation results for three seeds. Compare with a model that uses the same features without message passing. |
| 11 | Freeze models, candidate generation, acceptance rules and budgets. Run a paired comparison on fresh photos. | Publish per-scenario counts, uncertainty, failure examples and a reproducible inference command. Select the scorer for Phase 5 or record why the comparison is inconclusive. |

## Week 8 · Establish the candidate graph

Start with the [training](results/phase35/followup/pilot-train.json) and [validation](results/phase35/followup/pilot-validation.json) reports. The initial shortlist and first retry had identical coverage on this pilot.

| Partition | Distinct photos | Eligible joins | In initial lists | Missing | Recall |
|---|---:|---:|---:|---:|---:|
| Train | 210 | 3,780 | 3,662 | 118 | 96.88% |
| Validation | 45 | 810 | 787 | 23 | 97.16% |

1. Instrument [candidate generation](baseline/carve.py) to export each run's byte range and directed candidate links **before ranking**. Include alternate boundaries for long metadata and false endings. Separate static candidates from later retries that depend on earlier choices. Never use the winning path as a feature.
2. Build one graph per volume. Each node represents a contiguous run of free clusters. Give overlapping alternate runs separate identities and record their mutual exclusion. Edges represent possible next runs. A separate stop action allows the reader to return a partial prefix.
3. Use a private offline labeler to compare candidate ranges with the [ground-truth maps](benchmark/score.py). A positive join must continue the same photo at the next logical byte. Keep valid endings, damaged or missing successors, and retrieval misses separate. If a surviving successor never enters the pool, count a retrieval miss and exclude that decision from supervised ranking. Never insert a correct link using the answer key.
4. Report coverage at each stage by layout and source, including paths with no viable starting header. Check that the static graph can represent every join used by the successful reference reconstructions. Resolve missing representation before training. Record the cost of expanding the pool.

**First implementation task.** Add a deterministic graph exporter and a separate labeler. Test an intact join, a backward join, an overwritten middle cluster, an unavailable true successor, duplicate candidates and overlapping byte ranges. Rebuilding twice should produce identical graph hashes. Removing or changing the answer keys must leave the exported graph unchanged.

## Weeks 9–10 · Compare scorers fairly

| Input | Features available at decision time |
|---|---|
| Run | Length, byte histogram, entropy, JPEG markers, stuffing and restart patterns |
| Directed link | Signed cluster gap, direction, neighboring byte distributions and boundary compatibility |
| Current prefix | Decoder state, change in block means and seam evidence where available, with an explicit missing-value indicator |

Keep original file lengths, hashes, source names, scenario IDs and true byte maps out of model inputs. Fit normalization on training data only. Compute prefix features from the current search path. Cache them by path and proposed next run so different histories cannot share incorrect decoder states.

- **Data.** Preserve the [pilot splits](benchmark/pilot.py). Keep all derivatives of a photo, related captures and volumes sharing photos together. Treat every previously evaluated Phase 3.5 group as development data. Keep the 20-photo reserve and the 45-photo Phase 7 partition sealed. For week 11, set aside a new group of photos and volumes before tuning. Check duplicates across splits.
- **Hard cases.** Mix visually similar photographs, JPEG-like residue, long backward jumps, misleading end markers, missing middle fragments, overwritten thumbnails and allocator-driven NTFS reuse. Include damaged files with no valid next run. Keep all candidate choices at evaluation time.
- **Model.** Start with two directed message-passing layers, separate incoming and outgoing aggregation, and a small network scoring each source, destination and link together. Train a softmax over available successors and stop. Sum probability over equivalent correct continuations. Use early stopping on validation data and record seeds 42, 43 and 44. Keep ML dependencies optional so the baseline still runs independently.
- **Controls.** For the ranking comparison, reuse the same graph, beam widths, decoder, conflict checks, stop policy, hardware and timeout for every scorer. Compare the unchanged Phase 3.5 tool separately, since its retry pools depend on earlier decisions. Include a scoring-only diagnostic with rejection disabled and keep those candidates out of recovered-file output.

## Week 11 · Decide whether the GNN earns its cost

Freeze a run manifest with the source commit, split and graph hashes, feature schema, seeds, model weights, environment, hardware, time limit and acceptance threshold. Lock these before the fresh comparison. Use the [existing scoring rules](PROTOCOL.md#scoring-for-later-phases).

| Measure | What to report |
|---|---|
| Retrieval and ranking | Candidate recall, top-1 and top-5 among available true joins, and end-to-end top-k with retrieval misses counted as failures |
| Missing successor | Wrong continuations when stopping was required, premature stops when a true candidate existed and errors on damaged files |
| File recovery | Exact matches over intact targets and over all targets, wrong complete claims over all complete claims, coverage, partial prefix bytes and no exports |
| Efficiency | Seconds per GiB, exact recoveries per minute, peak memory and decoder calls, including graph construction and inference |

Report counts by source and workload with paired 95% intervals resampled by independent photo groups. Keep all layouts of a group together. An empty claims denominator gives undefined error and zero coverage. The 1% validation target cannot establish a guarantee for unseen drives.

**Decision rule.** Prefer the GNN only if it meets the validation error budget and the fresh comparison supports a gain in byte-exact recall over the strongest simpler scorer without more wrong complete claims. If the interval for the gain includes zero, report the uncertainty and keep the simpler scorer as the default. If candidates are missing, revisit retrieval. If all methods reach the ceiling, report the tie and use harder development workloads for the next experiment.

**Handoff to Phase 5.** Save the frozen candidate lists, scorer, model configuration, reproducible training and inference commands, and a table attributing failures to retrieval, ranking, search or acceptance. Keep raw photos, disk images and private labels outside Git. Phase 5 will compare search algorithms with the scorer held fixed.
