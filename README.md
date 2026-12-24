# Q-Recover

Can a recovery tool reconstruct the exact bytes of a fragmented JPEG and recognize when a piece is missing?

**Phase 2 completed.** The benchmark contains 300 distinct photos in 140 NTFS images. All seven deletion and fragmentation scenarios passed replay checks. Phase 3 will test how many files a recovery algorithm can reconstruct.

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
| 3 | Implement carving and compare with PhotoRec | Next |
| 4 | Train a graph neural network to score fragment joins | Planned |
| 5 | Compare quantum-inspired search with classical solvers | Planned |
| 6 | Calibrate confidence and integrate recovery | Planned |
| 7 | Evaluate on held-out disk images | Planned |
| 8 | Publish methods, limitations and reproducible results | Planned |
