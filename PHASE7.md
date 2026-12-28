# Phase 7 · Locked evaluation, wave 1

## Protocol frozen before evaluation

This wave evaluates JPEG recovery from controlled images. It does not train models. Keep the Phase 4.1 prefix weights, Phase 5 512-call beam and vetoes, Phase 6 estimator with no enabled threshold, and Phase 6.1 visual cutoff unchanged. No tuning, discarding failed runs, or promotion of a decodable file by this evaluation. Treat every opened group as spent. Any new recovery rule needs independent future data.

### Cohorts

- Check the private pilot manifest and Phase 3.5 reference seals before using the three Flowers test groups (45 photographs, distinct authors within the pilot) and two Caltech reserve groups (20 photographs). Evaluate all seven predefined scenarios in each collection. The prior construction and integrity checks did not constitute a recovery evaluation.
- Exclude all 2,775 development and audit photos reconstructed by phase7.history and both reserves. Check SHA-256, RGB digest and perceptual hash distance greater than five. Stop on overlap. Select 80 new Pets and 80 new Imagenette photos in deterministic groups of ten using seed 712026. These collections have appeared previously. Author IDs are an imperfect proxy for capture source. Camera-disjoint performance is **unestablished**.
- For each fresh group use variable scatter, the same layout with six one-bit changes after the first cluster, and a new scatter from optimized 4:4:4 quality 94 or 4:2:0 quality 86 with restart rows. These are paired source photos with separately generated layouts. Keep the shuffled two-copy control separate (five originals per group, one altered copy per original). No copy labels go to the reader.
- Seal 99 input hashes and the private manifest before inference. There are 225 held-out photographs and 3,000 cumulative original photographs. Neither the 160 alternate encodings nor the duplicate controls increase the photo count.

### Comparisons and outcomes

