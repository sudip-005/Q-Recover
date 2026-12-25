# Phase 5.1 | Recovery and calibration readiness

**Ready to begin Phase 6 development with the fixed-call beam reader.** The default is width four, 512 evaluations per header and the original Phase 4.1 GNN checkpoints. No weights were retrained. This is a controlled JPEG experiment. An accepted file is still provisional until independently verified.

| Evaluation | Distinct photos | Volumes | Exact / intact | Exact / all | Damaged called complete | Impure partials |
|---|---:|---:|---:|---:|---:|---:|
| Phase 5 replay | 240 | 144 | 940/962 (97.71%) | 940/1,440 (65.28%) | 0/478 | 0/378 |
| Independent confirmation | 80 | 48 | 307/322 (95.34%) | 307/480 (63.96%) | 0/158 | 0/133 |

The **independent confirmation** is the more relevant estimate for new photographs. It used eight new groups on the same six layouts with the same two collections. Each photo appears six times, so the 480 instances are correlated. No false complete claims occurred on this test. This leaves substantial uncertainty about rare errors, new cameras and other workloads.

[Results by workload](default.csv) · [Paired changes for all 23 configurations](replay.csv) · [Frozen protocol](PROTOCOL.md) · [Confirmation manifest digests](confirmation.json)

## Findings and fixes

- **False ambiguity.** Two paths that split the same contiguous disk bytes at different boundaries counted as competing reconstructions. The reader now merges adjacent physical ranges before comparing paths and calculating the runner-up margin. Four previous misses became exact on replay. All 936 previous exact recoveries were preserved.
- **Unverified solver choices.** Other methods had used another photo’s fragment, unrelated gap data or the wrong order of runs. The Phase 5 command now checks candidate source ranges, order and byte length against the fixed-call beam decision before writing a complete file. An interrupted fixed-call search cannot certify its own winner. Metadata and ownership vetoes still apply. A rejected claim can expose another competing header.
- **Cost of confirmation.** The other configurations now depend on the beam check. They can lose correct files when beam cannot confirm them. The Phase 4.2 comparison arm went from 941 to 938 exact files and from one wrong complete to zero. Its original standalone command remains historical. Use the [original frozen comparison](../phase5/README.md) for independent solver rankings. Do not count guarded arms as independent evidence of safety. Additional verification time is included in each applicable reader total.
- **Benchmark integrity.** The reader checks the actual model bytes before loading. The scorer checks the declared search budget against protocol constants and rejects incomplete or duplicate decision logs, duplicate targets, unexpected file types and invalid rejection records. The public interval checker now checks error counts against the group totals. Cohort checks reject incomplete schedules and duplicate photos or volumes.
- **Fixture creation.** One NTFS volume failed to allocate the last file. The generator retries only the affected allocation workload using a deterministic layout seed, up to twice. The Pets group starting at index 30 needed one retry. No photos were replaced and the manifest was sealed before inference.

We replayed the stored Phase 5 records against the revised reader on identical graph and score fingerprints. There were zero wrong complete files and zero incorrect partial prefixes across the 23 configurations. The older two failures were returned as verified 4 KiB partials in all 23 configurations. The [frozen revision](https://github.com/sudip-005/Q-Recover/tree/1439f6f44ee5f37615d20d2f65f24b08e537bc1c) was followed by a correction to the confirmation manifest path and more specific rejection messages. The final reader was checked again on all five historical problem volumes. No acceptance thresholds were tuned on the new photos.

## Phase 6 boundary

1. Use `python -m phase5.reader sample.img artifacts/checked --method beam --regime calls` after the [Linux build](../../PHASE5.md#read-one-image). Feed the parsed report to [phase5.evidence.candidates](../../phase5/evidence.py). It yields a header for offline matching and separate numeric evidence. Keep identifiers, labels, offsets and decisions out of training features. A missing runner-up has a null margin, not infinite confidence.
2. Rebuild exclusions with [phase5.fixtures.history](../../phase5/fixtures.py) using its default arguments for both earlier evaluations. This covers 1,735 previously used photos. Use disjoint new groups for fitting, threshold selection and final confirmation. Keep all variants of a photo in one group. Leave the 20-photo reserve and 45-photo Phase 7 partition untouched.
3. Collect independently labelled successes **and failures** under the same policy before fitting a confidence model. These two evaluations contain no wrong accepted files and cannot by themselves train or validate error probabilities. Do not treat a partial or an alternative solver’s output as an accepted beam failure. Do not let calibration override hard vetoes.

## Reproduce

Use the [Phase 5 environment and input directories](../../PHASE5.md#reproduce-the-comparisons). For a replication, run the old and revised reader on the same generated Phase 5 images. Use the [pre-audit revision](https://github.com/sudip-005/Q-Recover/tree/3e66530ea71b137b10ec577af919c8d24fa84c6b) to obtain the original private per-volume records in `../fresh5`. Keep that folder unchanged. Run from the current checkout with fresh output directories.

```bash
python -m pytest -q
python -m phase5.recheck
python -m phase5.evaluate ../replay51 --fresh ../input5 --seal ../input5/seal.json --jobs 6
python -m phase5.fixtures ../sources35 ../pilot ../input51 ../b35 ../a ../b ../c ../release ../data4 --confirmation
python -m phase5.evaluate ../confirm51 --confirmation ../input51 --seal ../input51/seal.json --jobs 3
python -m phase5.audit ../fresh5 ../replay51 ../confirm51 ../input51 ../audit51 --replica
```

Omit the seal overrides and replica flag for the original sealed images. A new filesystem build can change the volume digests. Keep raw reports and originals private.
