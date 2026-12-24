# Phase 4 comparison protocol

The primary outcome is byte-exact reconstruction of intact targets. Measure every complete claim against original bytes and physical extents. Reject overlapping or allocated exports. Use the [Phase 4 decision rule](../../PHASE4.md) and [project scoring rules](../../PROTOCOL.md).

## Partitions

Keep all layouts of each photo together. Retain Flowers train and validation (210 and 45). Of the previously evaluated Pets and Imagenette groups from Phase 3.5, use the first three per source for training and the fourth for validation. Add a scatter layout to these groups. This gives 270 training and 65 validation photos. Validation is development data.

The expanded trial adds 320 previously evaluated photos from follow-up seeds 351902–351905. Use mixed shuffle, sector overwrite and a new scatter layout for those photos. This trial was added after examining the initial validation results. The training recipe and validation volumes stay fixed. Rank the two versions of each learned method independently on validation. Require a defined error rate at or below 1%, then prefer fewer wrong claims, more exact files, more top-1 hits and more top-5 hits, in that order. Break remaining ties in favor of the initial fit. Stop after these two trials. Keep the tree, MLP and GNN comparisons even if the GNN performs worse.

Reserve 40 new images per source from Pets and Imagenette with seed 410923. Exclude 440 already evaluated Phase 3.5 photos and 255 development Flowers photos. Reject repeated decoded pixels and 64-bit difference hashes within five bits of any earlier selection. Apply the archive integrity and JPEG checks of Phase 3.5. Keep the separate 20-photo Caltech reserve and 45-photo Phase 7 split unused. Commit manifest hashes, selection, weights and code before running any reader on the fresh images.

## Fixed experiment

For each of eight new ten-photo groups, test clean, single gap, mixed gaps, shuffled, sector overwrite, cluster overwrite, NTFS churn, mixed shuffle and scatter. Scatter permutes four pieces of each photo across the volume, including backward jumps and random gaps with misleading end markers. Repeated layouts are correlated. The 720 targets represent only 80 photos from two familiar sources.

- Run each reader once per image through a read-only Bubblewrap input. Mount the baseline, inference package, weights and runtime, keeping answers outside the sandbox. Give each process 150 seconds. Use six workers and shuffle jobs with seed 47. An incomplete or mismatched run invalidates the comparison.
- Run the Phase 3.5 baseline with its own adaptive retries. Compare layout, content, boosted trees, MLP and GNN with identical static graphs and search. Require identical candidate array hashes. Learn on training graphs only, including preprocessing. Use all three seeds for each neural scorer and average logits. The checkpoints use validation loss with patience five and a 30-epoch limit.
- Record unmasked ranks including the stop action. For search use a four-path beam, two passes, eight runs maximum, stop at probability at least 0.98, and the fixed JPEG decoder, seam limits and ambiguity margin. These scores are internal search signals. They are not calibrated estimates of file correctness. A partial export from the new reader is only the first cluster.
- Retain graphs, scores and trace metadata separately from Git. Report static retrieval, ranking, stop decisions, exact claims, wrong claims, damaged targets, prefix purity, time, memory and decoder calls. Time the reader from input through recovery, excluding interpreter startup, diagnostic serialization and offline scoring.
- Compare GNN minus each control in percentage points of intact recall. Resample whole ten-photo groups with replacement 10,000 times using seed 47. Use the 2.5th and 97.5th percentiles. Identify the strongest simpler comparator by validation exact files among those meeting the error limit. Require a positive lower bound against that comparator and no increase in wrong complete claims to prefer the GNN. Otherwise retain the simpler scorer. Report any contradictory fresh comparison. A tie or zero observed errors cannot establish generalization.
- Do not tune on fresh results. Further revisions require a new independent evaluation.
