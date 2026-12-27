# Phase 8 · Manuscript and research release

[Manuscript draft](MANUSCRIPT.md) · [Recomputed tables](results/phase8/TABLES.md) · [Anonymous group counts](results/phase8/groups.csv) · [Release inventory](phase8/SHA256SUMS)

This research snapshot packages the existing JPEG reader, offline viewer, fixture generators, portable model weights and study scripts. The clean-environment check covers table reconstruction on the original host. Peer review, a second-host run and real-media validation are outstanding. **Blind automatic acceptance stays disabled.** The paper and the demonstration keep independent proof separate from candidate generation.

## Fast public check

Use the root of a fresh checkout or unmodified source archive. A Python 3.12 environment and NumPy suffice for the public comparison. No photo archive, private record, disk image, C compiler or model training is needed for this step.

```bash
python3.12 -m venv ../qr8
. ../qr8/bin/activate
python -m pip install numpy==2.3.5
python -m phase8.release
python -m phase8.tables
python -m phase8.tables --out ../tables8.md
cmp results/phase8/TABLES.md ../tables8.md
```

The first table recomputes the reader totals and bootstrap intervals from 21 groups × 3 methods in [groups.csv](results/phase8/groups.csv). Each row gives a collection, an anonymous group number within that collection, a method, volumes, target counts, intact placements and outcome counts. Time sums are in nanoseconds and peak process RSS in KiB. Review candidates are withheld. Duplicate controls, repeated acquisitions and trusted-index runs are excluded. The check uses the same seed and alphabetical group order as the original analysis. Tables 2 and 3 use the published [solver runs](results/phase7/solvers.csv) and [per-collection screening counts](results/phase73/results.json).

## Run the offline demonstration

The full instructions below use Linux x86-64 with Python 3.12. Install the distribution equivalents of the dependencies listed in the [baseline setup](PHASE3.md#run-the-baseline). Building needs a C compiler, Make and libjpeg headers. The generated demonstration requires NTFS-3G tools including `mkntfs`. The end-to-end tests additionally use PhotoRec from TestDisk and Bubblewrap with user namespaces.

```bash
python -m pip install -r phase8/requirements.txt
make
python -m phase8.demo ../lab8
python -m pytest -q test_phase8.py
```

Open `../lab8/Q_Recover_Phase8_Demo.html` offline. Select **Wrong join** and switch between **Blind review** and **Trusted SHA-256 list**. The file opens, then fails verification because the header and scan belong to different originals. **Split photo** passes verification. **Missing tail** preserves a prefix. All cases use generated data. The two original viewer reports and their source extents are in `../lab8/review` and `../lab8/checked`.

For the full development suite, install the [training dependencies](PHASE4.md#reproduce-development-and-scoring) separately, then run `python -m pytest -q`. The compact environment does not include model training libraries.

## Reader and benchmark map

| Purpose | Entry point and scope |
|---|---|
| Recover for review | `python -m phase6.reader volume.img ../review8 --deep` on an authorized volume image. Open the resulting index.html. Use a fresh output directory. |
| Check against prior evidence | [Digest and block-index verification](AUDIT.md#recovery-options) and [optional signed protection](INTEGRITY.md#commands). A trusted reference must be independent of the candidate. |
| Build controlled layouts | [Pilot](PHASE2.md), [robustness and reserve](PHASE35.md), [locked fixtures](PHASE7.md#original-experiment-workflow) and [paired faults](INTEGRITY.md#reproduce). Obtain archives under their own terms. |
| Inspect the frozen reader | [Three prefix checkpoints](results/phase41/models/), [whole-file estimator](results/phase6/frozen/model.json) and [warning lock](results/phase61/lock.json). A null threshold disables blind approval. |
| Reproduce primary and later trials | [First wave](PHASE7.md), [audit](AUDIT.md), [deep transfer](TRANSFER.md) and [integrity](INTEGRITY.md). The original protocols, harness corrections and exclusions remain visible. |

The image reader targets small NTFS volume snapshots up to 256 MiB, with 4 KiB clusters and aligned baseline JPEGs up to 4 MiB. Work on read-only copies and save results elsewhere. A review file is unverified even when its preview appears intact.

## Verify all archived results privately

Authorized holders can extract the four unchanged evidence archives into sibling folders under a single parent. Place each inventory directly inside the indicated folder.

| Directory | Archive | Expected files rebuilt |
|---|---|---|
| records7 | Q_Recover_Phase7_Evidence.zip | summary.json, sources.csv, scenarios.csv, solvers.csv, nist.csv |
| records71 | Q_Recover_Phase71_Audit.zip | audit.json |
| records72 | Q_Recover_Phase72_Evidence.zip | results.json |
| records73 | Q_Recover_Phase73_Evidence.zip | results.json |

```bash
python -m phase8.replay ../evidence
```

The replay verifies the pinned inventory digests, calls each phase's checker in a temporary directory, compares all eight matching files byte-for-byte and re-derives the public group counts. It also runs the public checks. The read-only evidence archives are excluded from the release. These checks verify recorded observations. To rerun physical recovery, use the original linked protocols and private fixtures. Reformatting NTFS changes timestamps and hashes. Do not treat repeats as new generalization tests.

## Create and inspect the release

```bash
python -m phase8.release --out ../Q_Recover_Phase8.zip
python -m zipfile -t ../Q_Recover_Phase8.zip
python -m zipfile -e ../Q_Recover_Phase8.zip ../unpacked8
cd ../unpacked8/Q-Recover-phase-8
python -m phase8.release
python -m phase8.tables
```

The packager uses an explicit list of source paths and digests. It rejects changed or missing files, links and unexpected model paths. It omits unlisted files, private records, signing keys, compiled binaries, disk images and photo datasets. Archive entries use stable paths, permissions, ordering and dates. A checksum list is a consistency check. Authenticate the original revision separately. Use an unmodified checkout with LF line endings. Publish no third-party datasets or private materials through this workflow.

## Independent replication checklist

- Start with a clean copy of the same revision on a separate host. Record the commit, archive SHA-256, OS, Python, NumPy, libjpeg and NTFS tool versions.
- Run the fast check, demo and tests. Preserve failures and skipped tests. Compare the eight original reports if the restricted archives are available. Record timing separately from the archived benchmark.
- Before any new accuracy claim, reserve unseen camera families, independent media and encoder groups. Freeze thresholds, coverage criteria, failure rules and paired analysis before scoring. Keep repeated faults and lost protection records as explicit negative controls.
- Report false complete claims and approved coverage together. Zero approvals give undefined error. The protected-storage result cannot qualify the blind reader for production.

The research branch bases the publication on [Phase 7.3](https://github.com/sudip-005/Q-Recover/commit/aed1eeb4ff8b0cf4005d6f7e58f43059932473d9). Phase 8 changes no prior model, threshold, photo selection or recovery decision.
