# Phase 3.5 follow-up protocol

The parent reader is [624aeb5](https://github.com/sudip-005/Q-Recover/commit/624aeb5c1759fc49711d8415686ee842e5520620). Freeze the revised reader and the hashes of the eight new manifests in this commit before evaluating either reader on these inputs.

All 120 evaluated photos from Phase 3.5, including the 40 previously held-out Caltech photos, are now regression data. The separate 20-photo Caltech reserve and 45-photo Phase 7 test partition stay outside this experiment.

The new evaluation uses seed 351902, 40 new Oxford-IIIT Pet photos and 40 new Imagenette photos. Exclude identical decoded images and near matches within five difference-hash bits of any of the 120 previous photos or other new selections. These are new images from familiar datasets. Each group of ten receives the seven existing layouts plus a shuffled layout with unrelated data in the gaps. Use smaller holes and less free space in the NTFS workload. Always use the same volumes for both readers.

Apply the [original scoring protocol](../PROTOCOL.md) unchanged. Count wrong complete claims and contaminated prefixes separately. Report the intact denominator, damage, actual NTFS fragmentation and all eight conditions. The primary comparison is exact recovery among intact targets. Check particularly for regressions on clean files, false complete claims on damaged files and errors on shuffled fragments. Repeated layouts of one photo are correlated. Publish the first results even if they reveal failures.

## Final check after the metadata correction

The [first frozen reader](https://github.com/sudip-005/Q-Recover/commit/c8354b3ec8b97fa36fbe75a45c2796c9a65e9b35) recovered 421/427 intact targets on the new cohort. One of 422 complete claims contained a damaged embedded thumbnail. Six intact cases failed in the presence of unrelated data between metadata fragments. The files named `reference-*` and `revised-*` retain both first-pass results. This cohort is now regression data.

Freeze the thumbnail and text-handling correction and [new manifest hashes](final-seal.json) before running a final comparison with the original Phase 3.5 reader. Use seed 351903 and exclude both earlier cohorts. Use the same counts, sources, scenarios, scoring and limits as the first follow-up. Keep the separate reserve and Phase 7 test files unopened. Report any remaining errors on this final sample without further tuning on it.

## Conflict safeguard and separate verification

The final check above is closed. Its frozen results remain in the files beginning with `final-before` and `final-after`. Two damaged targets produced the same spurious reconstruction. After inspecting that failure, we introduced a conservative rule for reverse jumps during the widest retry. A jump across another unresolved header now leads to a partial export. No decoder threshold was changed. Results for that change on the same photos are regression checks.

Freeze the safeguard and [third cohort manifest hashes](conflict-seal.json) before either reader processes 80 additional photos, seed 351904. Exclude all 280 previously evaluated photos. Use the same eight cases and unchanged scoring. Use the original Phase 3.5 NTFS workload for this cohort because the tighter allocator configuration could not write the tenth photo on one volume. Keep the same seed and photos for the rebuild. Report the first run on this group as the independent check of the released reader.

## Release verification

On the third cohort, the conflict safeguard yielded 418/432 intact recoveries with zero wrong complete claims. An incomplete header hid other files' runs on one interleaved volume. A strong natural edge also failed the combined edge check. The release exposes the remaining tails during metadata splitting and applies the three existing edge limits independently. All three earlier cohorts are now regression sets.

Use one fixed release check with seed 351905, excluding all 360 evaluated photos. Pair the original Phase 3.5 and release readers on eight scenarios for 40 new photos per source. Keep the same original NTFS workload used for seed 351904. Freeze the reader, [manifest hashes](release-seal.json) and comparison protocol first. Report this result separately, including all misses and incorrect claims. Leave the reserve and Phase 7 partition untouched.
