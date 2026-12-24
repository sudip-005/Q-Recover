# Phase 3.5 evaluation protocol

The reference is main commit 265d51d4a9fd81581601152a2209e6e786bbc6ed. Freeze the new decoder, Python reader, scoring code and private manifest hashes before running either reader on Caltech 101. Compare both on the same volumes without tuning on the outcomes. Keep the final two groups (reserve) entirely outside the benchmark runner. Phase 7 remains separate.

The Phase 3 audit and the Pet and Imagenette development groups informed changes. Each new source contributes four evaluated groups of ten distinct photos. Each group occurs in seven disk images. Count a target once per scenario, keeping the seven outcomes correlated. Record original source offsets and check every export against the raw volume and independent reference.

The primary metric is exact byte matches divided by targets with all original bytes present and unallocated. Report damaged targets separately, including reused headers. Count every wrong complete output, including claims on damaged files, and divide by all complete claims. Report null for an empty denominator. Identify partial exports that are not literal original prefixes. A partial prefix does not count as a full recovery. No missing bytes may be synthesized.
