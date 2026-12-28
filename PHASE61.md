# Phase 6.1 | Check corruption and save verified ranges

Use the [Phase 6 Linux setup](PHASE6.md#try-the-demonstration) with Python 3.12, NumPy, the decoder and NTFS utilities. Work only with an authorized, controlled, unmounted NTFS volume image. Use a fresh output directory on separate storage. The existing JPEG and volume limits still apply.

## Try the synthetic demo

```bash
python -m phase6.demo_blocks artifacts/blocks-demo
```

Open `artifacts/blocks-demo/Q_Recover_Phase61_Demo.html` locally. Select the damaged file. The report marks a 512-byte gap beginning at file offset 6,144. The two downloads stop before and resume after the gap. The viewer also shows a verified JPEG, a rejected wrong join and a verified first cluster from a truncated file. All photos in this demo are synthetic.

## Recover with the evidence available

**No inventory** — run the reader directly. Look at warnings first. The visual and metadata checks are advisory. Unflagged candidates can still be wrong. Treat partial bytes as unverified.

```bash
python -m phase6.reader sample.img artifacts/review
```

**Whole-file SHA-256 list** — supply one trusted digest per line to verify complete candidates. Full files absent from the list are discarded. This mode cannot verify partial bytes.

```bash
python -m phase6.reader sample.img artifacts/whole --known-sha256 trusted.txt
```

**Trusted block index** — generate an index from intact originals before loss or from independent known-good copies. Never generate it from the candidates being tested. Keep it protected and separate from the image. The index includes lengths and digests for file contents and 512-byte ranges. An untrusted or incomplete list can give misleading results or withhold legitimate files.

```bash
python -m phase6.catalog trusted-blocks.json originals/*.jpg
python -m phase6.reader sample.img artifacts/indexed --block-index trusted-blocks.json
```

The two inventory options are mutually exclusive. The builder accepts baseline single-scan JPEGs up to 4 MiB each. The maximum index size is 64 MiB. A whole-file digest list alone cannot reconstruct a block index.

## Understand the output

Open `index.html` in the output directory. Retain `report.json` with the files. The viewer contains previews and source information, so keep the directory private.

- `complete/` contains only full digest matches under the released policy. A uniquely verified metadata replacement records the prior beam extents and replaced logical offsets.
- `review/` contains unverified whole candidates when no inventory is supplied. A warning is evidence to inspect, never a probability of correctness.
- `partial/` keeps first clusters and independently verified ranges. Indexed mode withholds prefixes absent from the inventory. For localized damage, each surviving range has its own file. Keep their file offsets. Joining the parts would erase the gap.
- A rejected decision has no exported bytes. The original image is never modified.

For an indexed mismatch, the reader checks equal-length entries and requires a unique match with one or two adjacent mismatching 512-byte blocks, at least two distinct matching block digests and at least three quarters of the blocks matching. The final block may be shorter. Each exported range is verified against the source. Entire mismatching blocks are omitted, including any surviving bytes within them.

Use the final `outputs[].status` in the v2 report. A split result has no single filename. Read `parts[].name`, `file_offset`, `bytes`, `sha256` and `extents` for each download. The `gaps` array gives omitted file offsets and lengths. Offsets start at zero. The nested beam decision predates verification.

## Reproduce the checks

With the private evidence archive extracted to `../evidence61`, verify all record digests and regenerate the [group table and intervals](results/phase61/README.md). No original photos are needed for this numerical check.

```bash
python -m pytest -q
python -m phase6.check61 ../evidence61 ../tables61
```

For an independent replication, use the [Phase 6 inputs](PHASE6.md#reproduce-the-study), Bubblewrap and fresh directories. The builder regenerates all earlier exclusions. It writes 144 images of 16 MiB each. Keep private inputs outside the source tree and Python runtime. A new NTFS build produces its own seal. Lock the validation policy before confirmation.

```bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m phase6.fixtures61 ../sources35 ../pilot ../inputs61 ../b35 ../a ../b ../c ../release ../data4
python -m phase6.audit61 validation ../inputs61 ../validation61 --seal ../inputs61/seal.json
python -m phase6.audit61 confirmation ../inputs61 ../confirmation61 --seal ../inputs61/seal.json --lock ../validation61/lock.json
python -m phase6.regression61 ../inputs61 ../integration61 --seal ../inputs61/seal.json
```

The integrated regression uses the deployed warning threshold. The audit commands use the replication threshold. For the original historical replay, run `python -m phase6.audit61 replay ../inputs6 ../replay61` on the original sealed Phase 6 inputs. The integrated regression also accepts `--previous ../inputs6`. Keep all prior evaluation photos excluded from future independent tests.

[Results, limitations and post-test changes](results/phase61/README.md)
