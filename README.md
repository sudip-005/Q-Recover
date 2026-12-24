# Q-Recover

Can a recovery tool reconstruct the exact bytes of a fragmented JPEG and recognize when a piece is missing?

**Phase 1 passed.** The first experiment copies an intact file from a known NTFS path and verifies every byte. The directory entry still exists. Deleted-file discovery, fragment matching and AI are future experiments.

## Run the experiment

Use Linux or Ubuntu in WSL with Python 3.12. From the repository root run

```bash
sudo apt-get update
sudo apt-get install -y ntfs-3g python3-venv
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q -s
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
| 2 | Build a 300-photo pilot with block maps and controlled deletions | Next |
| 3 | Implement carving and compare with PhotoRec | Planned |
| 4 | Train a graph neural network to score fragment joins | Planned |
| 5 | Compare quantum-inspired search with classical solvers | Planned |
| 6 | Calibrate confidence and integrate recovery | Planned |
| 7 | Evaluate on held-out disk images | Planned |
| 8 | Publish methods, limitations and reproducible results | Planned |
