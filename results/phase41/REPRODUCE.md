# Running Phase 4.1

The current branch includes the [Phase 4.2 acceptance checks](../phase42/README.md). For the historical Phase 4.1 results, use [the original revision](https://github.com/sudip-005/Q-Recover/tree/5eeb9a7d567159a5fd13fc7801aa0dccba27089b).

## Read a controlled volume

Use the [Phase 3 Linux setup](../../PHASE3.md#run-the-baseline) through `make`, then install NumPy. Use only an authorized, unmounted NTFS volume image starting at byte zero. Run from the repository root. Each output directory must be new.

```bash
python -m pip install numpy==2.3.5
python -m phase4.prefix_reader sample.img artifacts/prefix --method prefix
```

For comparison, use `--method local` for the edge-local network, `--method rule` for a decoder heuristic or `--method gnn` for the original model. The original GNN's fastest standalone path remains `python -m phase4.reader sample.img artifacts/original --method gnn`. The comparison reader computes the augmented graph even when reporting original scores.

The reader expects small controlled images up to 256 MiB with 4 KiB clusters and cluster-aligned, baseline single-scan JPEGs. The graph limit is 256 runs. Search allows up to eight runs and 4 MiB per file. A complete export is a hypothesis until independently verified. Partial exports are one cluster. In each output folder, `report.json` contains the source hash and extents and `actions.npz` contains the action lists, evidence and scores. Keep these files private.

## Reproduce the study

Use the [Phase 4 training environment](../../PHASE4.md#reproduce-development-and-scoring), including Python 3.12, the C decoder, CPU PyTorch and Bubblewrap. Run `python -m pytest -q`. The private evidence archive has a `graphs41` folder containing both development splits. With it, skip data generation and run the training command below directly. Full file-level verification needs controlled source images.

For a rebuild, prepare the same sibling paths as the Phase 4 experiment, including `pilot`, `b35`, the four chronological follow-up cohorts, source archives and `data4`. The last contains the previously evaluated test group and the scatter development layouts. Allow about 4 GiB just for the new volume inputs. Use new paths for generated data. Store them outside the checkout and outside Python runtime directories.

```bash
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -m phase4.holdout ../sources35 ../pilot ../b35 ../hold41 --exclude ../a ../b ../c ../release ../data4
python -m phase4.data ../pilot ../b35 ../data4 ../graphs41 --augment ../a ../b ../c ../release --context
python -m phase4.prefix_train ../graphs41 ../weights41
mkdir -p ../replica41/models
cp ../weights41/*.npz ../replica41/models/
cp ../weights41/training.json ../hold41/seal.json ../replica41/
python -m phase4.prefix_eval ../replica41/models ../val41 --validation ../pilot ../b35 ../data4
python -m phase4.prefix_freeze ../graphs41 ../val41 ../replica41
python -m phase4.prefix_eval ../replica41/models ../test41 --holdout ../hold41
python -m phase4.prefix_eval ../replica41/models ../transfer41 --transfer ../b35
python -m phase4.prefix_report ../graphs41 ../val41 ../hold41 ../test41 ../transfer41 ../replica41
```

The holdout check requires the local seal, private manifests and both sets of checkpoint hashes to agree. New NTFS metadata or allocation can change volume and graph hashes. Retain a separate replica manifest. A replay of these photos cannot serve as the next independent test.

## Reading the evidence

1. The publisher's [lock](lock.json) identifies the two graph indexes, selected checkpoints and schema. The [seal](seal.json) identifies the private evaluation manifests. The [protocol](PROTOCOL.md) was committed before the comparison.
2. The [context builder](../../phase4/context.py) extends compatible, non-overlapping runs from headers. It records whether each edge was checked, stayed open or reached an ending, the seam statistics and the number of valid paths. The next transition only sends evidence to earlier links on the same prefix. A missing probe is distinct from a failed probe.
3. The [training code](../../phase4/prefix_train.py) uses a feed-forward edge model with 24 hidden units. Its graph variant sends learned messages from downstream transitions and pools them by maximum. Both models use the same labels and loss. Each [training history](training.json) contains training and validation losses followed by per-seed validation counts.
4. The [portable predictor](../../phase4/prefix_score.py) uses numeric arrays without pickle. The [reader](../../phase4/prefix_reader.py) passes each set of scores to the same search. It copies the decoder cache independently for each new method. The key is the full ordered sequence of run identities. Only physical source bytes can be exported.
5. The [offline scorer](../../phase4/prefix_eval.py) checks output provenance, allocation, overlaps, original bytes and candidate identity. The [analysis](../../phase4/prefix_report.py) derives group intervals from the results. Time is accumulated across concurrent workers. Each reader is charged for its own feature preparation, inference and search. Diagnostic serialization, startup and offline scoring are excluded. Memory is a shared process high-water mark.
