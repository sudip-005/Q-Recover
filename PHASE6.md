# Phase 6 | Review and verify recovery

For the current reader, see [Phase 6.1 and the v2 report format](PHASE61.md). The original Phase 6 trial is preserved below.

Use this experimental reader on a controlled, authorized, unmounted NTFS image that begins at byte zero. It reads a regular file and writes to a fresh private output directory. Keep the output on a separate disk from any source being recovered.

**Default behavior** — A decodable candidate stays in review. The [Phase 6 trial](results/phase6/README.md) found that a JPEG can decode successfully after a single bit changes. A matching digest from a trusted prior inventory can establish byte identity. A preview alone cannot.

## Try the demonstration

Use the [Linux setup through make](PHASE3.md#run-the-baseline) with Python 3.12, the project requirements and NTFS tools. Run commands at the repository root.

```bash
python -m pip install numpy==2.3.5
python -m pytest -q
python -m phase6.demo artifacts/demo6
```

Open `artifacts/demo6/Q_Recover_Phase6_Demo.html` locally. The standalone demo includes synthetic downloads. Its source volume contains an intact fragmented JPEG, a header paired with another image’s body and a truncated file. The demo checks the exact bytes of each outcome. The `review` and `checked` directories show the same image before and after applying an independent inventory of the synthetic originals. The rejected join is decodable. Only the checksum check rejects it.

## Read one image

```bash
python -m phase6.reader sample.img artifacts/review6
python -m phase6.reader sample.img artifacts/checked6 --known-sha256 trusted.txt
```

The second command is optional. Supply one 64-character hexadecimal SHA-256 digest per line, without filenames or blank lines. Use an independently obtained list of expected originals. When a list is supplied, the reader discards any full candidate absent from it, including legitimate files missing from an incomplete list. The list cannot override a competing ownership claim, invalid metadata, incomplete search or partial decision. A match verifies content against the supplied list. It does not establish the original filename, file owner or disk history.

Open `index.html` in the output directory. The viewer needs no server. Filter by status, search by header offset or checksum and select a run to locate it on the volume. Switch between decimal and hexadecimal offsets. All ranges use a zero-based start and byte count. Protect the entire output directory because the HTML embeds downscaled previews and file information.

| Directory or file | Meaning |
|---|---|
| `complete/*.jpg` | Complete beam candidates that matched a trusted digest under the released policy |
| `review/*.candidate` | Full-length candidates awaiting independent verification |
| `partial/*.partial` | First surviving header cluster only, without generated pixels or added end markers |
| `report.json` | Final decisions, reasons, hashes, source extents, nested beam diagnostics and timings |
| `actions.npz` | Raw graph actions and scores for offline inspection |

Use `outputs[].status` for the final decision. The nested `beam.status` records the earlier search result. A rejected candidate has no exported file. A checksum mismatch records the attempted ranges separately. Every exported byte is checked against the original source range. Allocated, overlapping or unaligned ranges fail verification. Existing output directories are refused.

The [Phase 5 limits](PHASE5.md#read-one-image) apply. The reader supports small NTFS images up to 256 MiB with 4 KiB clusters, a maximum of 256 graph runs and cluster-aligned baseline single-scan JPEGs up to 4 MiB and eight runs each. Keep using the pinned Phase 4.1 models and the fixed-call beam search. The stop score, gap and seam measures are diagnostics. A missing runner-up gives no measured gap.

## Reproduce the study

To recompute the original numerical results, extract the private Phase 6 evidence archive into `../evidence6`. It holds observations without original photos or volumes. The first command uses only fit and validation. The second checks their fingerprints against the committed model. Compare the test index digest and aggregate outputs with the [trial records](results/phase6/trial/).

```bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m phase6.train ../evidence6/fit ../evidence6/validation ../retrain6
python -m phase6.report ../evidence6/fit ../evidence6/validation ../evidence6/test ../tables6
```

For a new replication, use Bubblewrap, the [previous input directories and source archives](results/phase41/REPRODUCE.md#reproduce-the-study) and about 5 GiB for the NTFS images. Keep private data outside the source tree and Python runtime. The builder uses both prior Phase 5 exclusions. Filesystem metadata can change across builds and therefore creates a different seal.

```bash
python -m phase6.fixtures ../sources35 ../pilot ../inputs6 ../b35 ../a ../b ../c ../release ../data4
python -m phase6.replicate ../inputs6 ../replication6 --jobs 4
```

Replication copies the new seal, collects fit and validation records, locks a separate model before test collection, generates reports and runs the paired bit-restoration diagnostic. Only the offline scorer receives target maps and reference bytes. The deployed reader always uses the [original pinned estimator](results/phase6/frozen/model.json). Repeating the same cohorts checks reproducibility and cannot establish independent generalization.
