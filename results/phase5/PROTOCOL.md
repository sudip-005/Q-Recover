# Phase 5 | Frozen search comparison

## Separation

Start from [Phase 4.2](https://github.com/sudip-005/Q-Recover/tree/2f72752b78b79aa085bd5471d80941b83acf5aac). Verify the three prefix GNN checkpoints against the Phase 4.1 lock. There is no training. Keep the candidate graph, logits, decoder context and Phase 4.2 vetoes fixed. Each solver gets a separate copy of the initial decoder cache and its own claims. Run the original Phase 4.2 search as an extra reference without the new caps. Do not rank it as an equal-budget solver.

Use only the 37 existing validation volumes and the two known Phase 4.2 regression volumes during development. Validation is reused and optimistic. Test one frozen comparison on [sealed inputs](seal.json). Use seed 519037 to select 120 new Pets and 120 new Imagenette photos. Exclude the 1,415 previous photographs using original and decoded-pixel hashes and a difference-hash radius of five. Never open the Caltech reserve or Phase 7 test photos. No adjustments based on fresh outcomes.

Create 24 groups of ten, each on six volumes. Include mixed interleaving, sector damage, NTFS writes, deletes and reuse, scattered fragments, two to six variable fragments, and a new mixed-damage setting with four of ten variable-length targets overwritten in an interior sector or cluster. Count allocation or changed bytes as damage. The reader sees only one read-only image, runtime, code, models and its own output. Verify provenance, block ownership, byte equality, target damage and prefix purity outside that process.

## Search

Use one normalized log probability per transition and the terminal stop action. Divide the sum by the number of decisions, then subtract the largest row discontinuity, half the second and one quarter of the third. An open prefix cannot be a complete export. Hard constraints include decoder state, no block reuse, the existing seam limits, a stop probability of at least 0.98 on open runs and the Phase 4.2 acceptance checks. Retain at most eight runs and 4 MiB. Rank live prefixes by accumulated log probability minus the increase in peak seam cost divided by six.

Compare greedy, width-four beam, simulated annealing, genetic and quantum-inspired evolutionary search. Use seeds 42, 43 and 44 for the last three. Each randomized pass starts with an all-zero priority word and permits up to 96 decodes. First try cached evidence plus the eight highest-ranked feasible-to-probe uncached links per prefix. Retry unresolved, unambiguous headers on the full graph after reserving earlier successes. Both passes share a budget. All arms receive the same policy. During development the original one-pass 128-evaluation or 25 ms budget ran out early on long paths. We tried two passes with four speculative links at 256 evaluations or 40 ms, then eight links at the limits below. This was a common change to all solvers.

- Primary comparison uses a **75 ms elapsed search cap per header**. Check time before expansions and probes. An in-progress decoder or scoring operation can finish after the deadline. Log overshoot. Timing depends on contention. Shuffle solver order deterministically within each image.
- Reproducibility check uses **512 prefix evaluations per header**. Charge a call before scoring an extension, including a start, an uncached decoder failure or a cached valid prefix. Skip known impossible or overlapping moves. Reusing an already expanded state within a pass costs no extra call. Report actual evaluations, even for early stops.
- Count the common graph and scoring time once per configuration for end-to-end rates. Acceptance, copying and search setup count toward total time outside the search cap. Exclude interpreter startup, diagnostics and offline verification. Peak memory is the shared reader process high-water mark.

On 128 tiny synthetic graphs, compare all methods at 64 evaluations with exhaustive search and independent subset enumeration. Report optimality, elapsed time, calls and the gap in exponentiated mean log score. An absent path has utility zero. Synthetic edges have no pixel penalty and the final stop has probability one.

## Decision

Report byte-exact intact targets as primary and exact among all targets as secondary. Count any wrong complete export, including a damaged target, and any impure partial. Leave false-claim rate undefined if no complete files were claimed. Screen methods on validation at a 1% false-claim ceiling, zero wrong claims on known regressions and no impure partials. Use beam as the prespecified classical comparison. Average seeds within group, never select the best seed. Bootstrap 10,000 paired samples of entire ten-photo groups within source using seed 51007, keeping layouts and seeds together. Report 95% percentile intervals in percentage points. A zero-width interval can reflect identical observations in a small sample.

Claim a QIEA advantage over beam only with a positive lower limit for the primary outcome, improvement under equal calls and no extra wrong claims. Do not promote a method with a fresh wrong claim, an impure partial or a regression on the two historical failures. Keep the Phase 4.2 reader available. Do not infer hardware speedup, production safety or unseen camera performance.
