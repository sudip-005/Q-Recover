# Phase 4.1 | Registered comparison

## Question and limits

Can a ranker use JPEG decoder evidence from later fragments to choose better joins on new photos? The main comparisons are against the released Phase 4 GNN and a new edge-local MLP. Treat exact file recovery as a separate outcome. Do not claim file-level superiority from a ranking improvement. Also report a fixed rule with access to downstream evidence.

Keep the original Phase 4 test as previously observed development evidence. The Phase 3.5 Caltech replay measures transfer to a source absent from model training. Those 40 photos were previously evaluated by earlier readers. Do not access the 20-photo reserve or the 45-photo Phase 7 partition. No revisions to the model, thresholds, cohort or search after the fresh evaluation.

## Development

Train the two learned variants on the same expanded 590 photos in 52 groups. Use the same 65 validation photos in five groups, with seeds 42, 43 and 44, 28 epochs at most, five-epoch patience, grouped successor loss, AdamW (0.008, weight decay 0.01), clipping at 2 and dropout 0.1. Select by validation loss for each seed and average the three sets of logits. Train with no fresh data. The bounded transforms of the input features are fixed independently of validation statistics.

The first development run capped prefix checks at 30,000 per volume. All 17 eight-piece pilot images hit the cap. Raise it to 80,000 for every volume, regenerate affected training and validation evidence and refit both models. Keep the six lowest-seam open prefixes per candidate header at each depth, with a maximum of eight runs. No supervised model selects histories. Evidence includes strict decoder completion on possible extensions. It is more expensive than a static ranking pass and does not use exports or ground truth.

All methods share identical candidates, the Phase 4 four-path search, stop threshold 0.98, two passes and the same JPEG checks. The original model sees its original features. The edge-local model sees the 18 features describing each proposed link, including tests of legal prefixes. The prefix GNN adds eight learned max-pooled messages from decoder-compatible descendants in the same history. The fixed rule uses decoder evidence, downstream completion, gap and seam without learned parameters. Report the costs separately. The three new scorers can reuse the same prefix checks by exact path. Search results never pass between scorers.

## Independent test

Use seed 414715 and reject exact SHA-256, decoded pixel matches and difference hashes within five bits of prior selections. Exclude 775 earlier development or evaluated photos, including the previous Phase 4 test. Seal 120 new Pets and 120 new Imagenette photographs in 24 groups of ten before testing. The sources are familiar. The groups are the sampling units, not the 2,400 targets.

Run the eight Phase 3.5 follow-up layouts, scatter, and one new layout with two to six randomly sized and positioned runs per file, constrained by cluster count. Evaluate all ten layouts in each group. Use the existing private extent scorer. Report top-1 and top-5 including retrieval failures as well as conditional on availability, true endings, premature stops, continuations into damage, exact recovery and all false complete claims. Invalidate the comparison if candidate arrays or original image hashes differ across methods.

- The primary ranking outcome is top-1 among available joins on all ten workloads. Require a positive lower limit of the paired 95% interval against both the original GNN and the matched MLP to call the ranking gain supported.
- Separately compare the eight workloads shared by the original six training groups from Pets and Imagenette, validation and fresh evaluation. Exclude the three-layout extra training groups and Flowers from this diagnostic only. Report training minus fresh accuracy. A gap within three percentage points is the practical target. Require the entire 95% interval within ±3 points to claim equivalence on this benchmark.
- For deployment as a Phase 5 research scorer, require validation false complete rate at most 1%, no additional false complete claims versus the original GNN, and a paired lower limit above −1 percentage point for intact file recall against the original. Require a positive lower limit to claim more exact files than a comparator. Otherwise report the uncertainty.
- Use 10,000 paired bootstrap replicates, stratified by source, resampling complete photo groups with replacement (seed 414716). Recompute rates from counts for each draw. For the train-to-fresh diagnostic resample the two partitions independently. These are descriptive intervals on the sampled workload mix. They do not establish accuracy on unrelated drives.
