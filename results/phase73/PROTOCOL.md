# Phase 7.3 · Single-image JPEG integrity study

## Decisions fixed before evaluation

The question is whether one damaged read can reveal an incorrect but decodable candidate without access to an original. Keep three types of evidence separate.

1. **Advisory screening.** Compare the previous visual and DC warnings to their union with a new block frequency and scan step check. Never rewrite a candidate. The strongest check supplies a location to inspect. It does not identify a damaged byte with certainty.
2. **Blind recovery.** Keep all complete-looking files in review. No score authorizes release. Keep every old warning. Treat an increase in alerts as exploratory if it also increases false alarms. Do not promote the new check as a reliable detector without independent confirmation.
3. **Protected recovery.** In a separate arm simulate the presence of a pre-loss signed APP15 record and a trusted public key. Try one exact correction from the byte and position parity. Require a valid Ed25519 signature over the original bytes and record header before export. Test one contiguous free extent per file. Never supply the reader with the original, private key, catalog, repeated read or fault labels.

## Cohorts and policy

Use the pilot training split (210) for feature development and per-check scaling. Simulated flips during development were restricted to these photos. Use clean upper order statistics with rank ceil(q × (n + 1)), 98% for the scales and 97.5% for the maximum normalized score on 360 separate clean photographs. Freeze all values in phase6/forensics.py. The resulting check alone alerted on 8/360 controls. The union with older checks can alert more often. Do not fit on the test images or retrain any model.

Exclude all 3,160 prior references, including the Phase 7.2 transfer trial. Reject repeated JPEG bytes, identical decoded RGB and difference hashes within five bits. Selection uses the pinned archives, deterministic ordering, and the exact manifest digests in phase7/calibrate73.py. Calibration uses 120 per collection from Flowers, Pets and Imagenette. Evaluation uses 120 further photos from each plus 60 Caltech photos. Flowers and Pets alternate short and long headers. These are disjoint photos from previously used collections. No device independence is assumed.

## Paired tests

- Score each of 420 originals and its single corrupted version. The deterministic seed is 731201 followed by a slash and the original SHA-256. Choose one byte uniformly from the later of the scan start or byte 4096 through the byte before EOI, then one bit uniformly. Never resample a failed decode. Run clean and changed streams separately. Use strict whole-file JPEG validation before visual scoring. Report invalid inputs, warnings among decodable inputs, quiet errors and clean alerts separately. Count newly alerted corrupted images whose clean mates also alert.
- Run full deep recovery on the first 16 test photos per source. Use two groups of eight per source, each in two matched 16 MiB NTFS images with 2–6 randomly permuted runs per file. Reuse the exact same per-file bit flip. Compare candidates against private originals at the same header after export. Report partials, wrong full candidates, warnings and automatic decisions separately.
- For all 420 photos, verify intact protected round trips. Place ten changed protected files per NTFS volume and test all 42 volumes. Compare every exported file to the private reference and independently check the correction position and bit. Report refusal, wrong exports and exact yield separately. Test wrong-key, two-bit and damaged-signature controls for every photo. Any erroneous verified export or accepted negative control blocks release. This controlled test does not establish field safety or performance on fragmented protected extents.
- Separately re-examine the previous 113 intact and 81 corrupted full deep candidates with the frozen policy. Count RGB changes and all retained or additional warnings. This is retrospective evidence.

The 1% automatic-error requirement applies to accepted files. Zero blind approvals give an undefined error rate. Use the original minimum of 50 decisions in eight groups for any automatic policy. A zero-error upper limit calculated as 1 − 0.05^(1/n) assumes independent comparable trials and applies only to the arm tested. A Phase 8 publication handoff does not authorize production deployment.
