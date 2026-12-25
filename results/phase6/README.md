# Phase 6 | When can Q-Recover call a JPEG complete?

**No automatic acceptance threshold qualified.** On 80 unseen volumes, the reader reconstructed 508 of 539 intact files exactly. It also produced 62 decodable candidates with incorrect bytes. The released reader sends all 570 candidates to review unless an independent SHA-256 inventory is supplied. It saves 151 partials separately. Each was an exact prefix of its original. The other 79 targets produced no output.

[Run the reader](../../PHASE6.md) · [Protocol](PROTOCOL.md) · [Pre-test commit](https://github.com/sudip-005/Q-Recover/commit/c7496198a3a8a3f99bf39df8446ca4a550a6e14e) · [All metrics](trial/metrics.csv) · [Group totals](trial/test_groups.csv)

## Fresh workloads

Each row contains the same 160 test photos under a different layout. An exact result must match the original bytes and belong to an intact target. A candidate has passed the fixed-call beam search and decoder checks. Only the offline scorer sees original bytes.

| Workload | Exact / intact | Damaged targets | Wrong candidates | Partials | No export |
|---|---:|---:|---:|---:|---:|
| Unrelated interleaving | 158 / 160 | 0 | 0 | 2 | 0 |
| NTFS allocation and reuse | 57 / 59 | 101 | 0 | 24 | 79 |
| Scattered fragments | 157 / 160 | 0 | 0 | 3 | 0 |
| Interior overwrites | 80 / 96 | 64 | 0 | 80 | 0 |
| Single-bit damage | 56 / 64 | 96 | 62 | 42 | 0 |
| **Total** | **508 / 539** | **261** | **62** | **151** | **79** |

- Exact recovery was **94.25% of intact targets** and **63.50% of all 800 targets**. A stratified bootstrap resampled the eight groups of ten photos in each collection with replacement 10,000 times, retaining their five layouts. The 95% interval for exact recovery among intact targets was 92.15% to 96.13%. Pets scored 251/260 and Imagenette 257/279.
- Treating every decodable candidate as complete would give **71.25% coverage** and **62/570 incorrect claims (10.88%)**. The exact fraction among candidates was 89.12%, with a group bootstrap interval of 87.94% to 90.28%.
- The frozen rule has **0/800 automatic coverage** and **0/0 error rate, undefined**. Abstaining on every candidate establishes no safety guarantee. No reference inventory was provided during the trial. A separate integration replay reproduced all candidate decisions, features and partial prefixes on the 80 volumes.
- Across the first four workloads, 452/452 candidates were exact. On the deliberately corrupted workload only 56/118 were exact. It would be invalid to select the acceptance policy using the true workload label or discard these failures.

## Why the confidence model abstained

All 560 photos were new to this experiment. We excluded 1,735 earlier photos, checked original and decoded hashes and screened difference hashes for near duplicates. We grouped all layouts together and balanced the two collections within each partition. One NTFS allocation for the Pets validation group starting at 20 required two retries before sealing. No photos were substituted. The 20-photo reserve and the 45-photo Phase 7 partition remain untouched.

| Partition | Unique photos | Volumes | Exact / intact | Exact / candidate | Brier score |
|---|---:|---:|---:|---:|---:|
| Fit | 240 | 120 | 789 / 813 | 789 / 892 | 0.10214 |
| Validation | 160 | 80 | 528 / 541 | 528 / 585 | 0.08828 |
| Test | 160 | 80 | 508 / 539 | 508 / 570 | 0.09699 |

Six-fold group cross-validation on the fitting partition compared the smoothed success rate with two regularized logistic regressions. The mean group Brier scores were 0.10148 for the constant, 0.10155 at penalty 50 and 0.10209 at penalty 10. Lower is better. The constant won. It estimates **88.41%** for every eligible candidate. That aggregate resembles the test average, but gives no useful ranking within the review queue. The test Brier score equals the constant baseline by construction. The lower intact recovery rate on test than validation (94.25% versus 97.60%) also warrants caution.

None of the seven validation thresholds from 0.95 to 0.999 admitted even one file. The protocol required 50 or more files from at least eight groups with at most 1% empirical error. We froze the resulting abstention rule before collecting test data. No post-test adjustments were made to the search, features, estimator or cutoff.

[Model](frozen/model.json) · [Validation and model selection](frozen/selection.json) · [Reliability bins and intervals](trial/summary.json) · [Sealed input manifests](seal.json)

## Paired diagnostic

On copies of the 16 stress images we checked that each affected block differed from its original by exactly one bit, reversed those changes and ran the same blind reader. Of 96 affected files, 93 became exact. **All 62 incorrect candidates became exact at the same headers.** Their numeric features changed, but all 62 pairs had the same estimated probability under the selected constant model. This shows a limitation of the tested estimator. Other detection methods could still help. The restoration used private originals solely to make diagnostic controls and provides no way to restore unknown lost bytes on a real disk.

[Paired counts](trial/paired.json) · [Control generator](../../phase6/counter.py)

The damage mix was chosen to stress the reader. It does not estimate corruption prevalence in the field. The small number of groups, reuse of the same two photographic collections and controlled 4 KiB NTFS layouts limit generalization. A new calibration attempt needs independent development and confirmation data. Preserve these test results as historical evidence and keep the locked Phase 7 set out of development.
