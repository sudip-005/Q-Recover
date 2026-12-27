# Q-Recover

Can a recovery tool reconstruct the exact bytes of a fragmented JPEG and recognize when a piece is missing?

**[Phase 8 · Research release candidate](PHASE8.md).** The manuscript reports 721 exact reconstructions among 743 intact placements and 935 total placements. Blind automatic acceptance remains disabled. Rebuild the main comparison from anonymous group counts or try the offline demo on synthetic data.

[Read the manuscript](MANUSCRIPT.md) · [Recompute three tables](PHASE8.md#fast-public-check) · [Run the demo](PHASE8.md#run-the-offline-demonstration) · [Check and package the release](PHASE8.md#create-and-inspect-the-release)

**[Phase 7 complete · Single-image integrity](INTEGRITY.md).** On 420 new photos, 149 single-bit faults failed JPEG validation. The combined visual checks warned on **29/271** remaining wrong files and **16/420** clean controls. **242 errors stayed silent.** Automatic blind acceptance remains disabled. With prior signed protection and a trusted key, a separate NTFS test restored **420/420** originals exactly. Production deployment remains blocked.

**[Phase 7.2 · Deep review and three independent reads](TRANSFER.md).** On 128 new photos, optional deep review raised byte-exact intact recovery from **94 to 113** without a pre-loss index. It also increased unflagged incorrect candidates from 69 to 79 on single-bit damage. Three separately corrupted reads yielded 113 exact full files and 15 partials in simulation. Shared errors survived. Automatic acceptance remains disabled without independent verification.

**[System audit across Phases 1–7](AUDIT.md).** All 240 tests passed and 99 NTFS replays matched the archived decisions. On 32 additional photos, blind review recovered **20/32** exactly. A separate recovery mode with a trusted pre-loss index recovered **32/32** intact and saved **99.49%** of bytes as verified ranges after single-bit damage. Blind recovery still produced incorrect candidates. Automatic acceptance remains disabled without independent verification.

**Phase 7 · First locked evaluation.** Q-Recover reconstructed **721/743 intact placements (97.04%)** across 83 primary NTFS images. The wave used 225 held-out photos and 16 additional copy-control images. Single-bit damage still yielded 54 incorrect full candidates. Blind warnings caught two. A trusted pre-loss index localized all 54, retaining 99.12% of their bytes as separate verified ranges. **Automatic acceptance remains disabled without independent verification.**

[Results and limitations](results/phase7/README.md) · [Compare acquisitions](PHASE7.md#check-conflicting-observations) · [Verified two-read repair](PHASE7.md#verified-repair-after-the-freeze) · [Reproduce the tables](PHASE7.md#reproduce-or-audit)

**Phase 6.1 silent corruption audit.** With a trusted pre-loss block index, the reader isolated all 190 incorrect candidates on the new bit-damage workloads and preserved 99.20% of their bytes as separate verified ranges. The visual warning alone caught only 6 of 190. Automatic acceptance remains disabled without independent verification. A separate metadata check now warns about suspect joins inside JPEG application segments.

[Run the demo and reader](PHASE61.md) · [Results and limitations](results/phase61/README.md) · [Frozen protocol](results/phase61/PROTOCOL.md)

**Phase 6 review and verification.** The reader reconstructed **508/539 intact files (94.25%)** on 160 unseen photos across 80 volumes. All 62 incorrect candidates came from deliberate single-bit damage. No confidence threshold qualified for automatic acceptance. The new offline viewer keeps candidates in review, saves partials separately and can verify complete files against trusted SHA-256 digests.

[Try the demo](PHASE6.md#try-the-demonstration) · [Read one image](PHASE6.md#read-one-image) · [Study and limitations](results/phase6/README.md) · [Frozen protocol](results/phase6/PROTOCOL.md)

**Phase 5.1 audit.** The revised default beam reader recovered **307/322 intact targets (95.34%)** on 80 additional photos and made zero false complete claims. It recovered 940/962 intact targets on the earlier replay, up from 936. The Phase 5 command now checks alternative solver exports against fixed-call beam. Confidence scores remain uncalibrated.

[Audit and Phase 6 handoff](results/phase51/README.md) · [Run the reader](PHASE5.md#read-one-image) · [Independent results](results/phase51/default.csv)

**Original Phase 5 search results.** Beam search recovered **936/962 intact targets (97.30%)** on 240 new photos under a fixed scoring limit. Under the time limit it recovered 935. Neither run made a false complete claim. The uncapped Phase 4.2 reader recovered 941 but made one false claim. Quantum-inspired search trailed beam by 4.44 percentage points under equal time. On matched layouts, familiar photos scored 97.10% and fresh photos 97.30% with fixed-call beam.

[Read the comparison and overfitting check](results/phase5/README.md) · [Run Phase 5](PHASE5.md#read-one-image) · [Reproduce the study](PHASE5.md#reproduce-the-comparisons) · [Frozen protocol](results/phase5/PROTOCOL.md)

**Phase 4.2 false recovery checks.** The reader now withholds complete JPEGs with malformed standard XMP or a strong competing claim on a fragment. On the audit replay, both incorrect complete files became verified partials. All 1,897 exact recoveries were preserved. On 160 new photos across five layouts, neither version made a false complete claim. One valid file became a partial, reducing exact recoveries from 621 to 620 of 640 intact targets.

[Paired results and limitations](results/phase42/README.md) · [Run the Phase 4.1 reader](results/phase41/REPRODUCE.md#read-a-controlled-volume) · [Regression tests](test_acceptance.py)

**Phase 4.1 results.** On matched workloads, the revised JPEG fragment ranker reduced the train-to-test gap from **7.00 to 0.53 percentage points**. On all ten layouts it ranked the right link first 91.89% of the time versus 78.50% for the matched MLP. The two recovered 1,763 and 1,762 of 1,779 intact targets respectively. Their difference in file recovery remains inconclusive. The new decoder checks cost about three times the original reader time.

[Generalization report](results/phase41/README.md) · [Run the revised reader](results/phase41/REPRODUCE.md) · [Fresh benchmark](results/phase41/fresh.csv) · [Frozen comparison](results/phase41/PROTOCOL.md)

**Original Phase 4 results.** The GNN reader recovered **509/512 intact targets (99.41%)** on 80 fresh photos across nine layouts. It made zero incorrect complete claims. The adaptive Phase 3.5 reader recovered 449 and a simpler neural model recovered 508. All 60 extra recoveries over Phase 3.5 came from fully scattered fragments. Join ranking still weakened on new photos.

[Results and overfitting checks](results/phase4/README.md) · [Run the GNN reader](PHASE4.md#run-the-selected-reader) · [Frozen checkpoints](results/phase4/models/) · [Workload results](results/phase4/fresh.csv)

**Phase 3.5 follow-up.** On 80 new photos across eight layouts, byte-exact recovery improved from 397 to 432 of 434 intact targets (99.54%). No damaged target was marked complete. After investigating the two misses, a further fix recovered both on replay. The 20-photo reserve was subsequently evaluated in Phase 7.

[Follow-up report and limitations](results/phase35/followup/README.md) · [Results by layout](results/phase35/followup/summary.csv) · [Evaluation history](results/phase35/followup/PROTOCOL.md)

[Original Phase 3.5 report](PHASE35.md) · [Before and after](results/phase35/comparison.csv) · [Frozen protocol](results/phase35/PROTOCOL.md)

[Phase 3 report and setup](PHASE3.md) · [Validation metrics](results/validation.json) · [Training metrics](results/train.json) · [Stress metrics](results/stress.json)

## Carve deleted photos

After the [Linux build steps](PHASE3.md#run-the-baseline), use a fresh destination for a controlled NTFS volume image.

```bash
python -m baseline sample.img artifacts/recovered
```

Check the exported byte ranges in `report.json`. Treat every complete image as a candidate until verified against an independent original.

[Build or replay the pilot](PHASE2.md) · [Pilot results](phase2_results.json) · [Benchmark code](benchmark/)

## Run the Phase 1 experiment

Use Linux or Ubuntu in WSL with Python 3.12. From the repository root run

```bash
sudo apt-get update
sudo apt-get install -y ntfs-3g python3-venv
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q -s test_phase1.py
```

Expect **8 passed** and a JSON record containing the source hash, JPEG hash, offset, dimensions and environment. The NTFS formatter may warn that its temporary file is not a bootable device. No mounting or administrator privileges are needed for tests. The generated image lives in pytest's temporary directory.

## Extract a known file

For an authorized, controlled NTFS volume image starting at byte zero, use a fresh output filename.

```bash
python recover.py sample.img /photo.jpg recovered.jpg
```

The reader opens the image read-only, looks up the file in the NTFS Master File Table and checks its data against the raw bytes. It validates the JPEG and rechecks the image hash before creating the output. The JPEG hash lets an evaluator compare it with an independently stored original. Successful decoding alone cannot prove an exact recovery.

[Experiment protocol and first run](PROTOCOL.md) · [Reader](recover.py) · [Tests](test_phase1.py)

## Roadmap

| Phase | Goal | Status |
|---|---|---|
| 1 | Define scoring and verify intact extraction | Passed |
| 2 | Build a 300-photo pilot with block maps and controlled deletions | Passed |
| 3 | Implement carving and compare with PhotoRec | Passed |
| 3.5 | Test boundaries, damage, shuffled joins and independent photos | Follow-up complete |
| 4 | [Train and evaluate a graph neural network for fragment joins](PHASE4.md) | [Generalization follow-up complete](results/phase41/README.md) |
| 5 | Compare quantum-inspired search with classical solvers using the frozen prefix scorer | [Evaluated](PHASE5.md) |
| 6 | Calibrate confidence and integrate recovery | [Review and verification available](PHASE61.md) |
| 7 | Evaluate on held-out disk images | [Wave 1 complete](results/phase7/README.md) · [System audit and camera-tag check](AUDIT.md) · [Index-free trials](TRANSFER.md) · [Single-image evaluation complete](INTEGRITY.md) · Device independence unproven |
| 8 | Publish methods, limitations and reproducible results | [Draft and reproducible package ready](PHASE8.md) · Independent replication pending |
