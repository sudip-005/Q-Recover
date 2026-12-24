# Phase 3.5 follow-up protocol

The parent reader is [624aeb5](https://github.com/sudip-005/Q-Recover/commit/624aeb5c1759fc49711d8415686ee842e5520620). Freeze the revised reader and the hashes of the eight new manifests in this commit before evaluating either reader on these inputs.

All 120 evaluated photos from Phase 3.5, including the 40 previously held-out Caltech photos, are now regression data. The separate 20-photo Caltech reserve and 45-photo Phase 7 test partition stay outside this experiment.

The new evaluation uses seed 351902, 40 new Oxford-IIIT Pet photos and 40 new Imagenette photos. Exclude identical decoded images and near matches within five difference-hash bits of any of the 120 previous photos or other new selections. These are new images from familiar datasets. Each group of ten receives the seven existing layouts plus a shuffled layout with unrelated data in the gaps. Use smaller holes and less free space in the NTFS workload. Always use the same volumes for both readers.

Apply the [original scoring protocol](../PROTOCOL.md) unchanged. Count wrong complete claims and contaminated prefixes separately. Report the intact denominator, damage, actual NTFS fragmentation and all eight conditions. The primary comparison is exact recovery among intact targets. Check particularly for regressions on clean files, false complete claims on damaged files and errors on shuffled fragments. Repeated layouts of one photo are correlated. Publish the first results even if they reveal failures.
