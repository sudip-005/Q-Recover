# Phase 3.5 | Robustness and generalization

**The nonzero-gap failure improved substantially. Shuffled fragments remain the main source of incorrect reconstructions.** On the one-time Caltech 101 evaluation, exact recovery rose from **81/178 (45.51%) to 156/178 (87.64%)** among intact targets. Incorrect complete claims fell from 15/96 to 1/157. A JPEG that opens successfully can still contain bytes from the wrong photo.

[Phase 3 reference](https://github.com/sudip-005/Q-Recover/commit/265d51d4a9fd81581601152a2209e6e786bbc6ed) · [Frozen Phase 3.5 code](https://github.com/sudip-005/Q-Recover/commit/8362b5ed714d02b68ebf4788611e25894480fbbb) · [Evaluation protocol](results/phase35/PROTOCOL.md) · [Manifest hashes](results/phase35/seal.json)

## Held-out results

We froze the reader, scorer and manifest hashes before either reader processed the Caltech volumes. No threshold changed after evaluation. Each of 40 photos from distinct categories appeared in seven layouts, giving 280 correlated targets across 28 volumes. Of those targets, 178 retained all original bytes in unallocated space and 102 were damaged or reused.

| Caltech layout | Intact | Phase 3 exact | Phase 3.5 exact | Wrong complete, before → after | Phase 3.5 partial | No export |
|---|---:|---:|---:|---:|---:|---:|
| Four pieces with clean gaps | 40 | 40 | 38 | 0 → 0 | 2 | 0 |
| One random cluster after the first piece | 40 | 2 | 38 | 0 → 0 | 2 | 0 |
| Random bytes or text in every gap | 40 | 0 | 38 | 0 → 0 | 2 | 0 |
| Uneven, shuffled pieces | 40 | 21 | 24 | 5 → 1 | 15 | 0 |
| 512-byte overwrite | 0 | 0 | 0 | 4 → 0 | 40 | 0 |
| 4,096-byte overwrite | 0 | 0 | 0 | 6 → 0 | 40 | 0 |
| NTFS allocation and reuse | 18 | 18 | 18 | 0 → 0 | 0 | 22 |
| **Total** | **178** | **81** | **156** | **15 → 1** | **101** | **22** |

The new reader returned two previously recoverable clean files as partials. One of 25 complete claims on shuffled fragments was wrong. All 80 deliberately overwritten files yielded literal prefixes, and 22 targets lost their headers in the NTFS workload. No damaged Caltech target was claimed complete.

[Caltech counts before](results/phase35/before-caltech.json) · [Caltech counts after](results/phase35/after-caltech.json)

## What changed

- The [reader](baseline/carve.py) can split a run without a zero-filled separator. It looks for incompatible JPEG scan markers and long printable text, while allowing stuffed bytes, restart markers and end markers. It skips parsed metadata and retries incomplete headers on larger extents that exclude successful primary claims.
- The [decoder](baseline/decoder.c) measures abrupt row changes. Additional checks on candidate joins reject some plausible but incorrect JPEG reconstructions. Strong natural edges can also lead to rejection.
- A partial export stops after at most the first cluster. This limits contamination at the cost of discarding surviving bytes. The reader never synthesizes missing content. It records the disk offsets used for each export.
- The [isolated runner](benchmark/robust_run.py) presents each reader with a read-only volume and hides the answer keys. The [scorer](benchmark/robust_score.py) checks hashes, verifies exported bytes against source extents and compares them with the independent originals. An exact match requires an intact target. The false complete rate divides wrong claims by all complete claims. It is undefined when there are no complete claims.

## Workloads and evaluation boundaries

The [builder](benchmark/robust.py) uses seed 350701 and unchanged, baseline single-scan JPEGs of 16,384 to 120,000 bytes. It records SHA-256 hashes, filters identical decoded pixels and excludes difference hashes within five bits of an earlier selection. These checks reduce duplicate risk but cannot identify every related photo.

| Source and role | Photos | Phase 3 exact / intact | Phase 3.5 exact / intact |
|---|---:|---:|---:|
| [Oxford-IIIT Pet](https://www.robots.ox.ac.uk/~vgg/data/pets/) development | 40 | [91/175](results/phase35/before-pets.json) | [174/175](results/phase35/after-pets.json) |
| [Imagenette](https://github.com/fastai/imagenette) development | 40 | [86/179](results/phase35/before-imagenette.json) | [164/179](results/phase35/after-imagenette.json) |
| [Caltech 101](https://doi.org/10.22002/D1.20086) one-time evaluation | 40 | 81/178 | 156/178 |
| Caltech 101 private reserve, distinct categories | 20 | Unused | Unused |

**The pooled result includes development data.** Across 84 volumes and 840 targets, exact matches rose from 258/532 to 494/532. Wrong complete claims fell from 26/284 to 2/496. Both remaining errors involved shuffled fragments. Of 308 damaged targets, none were claimed complete, down from 20. All 281 partial exports matched original prefixes. The other 63 targets lost their headers. See the [scenario comparison](results/phase35/comparison.csv).

Six controlled cases place four pieces per photo in free NTFS clusters. The overwrite cases replace a randomly selected sector in a middle cluster or the whole middle cluster. The seventh case uses [ntfs-3g writes and deletions](benchmark/churn.py) on disposable 16 MiB images with 4 KiB clusters. It interleaves temporary and retained files, fills space, deletes temporary files, writes ten photos, verifies their live contents and records their NTFS data runs. It then deletes the photos, checks their allocation status and writes three replacement files.

The allocator fragmented 26/120 photos across the three sources, including **none of the 40 Caltech photos**. Of 52 intact targets after reuse, 51 were recovered exactly. This workload exercises a real Linux NTFS allocator. It leaves Windows allocation patterns, SSD TRIM, larger volumes and other JPEG variants untested.

## Regression checks and next steps

- In the [reused Flowers audit](results/phase35/audit-recheck.json), the nonzero-gap result rose from 0/150 to 141/150. Five exported prefixes matched, four targets yielded no file and the four previously contaminated partials were eliminated.
- The [old validation set](results/phase35/reused-validation.json) still yielded 270/270 exact and 45 partial. The partial byte count fell from 733,184 to 184,320. The initial shortlist covered 787/810 true joins, down from 810/810. Its metric excludes the separate metadata retry.
- The held-out results show improvement on a new source, with remaining sensitivity to layout. Before training a GNN, investigate the wrong shuffled joins and clean-file regressions using development data. Treat the evaluated Caltech results as historical evidence from now on.
- The runner excludes the private reserve of 20 photos on 14 volumes. Keep those images and keys separate until a future reader and scoring protocol are frozen. The original 45-photo Phase 7 test set also remains unused. The reserve shares the Caltech source and workload generator, so it tests new photos under familiar conditions.

## Replay

Follow the [Linux setup](PHASE3.md#run-the-baseline) through dependency installation. Use fresh output directories outside the repository. The builder checks archive hashes before selecting files. Observe each dataset's terms and keep photos, disk images and keys private.

```bash
mkdir -p ../sources35
curl -fL https://www.robots.ox.ac.uk/~vgg/data/pets/data/images.tar.gz -o ../sources35/pets.tgz
curl -fL https://s3.amazonaws.com/fast-ai-imageclas/imagenette2-320.tgz -o ../sources35/imagenette.tgz
curl -fL 'https://data.caltech.edu/records/mzrjq-6wc02/files/caltech-101.zip?download=1' -o ../sources35/caltech.zip
make
python -m pytest -q
python -m benchmark.robust ../sources35 ../b35
for split in pets imagenette caltech; do
  python -m benchmark.robust_run ../b35 "../after-$split" "$split" --jobs 4
  python -m benchmark.robust_score ../b35 "../after-$split" "$split" > "../after-$split.json"
done
```

For a paired comparison, use a separate checkout of the Phase 3 reference, copy in the frozen benchmark modules, rebuild its decoder and run the same loop with fresh output paths. Use the same input directory for both versions. NTFS metadata and allocation can vary between rebuilds. The committed hashes identify the original run, while the scorer checks the local seal for each replay.
