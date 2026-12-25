# Phase 4.2 | Acceptance checks

Use the original [Phase 4.1 reader](https://github.com/sudip-005/Q-Recover/commit/5eeb9a7d567159a5fd13fc7801aa0dccba27089b) and its pinned weights. Preserve the same candidate extraction, feature arrays, scores, search and beam budget. Apply the veto after both search passes, before creating any output files. Do not change the original benchmark results.

## Development and decision

The earlier audit (seed 716281) exposed one damaged XMP packet and one reconstruction that borrowed fragments from two other photos. Both are regression cases. A first attempt using a simple majority for conflicting ownership withheld a good reconstruction. Require the existing log margin of two against the sum of alternatives, including stop, and require the competing link to be at least as strong as the chosen link. It must also be viable under prefix decoding. Malformed standard XMP and contested runs cannot be exported as complete. Check both regressions and count all lost exact recoveries across the audit.

## Fresh comparison

After freezing the code, run each revision once on the same 80 volumes. Seed 428111 selects 80 new Oxford-IIIT Pet and 80 new Imagenette photos. Exclude the earlier 1,255 development and evaluated photos using original hashes, decoded pixel hashes and difference hashes within five bits. Keep the 20-photo reserve and Phase 7 partition unused. The [manifest hashes](seal.json) identify the new private fixtures.

Test 16 groups of ten across five layouts. Use clean fragmentation, mixed interleaving, one sector overwrite per file, scatter and variable fragmentation. Compare 640 intact and 160 damaged targets. Each isolated reader sees a single read-only image, runtime, code, model weights and output folder. Compare candidate fingerprints. Verify exported bytes and extents, allocation and overlaps independently outside the reader. Report incorrect complete claims, exact recoveries lost, prefix purity and no exports. Count any false complete claim as a failure to investigate. Do not tune on this comparison. A tie at zero errors cannot measure the effect on rare failures.
