# Phase 6 | File-level confidence

Use the fixed-call beam policy from Phase 5.1. A confidence decision may withhold a complete claim. It cannot promote an incomplete file, change the search, add bytes or bypass an existing veto.

## Partitions

Exclude all 1,735 earlier photos with the Phase 5.1 history builder. Check original and decoded pixel hashes, and exclude difference hashes within five bits. Use selection seed 610547. Fit on 240 new photos, select the acceptance threshold on 160 others and evaluate once on 160 more, split equally across Pets and Imagenette. Group all layouts of ten photos together. Keep the Caltech reserve and Phase 7 partition sealed. Use a read-only volume and frozen GNN weights in a fresh sandbox per observation. Label an accepted candidate correct only if the independent offline scorer verifies exact original bytes and intact ownership. Preserve every error.

Test five workloads per group. Use unrelated interleaving, NTFS writes and reuse, scattered fragments, variable fragmentation with four partially overwritten photos, and variable fragmentation with one flipped scan bit in six photos. The deliberate bit errors are a stress test. Some may be undetectable from the remaining bytes. Report these separately and in the total. This mix does not estimate the prevalence of damage on real drives.

## Model and decision

Use only completed candidates. Features include the path score, distinct runner-up evidence, length, number of runs, stop evidence on open and terminal runs, decoder seam costs and pixel discontinuities. No identifiers, offsets, filenames, datasets, layout labels, allocation maps, answer keys or seed values enter the model. A missing score gap stays distinguishable from a measured gap. Standardize using fitting groups only. Compare a smoothed base rate and ridge logistic regression with penalties 10 and 50 on summed negative log likelihood. Use six group folds balanced by source within fit. Prefer the simplest model within one standard error of the minimum average group Brier score. Refit on all fitting groups. Never fit a single-class model.

Use validation alone to select the lowest threshold in 0.95, 0.96, 0.97, 0.98, 0.99, 0.995 and 0.999 with at least 50 accepted candidates across at least eight groups and at most 1% incorrect complete claims. Otherwise abstain from automatic acceptance. Freeze the model and threshold before test inference. Report accepted coverage, errors, exact counts, reliability and Brier score against the constant baseline. A zero denominator gives an undefined rate. A validation pass is not a statistical guarantee. If the fresh error limit fails, keep the score experimental and default to human review. Do not tune on test.

Countercheck the stress assumption by restoring the flipped bits on copies of the final stress volumes and scoring again. Compare paired predictions on candidates recovered in both versions. Keep these diagnostics outside fitting and the primary trial. An optional independent, user-supplied SHA-256 inventory can verify matching bytes in the local tool, but is never provided during fitting, validation or test scoring.
