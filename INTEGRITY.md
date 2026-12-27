# Phase 7.3 · Single-image JPEG corruption

**Phase 7 evaluation is complete. Phase 8 can begin with publication and reproducibility work. Deployment of automatic blind recovery remains blocked.** A JPEG can change by one bit and still be another valid JPEG. A decoder, a high ranking score or a quiet visual check cannot establish which version was originally saved.

[Protocol](results/phase73/PROTOCOL.md) · [Frozen code](https://github.com/sudip-005/Q-Recover/commit/7633d04ede315a60d667505166cf4a3223ce86ab) · [Counts by collection](results/phase73/results.json) · [Previous trial](TRANSFER.md)

## What changed for an existing unprotected file

The reader keeps previous warnings and adds two advisory checks. One checks whether an unusual cosine component in an 8 × 8 block disagrees with neighboring pixels. The other checks for a color or brightness step that wraps between scan rows. The offline viewer points to a region for inspection. A natural edge can trigger either check. Every full candidate remains in review unless there is independent verification. No image bytes are changed by these checks.

In the previous deep trial, 81 wrong full candidates each differed from the original by one bit. Of those, 64 changed at most 64 decoded pixels, and 43 changed every affected color channel by no more than eight levels. The combined checks warned on **6/81**, up from **2/81**. Of the four additional alerts, three also appeared on the clean counterpart. Clean alerts rose from 0 to 4 of 113. **75 errors remained silent.**

## Evaluation on new photographs

We excluded 3,160 prior references and screened for repeated file bytes, identical decoded pixels and perceptual near-duplicates. Feature development used 210 pilot training images. Calibration used 360 additional intact images. We froze the code, policy and ordered test manifest before scoring another 420 photos. No model was retrained. Every original received one scan bit flip beyond the first 4 KiB, including cases that failed to decode. Unseen photographs came from familiar collections. Independence by camera or photographer is unproven.

| Collection | Intact photos | Clean alerts, old → combined | Damaged files failing validation | Damaged files passing validation | Warnings among those passing, old → combined | Silent errors |
|---|---:|---:|---:|---:|---:|---:|
| Flowers | 120 | 3 → 5 | 55 | 65 | 6 → 9 | 56 |
| Pets | 120 | 3 → 4 | 34 | 86 | 2 → 7 | 79 |
| Imagenette | 120 | 1 → 2 | 40 | 80 | 4 → 9 | 71 |
| Caltech | 60 | 3 → 5 | 20 | 40 | 4 → 4 | 36 |
| **Total** | **420** | **10 → 16** | **149** | **271** | **16 → 29** | **242** |

Warnings among decodable errors increased from 5.90% to 10.70%. Clean alerts increased from 2.38% to 3.81%. Two of the 13 additional damaged alerts also appeared on the clean counterpart. The new checks offer limited help with inspection. A clean result has no evidentiary weight for accepting a file. The balanced paired test does not estimate real-world fault prevalence.

### Fragmented deep recovery

The first 16 photos from each collection were also recovered from eight pairs of controlled NTFS volumes, with two to six shuffled runs per file. This is a subset of the 420, counted separately. Each isolated process received one disk image. We checked physical ranges, allocation, overlapping claims, output bytes and the expected file at each source header afterwards.

| 64 targets per arm | Exact full | Incorrect full | Incorrect with warning | Incorrect without warning | Partial | Automatic approvals |
|---|---:|---:|---:|---:|---:|---:|
| Intact | 61 | 0 | 0 | 0 | 3 | 0 |
| One flipped bit | 0 | 36 | 1 | 35 | 28 | 0 |

All partial prefixes matched. One exact clean file triggered an alert. The previous checks alone warned on zero of these 36 incorrect full candidates. **Blind error among accepted files is undefined because there were zero approvals. The 1% requirement remains unmet.** Never count withheld files or structural failures as successful recoveries.

## Optional protection for future photos

When the original is known to be clean, the optional tool inserts a 91-byte APP15 record before the first scan, without recompressing pixels. It embeds length, insertion point, byte and position parity, and an Ed25519 signature over the record header and every original byte. A single changed bit in the original payload changes the parity by its mask and byte index. The reader tries at most one correction and requires the signature to verify. It removes the record to restore the exact original. This requires an independently trusted public key and prior preparation, with no per-photo lookup index.

**Keep the signing key private and off the source device.** Back up the trusted public key separately and check its fingerprint through an independent channel. Never sign an uncertain recovery as a reference. A signature attests to bytes approved by the key holder. It cannot prove the file was intact before signing or identify the owner, filename or latest version.

| Controlled test | Result |
|---|---:|
| Intact protected round trip | 420/420 byte-exact |
| Protected files with one scan bit changed on 42 NTFS volumes | 420/420 byte-exact |
| Wrong key | 420/420 refused |
| Two changed bits | 420/420 refused |
| Altered signature | 420/420 refused |

The protected volumes contained only the damaged copies in contiguous free extents. We checked the exported files independently against the original bytes, the recorded input, free clusters, bit locations and signatures. Zero of 420 accepted outputs were wrong. An illustrative one-sided 95% upper bound is **0.71%** under independent, comparable trials. Files share sources and volume layouts. That calculation cannot certify production reliability, cover arbitrary damage, or justify automatic acceptance of unprotected files.

In a **post-trial simulation**, we signed clean lab originals, then substituted the exact bytes of the 81 earlier damaged candidates around the embedded record. All 81 were restored exactly. This demonstrates the benefit of prior preparation at the file level. It used clean originals and did not recover the old unprotected files from a single damaged read. These cases do not increase the independent sample size.

### Commands

Use the existing Linux setup with the C decoder and libjpeg development headers. The ordinary review command also uses the research dependencies. Keep keys, test inputs and outputs outside the repository. Use fresh output paths.

```bash
python -m pip install -r requirements-ml.txt -r requirements-protection.txt
make
python -m phase6.reader volume.img ../review --deep
```

Open `../review/index.html` to inspect candidates. Keep the original image read-only. Use the [trusted digest or catalog path](AUDIT.md#recovery-options) when available. For new known-good files, generate keys once and protect each clean original before storage.

```bash
python -m phase6.protect keygen ../keys
python -m phase6.protect protect ../keys/signing.key clean.jpg ../protected.jpg
python -m phase6.protect restore ../keys/trusted.pub ../protected.jpg ../restored.jpg
cmp clean.jpg ../restored.jpg
python -m phase6.signed_volume volume.img ../keys/trusted.pub ../verified
```

The last command reads a separate volume containing protected files. It exports verified JPEGs and a provenance report, including zero-based byte offsets and the bit mask for each correction. Use `restore` directly on an assembled protected candidate when all its bytes are available. A missing or damaged record, a lost public key, re-encoding, stripped metadata, missing ranges or multiple changed bits may prevent recovery. Files outside the scanner's search space may be absent from the report. The scanner handles cluster-aligned, contiguous free space on small NTFS images up to 256 MiB, 4 KiB clusters and baseline JPEGs up to 4 MiB including the record. Fragmented protected recovery was not evaluated.

## Reproduce

After extracting the private evidence archive into `../records73`, run the following from the repository root.

```bash
python -m pytest -q
python -m phase7.report73 ../records73 ../recomputed73
cmp results/phase73/results.json ../recomputed73/results.json
```

The checker verifies an inventory, recalculates thresholds, pairs the observations with the frozen manifest and checks recorded decisions and corrections. It does not recreate missing photos or prove the archive's origin. To repeat the physical experiment, first follow [the Phase 7.2 reproduction steps](TRANSFER.md#reproduce-the-checks). The raw trial also needs the pinned archives, the original pilot split for calibration, NTFS tools and Bubblewrap.

```bash
python -m phase7.photos73 ../records72 ../transfer72 ../sources35 ../flower_photos.tgz ../cohort73
python -m phase7.calibrate73 ../pilot ../cohort73 ../cal73 --jobs 4
python -m phase7.study73 ../cohort73 ../trial73 --jobs 4
python -m phase7.verify73 ../cohort73 ../trial73 ../audit73.json
python -m phase7.replay73 ../transfer72 ../trials72 ../replay73.json
python -m phase7.counterfactual73 ../transfer72 ../trials72 ../replay73.json ../counterfactual.json
```

The signing keys are ephemeral. Expect new key fingerprints and disk hashes on a rerun. Compare file identities, bit positions, decisions and bytes. Do not tune on any of these photographs again.

## Phase 8 handoff

1. Publish the study conditions, frozen revisions, denominators, negative results and reproduction instructions. Keep the protected results separate from blind inference and historical replays.
2. Reproduce the work on a second host. For stronger claims, reserve a camera-disjoint collection with a locked plan for real damaged media, persistent faults, fragmentation and lost records.
3. Keep automatic blind acceptance disabled. Revisit it only after a frozen rule passes independent validation with actual accepted outputs, sufficient coverage and the 1% requirement. Do not use calibration controls or spent evaluations as fresh evidence.