1. Run the shipped review CLI, Phase 3 baseline and PhotoRec JPEG-only free-space scan on the same 83 NTFS volumes. Give each isolated process only the volume, code/runtime, frozen parameters where needed and its own output. Verify exports against source offsets and private originals afterwards. Count each target at most once. Primary outcome is byte-exact full output at its original header per intact target. Include wrong full outputs, misses, partial prefix errors and abstentions. Q-Recover candidates require review. Report automatic risk as undefined for zero claims. Any 1% safety claim requires independent evidence. Report wall time including startup and process peak RSS.
2. Attribute intact misses using exact graph run/edge availability, guard or ambiguity evidence, budget exhaustion, ranking and unresolved search. These describe observed obstacles, not unique causal explanations. Report review withholding separately. Pair differences on common complete volumes, resampling whole photo groups within source with replacement 10,000 times, seed 712026, using 2.5 and 97.5 percentiles. No per-source inference from two or three groups.
3. Compare the Phase 5 solver matrix on the 16 new native variable volumes. Use identical graphs and scores per volume, record seeds 42, 43 and 44 for randomized methods. Compare 512-call and 75 ms regimes separately. Keep the shared beam confirmation for alternatives. Report seed means per group before resampling. The uncapped Phase 4.2 reference is descriptive. Timing is machine-dependent.
4. Secondary diagnostics only. Test the new blind conflict rule on the 16 duplicate volumes, including alerts on intact partners. On the 16 one-bit volumes separately compare against the clean acquisition as an idealized repeat read. This cannot detect persistent errors. Replay with pre-loss reference block inventories separately on all fresh native clean and bit trials. Check every output and saved range. No original bytes go to the reader. No diagnostic contributes to the primary result.
5. Separately run the pinned NIST CFReDS [file carving graphics](https://cfreds-archive.nist.gov/FileCarving/index.html) L0 through L5. Use a standalone 512-byte sector adapter for contiguous, two-run and adjacent transposition hypotheses, plus PhotoRec whole-space JPEG carving. No NTFS assumptions, allocation claim or learnable model. Score original-file equality offline with 09260002.jpg on each level and also 02010026.jpg on L4. L3 has missing data. These are repeated test objects, excluded from photo counts and NTFS statistics. Record extra exports separately.

Preserve raw trial observations, failure records, hashes and summaries. Never publish source photographs, private indexes, images or answer keys. Log harness corrections without changing the frozen decisions or cohort. Production support for raw disks, progressive JPEGs and arbitrary filesystems is outside this wave.

## Check conflicting observations

Use [the Phase 6 prerequisites](PHASE6.md) on controlled, read-only, unmounted NTFS images from the same stationary volume. Use a fresh directory on separate storage for each run. The existing limits for the research reader apply.

```bash
python -m phase6.reader read-a.img artifacts/review
python -m phase6.reader read-a.img artifacts/compare --compare-image read-b.img
```

Open the offline report in the output directory. The first command also checks equal-length, decodable candidates of at least 1,536 bytes for differences spanning at most 16 bytes. It flags **both** copies. Legitimate edits can trigger this warning. Inspect the other header and logical file offset in `copy_conflicts`.

The second command checks each exported range against the same offsets in a separate acquisition, including short final sectors. It checks volume length, boot sector and allocation bitmap. Matching metadata does not prove that both images came from the same stationary disk. A changed sector triggers a warning with a disk and file offset. Identical persistent errors can escape both checks. A warning never promotes a candidate. The original review bytes come from the first image.

### Verified repair after the freeze

An optional separate command, tested on synthetic fixtures only, combines complementary reads. It did not participate in the wave 1 measurements. Supply a trusted block catalog made independently **before loss**. Keep it private. Generating a catalog from recovered files would invalidate verification.

```bash
python -m phase7.reconcile read-a.img read-b.img trusted-blocks.json artifacts/verified
```

The first image determines the blind search and placement. Only full candidates that pass this search are eligible. The verifier keeps exact first-read matches or tries the other acquisition at the same physical offsets for one or two adjacent, uniquely localized mismatching sectors. Both observations may be damaged. A combination must pass the strict decoder, XMP check, block checks and whole-file digest. Each output records its acquisition number (0 or 1), physical offsets, logical offsets and lengths. No guessing, majority voting or rewriting of input bytes occurs. Keep both acquisitions to replay provenance. A wrong or untrusted inventory invalidates this assurance. Equality to an indexed file does not establish ownership.

## Reproduce or audit

The phase-7 branch at commit `6d92009` freezes the reader, warning policy, fixture selection and protocol. Subsequent commits contain evaluation tooling and a separate repair command. No model fit or threshold was changed. The archived **private** seal is now an explicit argument to each runner. This avoids publishing hashes of individual disk images.

To reproduce the tables without photos, extract the private evidence archive outside the repository. After building the decoder and installing the existing research dependencies, run the following from the repository root.

```bash
python -m pytest -q
python -m phase7.check ../evidence7 ../tables7
```

The extracted evidence root must contain `inventory.json`. The inventory detects changes in transit. It is stored with the observations and does not authenticate the producer. The checker verifies pairing, scenario membership, independent method counts, unchanged review bytes on repeat reads and solver configurations. Byte-level revalidation requires the original private materials.

### Original experiment workflow

The following is for the original experimenter with the historical manifests, photo archives, images and exclusion sets. All output paths must be fresh. The code expects the specific sealed pilot and reserve. Rebuilding a filesystem with new metadata can change its digest. Do not substitute new data and present it as this experiment.

```bash
python -m phase7.history ../sources35 ../pilot ../prior7 ../b35 ../b36b ../b36c ../b36e ../b36f ../data4
python -m phase7.fixtures ../pilot ../b35 ../sources35 ../prior7/prior.json ../wave7
mkdir -m 700 ../evidence7
cp ../wave7/seal.json ../evidence7/
python -m phase7.run ../wave7 ../evidence7/seal.json ../evidence7/solvers solvers
python -m phase7.run ../wave7 ../evidence7/seal.json ../blind7 blind
python -m phase7.run ../wave7 ../evidence7/seal.json ../aided7 aided
python -m phase7.score ../wave7 ../evidence7/seal.json ../blind7 ../aided7 ../evidence7/observations
python -m phase7.nist ../nist7 ../nist7-results
mkdir ../evidence7/nist
cp ../nist7-results/L*.json ../evidence7/nist/
python -m phase7.profile ../wave7 ../evidence7/seal.json ../blind7 ../nist7 ../nist7-results ../evidence7/profile
python -m phase7.check ../evidence7 ../tables7 --create-inventory
```

Place the six compressed graphics images and two JPEG test objects from the official [CFReDS graphics images and test files](https://cfreds-archive.nist.gov/FileCarving/index.html) in the NIST source directory. The [pinned public digests](results/phase7/nist_sources.json) are checked before use. The official [layout descriptions](https://cfreds-archive.nist.gov/FileCarving/ImageLayouts.htm) identify the expected objects. The raw adapter is limited to small lab fixtures. It reads the whole image with no concept of allocated space.

### Measurement notes

- Wall times include tool startup and export. Q-Recover also creates the offline review page. The host was shared with other work. Use these figures as descriptive measurements only.
- The original outer process recorded Bubblewrap memory. A separate repeat measured each tool inside its namespace with `wait4` and compared the exported bytes and filenames with the original run. Only inner-process peaks are reported for complete-tool comparisons. Experimental diagnostic rows have no profiling replay. Solver peaks are high-water marks of a shared process, so they cannot isolate individual solvers.
- Reference diagnostics ran separately. Only the index run received a target digest inventory. The repeat-read experiment uses the corresponding clean acquisition, an idealized control. No experimental result justifies automatic acceptance on a single unverified read.
