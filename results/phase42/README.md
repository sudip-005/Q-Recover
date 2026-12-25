# Phase 4.2 | False recovery checks

The [updated reader](../../phase4/reader.py) withheld both incorrect complete JPEGs from the Phase 4.1 overfitting audit. Each became a 4,096-byte partial whose bytes matched the start of the original. The missing bytes remain unknown.

## What went wrong

| Failure in the sector overwrite test | Why the old check passed | New decision in report.json |
|---|---|---|
| Pet photo, 509 changed bytes inside APP1 | Image length and decoded pixels were identical. The overwrite broke the XML in the standard XMP packet. | `invalid_xmp` with the packet offset. Reject the entire export if the packet starts in the first cluster. |
| Imagenette photo, fragments from two other photos | A shorter, decodable JPEG passed the search. Another unresolved header had a stronger link to one of its fragments. | `competing_header` with the other header and contested disk offset. Withhold the disputed reconstruction. |

The [checks](../../phase4/acceptance.py) run before writing files. The metadata check reads only standard XMP packets inside JPEG APP1 segments and disallows document type declarations. It leaves EXIF and extended XMP alone. The conflict check compares physical clusters across candidate boundaries. A competing continuation must pass prefix decoding, score at least as strongly as the selected link and clear the existing log margin of two against all alternatives combined, including stopping. A newly unresolved header can trigger another check. The model weights, candidate generation and search budget are unchanged. The standalone Phase 3.5 baseline is unchanged.

## Paired results

| Test | Volumes | Exact intact files before → after | Damaged files marked complete before → after | Correct files lost |
|---|---:|---:|---:|---:|
| Audit replay, familiar photos | 120 | 946 → 946 of 960 | 1 → 0 of 240 | 0 |
| Audit replay, previously unseen photos | 120 | 951 → 951 of 960 | 1 → 0 of 240 | 0 |
| Fresh comparison | 80 | 621 → 620 of 640 | 0 → 0 of 160 | 1 |

The audit is a regression test. Both failures were investigated during development and reproduced with the old reader. Candidate fingerprints matched the archived results on all 240 volumes. The revised reader returned 1,897 exact files, 502 correct prefixes and one non-export. All 23 misses on intact targets were the same before and after.

The fresh run used 160 additional photos from the same two collections, each under five layouts. The [reader and protocol](https://github.com/sudip-005/Q-Recover/commit/a9d62ce996127a24cf55eccf439c3ab89d9a6fcc) were frozen before comparison. The source hashes, candidate graphs and score arrays matched between revisions on all 80 volumes. Both revisions avoided false complete claims, so this trial cannot establish a lower error rate on new data.

**Cost of the conflict check.** One correct four-run Imagenette reconstruction became a partial on the variable layout. A competing header scored 0.956 for a continuation that the correct predecessor scored 0.950. The reader withheld the file, reducing exact recovery from 97.03% to 96.88% on intact targets. We kept the frozen rule. All 180 fresh partials matched the start of their original files. No other fresh export decision changed.

See [counts by layout](comparison.csv). Each row counts target instances, with repeated photos across layouts. Lost and gained counts compare intact files by header within each paired volume. The [offline scorer](../../phase4/evaluate.py) checks exported bytes against independent originals and verifies source extents, allocation and overlap.

## Limits

A complete JPEG is still provisional. Well-formed but altered metadata and convincing splices without a strong competing header can escape these checks. An extra check of 1,415 intact source files flagged none, but only seven contained standard XMP. The data covers controlled NTFS workloads and two photo collections. The 20-photo reserve and Phase 7 partition remain unused. Future confirmation needs fresh data.

## Reproduce

Use the [Phase 4.1 Linux setup and private input paths](../phase41/REPRODUCE.md#reproduce-the-study). Run from the repository root with new sibling directories. The archived Phase 4.1 audit supplied the original per-volume results. The commands below also regenerate that side of the comparison. The [frozen protocol](PROTOCOL.md) and [manifest digests](seal.json) identify the fresh run. A newly formatted NTFS volume can differ in filesystem metadata, so score both revisions on the same build.

```bash
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -m pytest -q
mkdir ../reader41
git archive 5eeb9a7d567159a5fd13fc7801aa0dccba27089b phase4 | tar -x -C ../reader41
for cohort in audit fresh
do
    python -m phase4.acceptance_eval build "$cohort" ../sources35 ../pilot "../inputs-$cohort" ../b35 ../a ../b ../c ../release ../data4
    python -m phase4.acceptance_eval score "../inputs-$cohort" "../old-$cohort" --reader ../reader41
    python -m phase4.acceptance_eval score "../inputs-$cohort" "../new-$cohort"
done
python -m phase4.acceptance_report ../old-audit/results.json ../new-audit/results.json ../old-fresh/results.json ../new-fresh/results.json > ../comparison.csv
diff -u results/phase42/comparison.csv ../comparison.csv
```

[Regression tests](../../test_acceptance.py) use generated examples without audit identifiers. Keep raw photos, volume images, answer keys and per-file outputs private.
