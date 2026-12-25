# Phase 5 | Which search finds the original JPEG?

**Phase 5.1 update.** Use [the audited reader and Phase 6 handoff](results/phase51/README.md). Fixed-call beam checks every alternative solver’s complete exports. The extra confirmation pass is outside the solver budget and is charged to total time. The comparison below describes the original experiment.

The [results](results/phase5/README.md) compare five search methods with the same graph, neural scores, block constraints and export checks. The [frozen protocol](results/phase5/PROTOCOL.md) defines the budgets, acceptance rules and decision criteria. The quantum-inspired algorithm runs on a classical CPU.

## Read one image

Use the [Linux setup](PHASE3.md#run-the-baseline) through `make` and Python 3.12. Use a new directory for each run. Only work on a controlled, authorized, unmounted NTFS volume image that begins at offset zero.

```bash
python -m pip install numpy==2.3.5
python -m phase5.reader sample.img artifacts/beam --method beam --regime calls
python -m phase5.reader sample.img artifacts/qiea --method qiea --regime calls --seed 42
```

For a time-limited search, use `--regime time`. The defaults allow 512 scored prefixes or 75 ms per header, shared across both passes. Custom limits use `--calls` and `--ms`. The graph construction, GNN inference and export are outside these search limits. A single advancing decoder operation can run past a deadline. The alternatives are `greedy`, `anneal` and `genetic`. Use `--method all` for the 23 paired configurations, including the Phase 4.2 reference. This writes a separate set of outputs for each configuration.

The reader supports cluster-aligned, baseline single-scan JPEGs on small NTFS volumes with 4 KiB clusters. It limits inputs to 256 MiB, the graph to 256 runs and each file to eight runs and 4 MiB. Keep output on a separate device. There is no write-back to the source.

- `report.json` records the input digest, decisions, byte extents and search effort. Search scores are relative objectives. They are **not calibrated probabilities of correct recovery**.
- `actions.npz` contains the graph and frozen scores. All comparison arms use the same underlying arrays. Batch mode needs a filesystem with hard links.
- Complete exports still require independent verification. A partial only preserves the first 4 KiB. A rejected header produces no file. The [shared acceptance checks](phase4/acceptance.py) handle malformed standard XMP and competing claims on physical clusters. Missing bytes are never synthesized.

## Search design

Each state retains the ordered prefix of runs. Appending a candidate checks the physical blocks, the size limit and JPEG decoder state. A stop action on an unfinished prefix can end the search for that branch. Only a decoder-verified ending can enter the list of complete candidates. The [reader](phase5/reader.py) combines link scores, the final stop score and visual seam costs. It collapses physically equivalent candidates and withholds results if the two leading distinct reconstructions fall inside the existing ambiguity margin.

| Search | How it selects a path |
|---|---|
| Greedy | Follow the highest-scoring open successor until completion or a dead end. |
| Beam | Retain up to four live prefixes per depth. |
| Simulated annealing | Flip a single priority bit and sometimes accept a worse path as the temperature falls from 0.5 to 0.005. |
| Genetic | Keep the four strongest parents, use uniform crossover, then flip one bit. |
| Quantum-inspired evolutionary algorithm (QIEA) | Sample a bit from each real amplitude pair with probability β². Rotate each pair toward the best observed word by π/32, limiting the angle to preserve exploration. |

In the [search implementation](phase5/search.py), the three randomized methods use an eight-bit priority per depth. The byte modulo the number of feasible children chooses a rank. They start with a greedy priority word and try up to 96 decodes per pass. Each expanded prefix is memoized within that pass. Every solver retains eligible terminals encountered during expansion. Incomplete paths receive lower fitness than completed ones. No learned parameter is updated between headers, volumes or datasets.

## Reproduce the comparisons

For the original independent solver comparison, use [the pre-audit revision](https://github.com/sudip-005/Q-Recover/tree/3e66530ea71b137b10ec577af919c8d24fa84c6b). For the lightweight oracle check, run the first two commands after the Linux setup above. Full evaluation also needs Bubblewrap, the [six development directories and archives](results/phase41/REPRODUCE.md#reproduce-the-study) and the Phase 4.1 training index. It uses the released weights directly. The private graph archive contains the index under `graphs41/train`. Store private data outside the source tree and Python runtime directories.

```bash
python -m pytest -q
python -m phase5.tiny > ../tiny.csv
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m phase5.evaluate ../dev5 --validation ../pilot ../b35 ../data4 --jobs 5
python -m phase5.fixtures ../sources35 ../pilot ../input5 ../b35 ../a ../b ../c ../release ../data4
python -m phase5.evaluate ../fresh5 --fresh ../input5 --seal ../input5/seal.json --jobs 6
python -m phase5.familiar ../graphs41/train/index.json ../known5 ../b35 ../a ../b ../c ../release --jobs 2
python -m phase5.report ../dev5 ../fresh5 ../known5 ../summary5
```

The published comparison used the committed [manifest digests](results/phase5/seal.json), the default when `--seal` is omitted. Rebuilding a filesystem introduces new metadata. A self-generated seal identifies a **replication**, not the original sealed volumes. Save it before running the reader. Repeated timing measurements can differ. Each benchmark process reads one image at a time in a sandbox. A separate process verifies the reported extents against the source, rejects reused or allocated blocks and checks original bytes, then discards temporary exports. Retain the private per-volume records for diagnosis.

To repeat the two targeted regressions, first reconstruct the [Phase 4.2 audit inputs](results/phase42/README.md#reproduce). Run the following from the repository root.

```bash
python -m benchmark.phase5_regression ../regression5 --audit ../inputs-audit
```

The supplementary photo check selects 12 groups per source from 19 eligible training groups, verifies membership against the frozen training index and uses the same layout seeds as the new photos. File lengths and actual allocations can vary. It compares the fixed-call beam reader and first-choice ranking. This comparison is exploratory and cannot establish generalization to new devices, image formats or cameras.
