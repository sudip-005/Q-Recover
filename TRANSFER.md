# Phase 7.2 · Recovery without a pre-loss catalog

## Protocol fixed before new scoring

Use the frozen Phase 4.1 checkpoints and the 512-call first pass. Preserve the earlier locked results. The 32-photo camera-tag check informed development. Report its replay separately. Never use it as confirmation. No new model is fitted. The additional DC warning uses the upper 97.5% order statistic of the 210 intact pilot training photos, with no damaged examples used to set the cutoff.

Use seed 720301 and the three pinned archives. Exclude the previous 3,032 photos and check digest, RGB identity and perceptual hash distances above five. Seal 48 previously unused Flowers and 48 Pets JPEGs with scan offsets beyond 4 KiB, plus 32 ordinary-header Imagenette controls. This is a stress test within existing collections. Camera independence is unknown.

Each group of eight gets one variable shuffled layout of 2–6 fragments. Compare the old and new readers on the same intact image and on a copy with one random scan bit changed per photo after the first cluster. Separately test three simulated acquisitions of the stationary image with independently drawn single-bit changes in every file on every read. The reader sees only those three damaged inputs. As a separate redundancy experiment, put one intact copy of each affected cluster into unallocated space on the first damaged image. These are deliberately favorable conditions for detecting disagreements. They do not represent the availability of duplicates on real devices.

Run the reader in isolation from originals and labels. Check physical extents, output digests, allocation, overlap and partials. Count exact placements, misses, extra files, every incorrect full candidate, warnings on correct and incorrect candidates, and approvals. Check the three-read combined image against the clean image after recovery and independently verify majority support and physical source sectors. Keep the 1% acceptance gate closed. Never present rejection as a correct recovery.

Report paired differences by group and source. Use 10,000 stratified bootstrap replicates of whole groups with seed 720301 for the intact recall difference. Do not tune after opening these results. The first unscored temporary manifest began with 57c1700b. After the workspace reset the fixture builder reran with the same sources and seeds on newly formatted NTFS images. Freeze the replacement manifest 302e57645b2b073b15e09ea4169a5d77db18e6d558001e17e248b9d35d9482f6 before any new scoring.
