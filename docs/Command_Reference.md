# Q-Recover command reference

Captured from the Python 3.12 development environment at the documented revision. The 82 argument parsers supply 89 help views including subcommands. Static help does not run the experiment.

Run the first line of a block from the repository root to display the help on your machine. The shorter program name inside usage is how Python formats its own help. Brackets indicate optional arguments. Uppercase words and positional names are placeholders. Replace them with actual values. The worked examples and input requirements are in the manual.

The list includes research utilities that require separate restricted records, source archives or sealed input folders. Use fresh output paths. Reporting modules and historical reruns do not create a new independent evaluation.

## Phase 1 · Known-file extraction

### [recover.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/recover.py)

Resolves a known NTFS path, reads bounded images, checks the JPEG and writes a new export. Later readers reuse its image and marker validation routines.

```text
python recover.py --help

usage: recover.py [-h] image ntfs_path output

Extract a known, intact JPEG from a controlled NTFS volume image.

positional arguments:
  image
  ntfs_path
  output

options:
  -h, --help  show this help message and exit
```

## Phase 2 · The deletion benchmark

### [benchmark/__main__.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/__main__.py)

Entry point for python -m benchmark. Dispatches the archive build and trusted manifest replay commands.

```text
python -m benchmark --help

usage: __main__.py [-h] {build,replay} ...

Q-Recover Phase 2 benchmark

positional arguments:
  {build,replay}

options:
  -h, --help      show this help message and exit
```

```text
python -m benchmark build --help

usage: __main__.py build [-h] [--seed SEED] archive root

positional arguments:
  archive
  root

options:
  -h, --help   show this help message and exit
  --seed SEED
```

```text
python -m benchmark replay --help

usage: __main__.py replay [-h] root

positional arguments:
  root

options:
  -h, --help  show this help message and exit
```

## Phase 3 · Blind JPEG carving

### [baseline/__main__.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/baseline/__main__.py)

Binds the volume and destination arguments to the baseline carver. Launch it through python -m baseline.

```text
python -m baseline --help

usage: __main__.py [-h] image output

Carve a controlled NTFS volume read-only

positional arguments:
  image
  output

options:
  -h, --help  show this help message and exit
```

### [benchmark/compare.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/compare.py)

Launches isolated baseline and PhotoRec runs against the same input. Preserves the exact PhotoRec scan configuration.

```text
python -m benchmark.compare --help

usage: compare.py [-h] [--split {train,validation}] [--jobs {1,2,3,4,5,6,7,8}]
                  pilot output

Run blind engines before inspecting the evaluator manifest.

positional arguments:
  pilot
  output

options:
  -h, --help            show this help message and exit
  --split {train,validation}
  --jobs {1,2,3,4,5,6,7,8}
```

### [benchmark/score.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/score.py)

Checks the exported bytes and their declared source runs, interprets PhotoRec output and grades against the private reference.

```text
python -m benchmark.score --help

usage: score.py [-h] [--split {train,validation}] pilot output

Post-run scoring. This module alone needs both answers and exported bytes.

positional arguments:
  pilot
  output

options:
  -h, --help            show this help message and exit
  --split {train,validation}
```

### [benchmark/stress.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/stress.py)

Creates uneven and shuffled fragment cases using the first three training groups. These cases remain development examples.

```text
python -m benchmark.stress --help

usage: stress.py [-h] pilot output

Build additional uneven, shuffled volumes using only the first three training groups.

positional arguments:
  pilot
  output

options:
  -h, --help  show this help message and exit
```

## Phase 3.5 · Robustness and generalization

### [benchmark/robust.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/robust.py)

Checks source archives, prepares distinct photo cohorts and constructs sealed robustness volumes with private ground truth.

```text
python -m benchmark.robust --help

usage: robust.py [-h] archives output

Reproducible Phase 3.5 volumes. Originals and answer keys stay private.

positional arguments:
  archives
  output

options:
  -h, --help  show this help message and exit
```

### [benchmark/robust_run.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/robust_run.py)

Feeds a single split to isolated readers, one volume per process. Use --jobs to limit parallelism.

```text
python -m benchmark.robust_run --help

usage: robust_run.py [-h] [--jobs {1,2,3,4,5,6,7,8}] root output {pets,imagenette,caltech}

Scan each volume of one split in its own isolated reader process.

positional arguments:
  root
  output
  {pets,imagenette,caltech}

options:
  -h, --help            show this help message and exit
  --jobs {1,2,3,4,5,6,7,8}
```

### [benchmark/robust_score.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/robust_score.py)

Checks exports against the secret target map, tracks damaged targets and counts correct, wrong, partial and absent outcomes.

```text
python -m benchmark.robust_score --help

usage: robust_score.py [-h] root output {pets,imagenette,caltech}

Score blind Phase 3.5 exports against private, per-target ground truth.

positional arguments:
  root
  output
  {pets,imagenette,caltech}

options:
  -h, --help            show this help message and exit
```

### [benchmark/followup.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/followup.py)

Builds fresh Pet and Imagenette cohorts, applying exclusions from earlier rounds for the later boundary and conflict checks.

```text
python -m benchmark.followup --help

usage: followup.py [-h] [--exclude EXCLUDE] archives previous output

New photos from two known sources for a frozen Phase 3.5 follow-up.

positional arguments:
  archives
  previous
  output

options:
  -h, --help         show this help message and exit
  --exclude EXCLUDE  Previous follow-up root. Repeat once per earlier cohort in order.
```

## Phase 4 · Graph ranking and false recoveries

### [phase4/data.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/data.py)

Builds labelled training examples from private cluster maps after blind graph construction. The reader must never receive these labels.

```text
python -m phase4.data --help

usage: data.py [-h] [--augment AUGMENT [AUGMENT ...]] [--context] pilot previous fresh out

Offline supervision. Only this process has the private cluster maps.

positional arguments:
  pilot
  previous
  fresh
  out

options:
  -h, --help            show this help message and exit
  --augment AUGMENT [AUGMENT ...]
  --context
```

### [phase4/fixtures.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/fixtures.py)

Builds the harder scatter development layouts and distinct original Phase 4 evaluation fixtures with exclusions.

```text
python -m phase4.fixtures --help

usage: fixtures.py [-h] --exclude EXCLUDE [EXCLUDE ...] archives pilot previous output

Create harder development volumes and a distinct, previously unused evaluation.

positional arguments:
  archives
  pilot
  previous
  output

options:
  -h, --help            show this help message and exit
  --exclude EXCLUDE [EXCLUDE ...]
```

### [phase4/train.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/train.py)

Trains the original action rankers from grouped examples, including the neural and simpler comparison models.

```text
python -m phase4.train --help

usage: train.py [-h] graphs out

Fit grouped action rankers using development graphs only.

positional arguments:
  graphs
  out

options:
  -h, --help  show this help message and exit
```

### [phase4/reader.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/reader.py)

Runs the original graph inference and search against a small volume. Applies later final checks when exporting candidates.

```text
python -m phase4.reader --help

usage: reader.py [-h] --method {layout,content,boost,mlp,gnn,baseline} [--models MODELS]
                 image out

Blind inference for small controlled NTFS fixtures. No answer keys.

positional arguments:
  image
  out

options:
  -h, --help            show this help message and exit
  --method {layout,content,boost,mlp,gnn,baseline}
  --models MODELS
```

### [phase4/freeze.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/freeze.py)

Compares development trials using validation evidence and records the selected parameters and hashes before final scoring.

```text
python -m phase4.freeze --help

usage: freeze.py [-h] --initial GRAPHS WEIGHTS EVAL --expanded GRAPHS WEIGHTS EVAL
                 seal out

Select the two development trials on validation, then pin the comparison.

positional arguments:
  seal
  out

options:
  -h, --help            show this help message and exit
  --initial GRAPHS WEIGHTS EVAL
  --expanded GRAPHS WEIGHTS EVAL
```

### [phase4/evaluate.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/evaluate.py)

Pairs reader arms on the same volumes, isolates them from labels and passes exported decisions to offline evaluation.

```text
python -m phase4.evaluate --help

usage: evaluate.py [-h] --split {validation,fresh} [--jobs JOBS] [--score-only]
                   pilot previous fresh models out

Pair isolated readers on identical images and score their outputs offline.

positional arguments:
  pilot
  previous
  fresh
  models
  out

options:
  -h, --help            show this help message and exit
  --split {validation,fresh}
  --jobs JOBS
  --score-only
```

### [phase4/report.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/report.py)

Turns saved scores into the first Phase 4 tables. It does not perform another training or inference pass.

```text
python -m phase4.report --help

usage: report.py [-h] pilot previous fresh graphs initial expanded evaluation out

Offline tables for previously scored images. Does not rerun inference.

positional arguments:
  pilot
  previous
  fresh
  graphs
  initial
  expanded
  evaluation
  out

options:
  -h, --help  show this help message and exit
```

### [phase4/holdout.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/holdout.py)

Defines the fresh prefix-ranking comparison cohort and seals exclusions so later model choices cannot silently change the sample.

```text
python -m phase4.holdout --help

usage: holdout.py [-h] --exclude EXCLUDE EXCLUDE EXCLUDE EXCLUDE EXCLUDE
                  sources pilot previous out

Construct and seal a new photo cohort for the prefix experiment.

positional arguments:
  sources
  pilot
  previous
  out

options:
  -h, --help            show this help message and exit
  --exclude EXCLUDE EXCLUDE EXCLUDE EXCLUDE EXCLUDE
```

### [phase4/prefix_train.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/prefix_train.py)

Fits matching local and directed prefix rankers under the same training schedule, split and seeds.

```text
python -m phase4.prefix_train --help

usage: prefix_train.py [-h] root out

Matched split, successor loss, optimizer and seeds for both prefix rankers.

positional arguments:
  root
  out

options:
  -h, --help  show this help message and exit
```

### [phase4/prefix_reader.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/prefix_reader.py)

Runs the revised prefix model or matched alternatives to generate candidate files, action arrays and a report.

```text
python -m phase4.prefix_reader --help

usage: prefix_reader.py [-h] [--models MODELS] [--reference REFERENCE]
                        [--method {gnn,rule,local,prefix,all}]
                        image out

Read a small controlled NTFS image using the prefix graph or matched controls.

positional arguments:
  image
  out

options:
  -h, --help            show this help message and exit
  --models MODELS
  --reference REFERENCE
  --method {gnn,rule,local,prefix,all}
```

### [phase4/prefix_freeze.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/prefix_freeze.py)

Pins the inputs, weights and validation evidence for the prefix comparison before opening the new cohort.

```text
python -m phase4.prefix_freeze --help

usage: prefix_freeze.py [-h] graphs validation folder

Record all training and evaluation inputs before testing the new cohort.

positional arguments:
  graphs
  validation
  folder

options:
  -h, --help  show this help message and exit
```

### [phase4/prefix_eval.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/prefix_eval.py)

Runs paired prefix readers on shared blind graphs for validation, new photos and transfer workloads.

```text
python -m phase4.prefix_eval --help

usage: prefix_eval.py [-h]
                      (--validation PILOT PREVIOUS DATA4 | --holdout HOLDOUT | --transfer TRANSFER)
                      [--score-only] [--jobs JOBS]
                      models out

Paired evaluation in read-only sandboxes using shared blind graphs.

positional arguments:
  models
  out

options:
  -h, --help            show this help message and exit
  --validation PILOT PREVIOUS DATA4
  --holdout HOLDOUT
  --transfer TRANSFER
  --score-only
  --jobs JOBS
```

### [phase4/prefix_report.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/prefix_report.py)

Recomputes grouped rank and file-level comparisons, including paired uncertainty, from saved evaluation output.

```text
python -m phase4.prefix_report --help

usage: prefix_report.py [-h] graphs validation holdout test transfer out

Recompute group-level comparisons from saved scores, without fitting.

positional arguments:
  graphs
  validation
  holdout
  test
  transfer
  out

options:
  -h, --help  show this help message and exit
```

### [phase4/acceptance_eval.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/acceptance_eval.py)

Builds or scores the Phase 4.2 replay and fresh cohort to measure the effect of the extra safeguards.

```text
python -m phase4.acceptance_eval --help

usage: acceptance_eval.py [-h] {build,score} ...

Rebuild the Phase 4.2 replay and fresh volumes or score a sealed cohort.

positional arguments:
  {build,score}

options:
  -h, --help     show this help message and exit
```

```text
python -m phase4.acceptance_eval build --help

usage: acceptance_eval.py build [-h]
                                {audit,fresh} archives pilot out roots roots
                                roots roots roots roots

positional arguments:
  {audit,fresh}
  archives
  pilot
  out
  roots          b35, four follow-ups in order, data4

options:
  -h, --help     show this help message and exit
```

```text
python -m phase4.acceptance_eval score --help

usage: acceptance_eval.py score [-h] [--reader READER] [--jobs JOBS] root out

positional arguments:
  root
  out

options:
  -h, --help       show this help message and exit
  --reader READER
  --jobs JOBS
```

### [phase4/acceptance_report.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/acceptance_report.py)

Constructs the paired before-and-after table for the safeguards, including correct files lost as well as prevented errors.

```text
python -m phase4.acceptance_report --help

usage: acceptance_report.py [-h] audit_before audit_after fresh_before fresh_after

Produce the paired Phase 4.2 table from offline scorer results.

positional arguments:
  audit_before
  audit_after
  fresh_before
  fresh_after

options:
  -h, --help    show this help message and exit
```

## Phase 5 · Search and solver comparison

### [phase5/reader.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase5/reader.py)

Loads pinned graph checkpoints, executes selected solvers and verifies ranges before export. Current alternatives also face beam confirmation.

```text
python -m phase5.reader --help

usage: reader.py [-h] [--models MODELS] [--method {greedy,beam,anneal,genetic,qiea,all}]
                 [--regime {calls,time}] [--seed SEED] [--calls CALLS] [--ms MS]
                 image out

Blind search and recovery. Never accepts original photos or answer keys.

positional arguments:
  image
  out

options:
  -h, --help            show this help message and exit
  --models MODELS
  --method {greedy,beam,anneal,genetic,qiea,all}
  --regime {calls,time}
  --seed SEED
  --calls CALLS
  --ms MS
```

### [phase5/fixtures.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase5/fixtures.py)

Builds a fresh photo cohort with earlier uses excluded. Also supplies history reconstruction to later evaluation builders.

```text
python -m phase5.fixtures --help

usage: fixtures.py [-h] [--confirmation]
                   archives pilot out roots roots roots roots roots roots

Create a disjoint evaluation without reading the Phase 7 or Caltech reserves.

positional arguments:
  archives
  pilot
  out
  roots

options:
  -h, --help      show this help message and exit
  --confirmation
```

### [phase5/evaluate.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase5/evaluate.py)

Schedules isolated reader runs and checks each output against original bytes with the scoring process.

```text
python -m phase5.evaluate --help

usage: evaluate.py [-h]
                   (--validation PILOT B35 DATA4 | --fresh FRESH | --confirmation CONFIRMATION)
                   [--seal SEAL] [--jobs JOBS]
                   out

Isolate one volume at a time, then verify every export against private originals.

positional arguments:
  out

options:
  -h, --help            show this help message and exit
  --validation PILOT B35 DATA4
  --fresh FRESH
  --confirmation CONFIRMATION
  --seal SEAL
  --jobs JOBS
```

### [phase5/familiar.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase5/familiar.py)

Applies new layouts to known training groups as a memorization check. Compare against fresh groups under matching conditions.

```text
python -m phase5.familiar --help

usage: familiar.py [-h] [--jobs JOBS] index output roots roots roots roots roots

Extra photo memorization check on new layouts of known training groups.

positional arguments:
  index
  output
  roots

options:
  -h, --help   show this help message and exit
  --jobs JOBS
```

### [phase5/report.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase5/report.py)

Groups paired solver outcomes across layouts and seeds. Produces the comparison tables without treating repeats as new photos.

```text
python -m phase5.report --help

usage: report.py [-h] validation fresh known out

Summarize paired runs without treating repeated layouts or seeds as photos.

positional arguments:
  validation
  fresh
  known
  out

options:
  -h, --help  show this help message and exit
```

### [phase5/recheck.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase5/recheck.py)

Validates paired intervals from published group totals. No private photographs or full image builds are needed.

```text
python -m phase5.recheck --help

usage: recheck.py [-h] [root]

Verify the published paired intervals from anonymous group counts only.

positional arguments:
  root

options:
  -h, --help  show this help message and exit
```

### [phase5/audit.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase5/audit.py)

Compares the original trial with guarded replay and the later confirmation cohort. Used to quantify changes after the search fixes.

```text
python -m phase5.audit --help

usage: audit.py [-h] [--replica] before replay fresh inputs out

Compare the frozen Phase 5 trial with the guarded replay and confirmation.

positional arguments:
  before
  replay
  fresh
  inputs
  out

options:
  -h, --help  show this help message and exit
  --replica   Verify locally regenerated volumes against their own manifest
```

### [benchmark/phase5_regression.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/phase5_regression.py)

Replays the two historical false completes and checks the behaviour of all Phase 5 export configurations.

```text
python -m benchmark.phase5_regression --help

usage: phase5_regression.py [-h] [--audit AUDIT] out

Replay the two historical false completes and check all Phase 5 outputs.

positional arguments:
  out

options:
  -h, --help     show this help message and exit
  --audit AUDIT
```

## Phase 6 · Review, verification and ranges

### [phase6/reader.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/reader.py)

Main review CLI. Coordinates beam output, reference options, deep review, source consistency checks, status assignment and export.

```text
python -m phase6.reader --help

usage: reader.py [-h] [--deep] [--legacy-warnings]
                 [--read-set SECOND THIRD | --compare-image COMPARE_IMAGE | --block-index BLOCK_INDEX | --known-sha256 KNOWN_SHA256]
                 image out

Review JPEG recovery from one controlled NTFS image, entirely offline.

positional arguments:
  image
  out

options:
  -h, --help            show this help message and exit
  --deep                Retry fragmented JPEG metadata and run additional integrity checks
  --legacy-warnings     Reproduce the pre-7.3 visual warning study
  --read-set SECOND THIRD
                        Use two further reads of a stationary volume with deep review
  --compare-image COMPARE_IMAGE
                        Separate acquisition of the same stationary volume
  --block-index BLOCK_INDEX
                        Trusted original block index generated by phase6.catalog
  --known-sha256 KNOWN_SHA256
                        Trusted list of original SHA-256 digests
```

### [phase6/demo.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/demo.py)

Creates synthetic split, wrong-join and missing-tail controls. Runs the reader in blind and trusted modes on the same fixture.

```text
python -m phase6.demo --help

usage: demo.py [-h] out

Build a disposable NTFS demonstration with known synthetic originals.

positional arguments:
  out

options:
  -h, --help  show this help message and exit
```

### [phase6/demo_blocks.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/demo_blocks.py)

Builds the Phase 6.1 exercise with a verified file, damaged region, unrelated join and prefix. Includes known originals.

```text
python -m phase6.demo_blocks --help

usage: demo_blocks.py [-h] out

Show whole, missing, corrupted and mismatched synthetic JPEGs on a disposable volume.

positional arguments:
  out

options:
  -h, --help  show this help message and exit
```

### [phase6/catalog.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/catalog.py)

Generates and validates trusted whole-file and 512-byte block digests. Locates eligible gaps and checks surviving ranges.

```text
python -m phase6.catalog --help

usage: catalog.py [-h] out originals [originals ...]

Build a trusted, pre-loss index. Only ranges matching the same file may survive.

positional arguments:
  out
  originals

options:
  -h, --help  show this help message and exit
```

### [phase6/fixtures.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/fixtures.py)

Builds disjoint fitting, validation and evaluation volumes. Protect its original-photo manifests from blind processes.

```text
python -m phase6.fixtures --help

usage: fixtures.py [-h] archives pilot out roots roots roots roots roots roots

Build disjoint Phase 6 cohorts. The reader has no access to these manifests.

positional arguments:
  archives
  pilot
  out
  roots

options:
  -h, --help  show this help message and exit
```

### [phase6/collect.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/collect.py)

Runs the fixed reader in isolation and assigns whole-file labels from known originals after recovery.

```text
python -m phase6.collect --help

usage: collect.py [-h] [--seal SEAL] [--jobs JOBS] {fit,validation,test} root out

Run the pinned reader in isolation, then label whole files using original bytes.

positional arguments:
  {fit,validation,test}
  root
  out

options:
  -h, --help            show this help message and exit
  --seal SEAL
  --jobs JOBS
```

### [phase6/train.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/train.py)

Fits on development groups and uses validation to select the estimator and decision threshold. Writes the locked model files.

```text
python -m phase6.train --help

usage: train.py [-h] [--seal SEAL] training validation out

Fit on disjoint groups, select a threshold on validation and write a locked model.

positional arguments:
  training
  validation
  out

options:
  -h, --help   show this help message and exit
  --seal SEAL
```

### [phase6/report.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/report.py)

Measures the fixed policy on evidence splits without further fitting. Reports coverage and candidate quality.

```text
python -m phase6.report --help

usage: report.py [-h] training validation test out

Report frozen policy performance without refitting or changing the threshold.

positional arguments:
  training
  validation
  test
  out

options:
  -h, --help  show this help message and exit
```

### [phase6/replicate.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/replicate.py)

Orchestrates a separate replication in new folders. Leaves the deployed study and its hashes unchanged.

```text
python -m phase6.replicate --help

usage: replicate.py [-h] [--jobs JOBS] root out

Run an independent replication. Never replace the deployed study or its seal.

positional arguments:
  root
  out

options:
  -h, --help   show this help message and exit
  --jobs JOBS
```

### [phase6/fixtures61.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/fixtures61.py)

Creates fresh paired clean and damaged volumes for the second-stage warning and localization study.

```text
python -m phase6.fixtures61 --help

usage: fixtures61.py [-h] archives pilot out roots roots roots roots roots roots

New paired trials for blind corruption screening. No reserve photo is needed.

positional arguments:
  archives
  pilot
  out
  roots

options:
  -h, --help  show this help message and exit
```

### [phase6/audit61.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/audit61.py)

Scores blind alerts before assessing trusted-index localization and retention on the same cases.

```text
python -m phase6.audit61 --help

usage: audit61.py [-h] [--jobs JOBS] [--seal SEAL] [--lock LOCK]
                  {validation,confirmation,replay} root out

Screen independent blind outputs before testing a separate trusted-index mode.

positional arguments:
  {validation,confirmation,replay}
  root
  out

options:
  -h, --help            show this help message and exit
  --jobs JOBS
  --seal SEAL
  --lock LOCK
```

### [phase6/check61.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/check61.py)

Checks original record digests and regenerates group-resampled uncertainty estimates for the 6.1 audit.

```text
python -m phase6.check61 --help

usage: check61.py [-h] root out

Check original record digests, reproduce the audit tables, bootstrap whole photo groups.

positional arguments:
  root
  out

options:
  -h, --help  show this help message and exit
```

### [phase6/regression61.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/regression61.py)

Replays integrated blind and indexed behaviour following the metadata safeguard. Compare to the frozen warning study.

```text
python -m phase6.regression61 --help

usage: regression61.py [-h] [--previous PREVIOUS] [--seal SEAL] [--jobs JOBS] root out

Replay the integrated reader in both modes after the metadata safeguard.

positional arguments:
  root
  out

options:
  -h, --help           show this help message and exit
  --previous PREVIOUS
  --seal SEAL
  --jobs JOBS
```

### [phase6/counter.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/counter.py)

Restores injected bits on copies of the controlled stress layout for a counterfactual comparison.

```text
python -m phase6.counter --help

usage: counter.py [-h] [--jobs JOBS] root test out

Repeat only the stress layout on copies with each injected bit restored.

positional arguments:
  root
  test
  out

options:
  -h, --help   show this help message and exit
  --jobs JOBS
```

### [phase6/shift.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/shift.py)

Detects persistent brightness steps across JPEG scan rows. Also supports calibration using intact pilot examples.

```text
python -m phase6.shift --help

usage: shift.py [-h] pilot

Detect a persistent DC step starting partway through a JPEG MCU row.

positional arguments:
  pilot

options:
  -h, --help  show this help message and exit
```

### [phase6/forensics.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/forensics.py)

Combines later single-image tests for suspicious changes. Supplies advisory visual evidence to the review path.

```text
python -m phase6.forensics --help

usage: forensics.py [-h] stream out

Advisory image-only JPEG tests. A quiet result does not prove integrity.

positional arguments:
  stream
  out

options:
  -h, --help  show this help message and exit
```

### [phase6/protect.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/protect.py)

Generates a key pair, inserts a signed record into a clean JPEG and verifies a possible single-bit correction during restore.

```text
python -m phase6.protect --help

usage: protect.py [-h] {keygen,protect,restore} ...

Optional pre-loss JPEG protection. Never sign unverified recovered bytes. An APP15 record
carries byte and position parity and an Ed25519 signature. The trusted public key is
supplied independently. Only the signature over the original bytes can authorize a
restore. No re-encoding or guessing.

positional arguments:
  {keygen,protect,restore}

options:
  -h, --help            show this help message and exit
```

```text
python -m phase6.protect keygen --help

usage: protect.py keygen [-h] folder

positional arguments:
  folder

options:
  -h, --help  show this help message and exit
```

```text
python -m phase6.protect protect --help

usage: protect.py protect [-h] key source out

positional arguments:
  key
  source
  out

options:
  -h, --help  show this help message and exit
```

```text
python -m phase6.protect restore --help

usage: protect.py restore [-h] key source out

positional arguments:
  key
  source
  out

options:
  -h, --help  show this help message and exit
```

### [phase6/signed_volume.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/signed_volume.py)

Checks contiguous, previously protected JPEGs in unallocated NTFS space against an independently trusted public key.

```text
python -m phase6.signed_volume --help

usage: signed_volume.py [-h] image key out

Restore contiguous protected JPEGs from free space on one NTFS image.

positional arguments:
  image
  key
  out

options:
  -h, --help  show this help message and exit
```

## Phase 7 · Evaluation and silent damage

### [phase7/history.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/history.py)

Reconstructs the prior set of 2,775 development and audit photos for exclusion before building the first wave.

```text
python -m phase7.history --help

usage: history.py [-h] archives pilot out roots roots roots roots roots roots

Reconstruct the 2,775 previous development and audit photos for exclusion.

positional arguments:
  archives
  pilot
  out
  roots

options:
  -h, --help  show this help message and exit
```

### [phase7/fixtures.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/fixtures.py)

Prepares primary volumes and paired controls, seals manifests and tracks which test data were reserved.

```text
python -m phase7.fixtures --help

usage: fixtures.py [-h] pilot b35 archives prior out

Seal the first Phase 7 wave before running any reader.

positional arguments:
  pilot
  b35
  archives
  prior
  out

options:
  -h, --help  show this help message and exit
```

### [phase7/run.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/run.py)

Executes the solver, blind or reference-assisted study arms in separate processes. Saves outputs for private scoring.

```text
python -m phase7.run --help

usage: run.py [-h] root seal out {blind,aided,solvers}

Run sealed inputs, one tool per child. Keep outputs private for later scoring.

positional arguments:
  root
  seal
  out
  {blind,aided,solvers}

options:
  -h, --help            show this help message and exit
```

### [phase7/score.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/score.py)

Checks the correct target, hashes, source ranges and outcome labels after inference. Requires restricted answer material.

```text
python -m phase7.score --help

usage: score.py [-h] root seal blind aided out

Post-run verification. Reference files must never be mounted during blind recovery.

positional arguments:
  root
  seal
  blind
  aided
  out

options:
  -h, --help  show this help message and exit
```

### [phase7/report.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/report.py)

Converts private per-target observations into the public summary, scenario and solver tables.

```text
python -m phase7.report --help

usage: report.py [-h] root out

Produce aggregate tables from private, post-run observations only.

positional arguments:
  root
  out

options:
  -h, --help  show this help message and exit
```

### [phase7/profile.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/profile.py)

Measures memory in a separate replay and checks exported bytes against the primary runs before using the profile.

```text
python -m phase7.profile --help

usage: profile.py [-h] root seal blind nist raw_runs out

Separate peak-RSS replay. Record timings separately, check byte-identical exports.

positional arguments:
  root
  seal
  blind
  nist
  raw_runs
  out

options:
  -h, --help  show this help message and exit
```

### [phase7/check.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/check.py)

Verifies the extracted wave evidence and regenerates primary tables for later release and replication checks.

```text
python -m phase7.check --help

usage: check.py [-h] [--create-inventory] root out

Check an extracted private evidence bundle and regenerate its public tables.

positional arguments:
  root
  out

options:
  -h, --help          show this help message and exit
  --create-inventory  Only for the original experimenter
```

### [phase7/nist.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/nist.py)

Grades the separate NIST CFReDS graphics fixtures. Keep this external control outside the NTFS denominators.

```text
python -m phase7.nist --help

usage: nist.py [-h] root out

Score official CFReDS graphics images outside the NTFS study.

positional arguments:
  root
  out

options:
  -h, --help  show this help message and exit
```

### [phase7/reconcile.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/reconcile.py)

Tests complementary sectors across two stationary reads against a trusted catalog. Preserves the first blind placement and source provenance.

```text
python -m phase7.reconcile --help

usage: reconcile.py [-h] image comparison index out

Verify a reviewed JPEG using complementary sectors from two stationary reads.

positional arguments:
  image
  comparison
  index
  out

options:
  -h, --help  show this help message and exit
```

### [phase7/indexed.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/indexed.py)

Finds pre-indexed data directly in unallocated clusters and exports matching files or supported ranges instead of a blind ranking.

```text
python -m phase7.indexed --help

usage: indexed.py [-h] image index out

Recover pre-indexed content directly from free NTFS clusters. This mode needs a trusted
pre-loss catalog. It makes no blind decisions or claims of ownership. Every saved byte
must map to a matching source sector.

positional arguments:
  image
  index
  out

options:
  -h, --help  show this help message and exit
```

### [phase7/cameras.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/cameras.py)

Selects unseen photographs with distinct observed EXIF camera model tags for the audit. The tags are proxies for device diversity.

```text
python -m phase7.cameras --help

usage: cameras.py [-h] archives pilot b35 prior wave seal out

Select fresh photographs with distinct observed EXIF camera-model tags.

positional arguments:
  archives
  pilot
  b35
  prior
  wave
  seal
  out

options:
  -h, --help  show this help message and exit
```

### [phase7/recheck.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/recheck.py)

Runs the later independent index-assisted comparison on audit or wave fixtures and checks the matching evidence.

```text
python -m phase7.recheck --help

usage: recheck.py [-h] [--seal SEAL] root out

Recheck the independent index reader and compare it with blind review.

positional arguments:
  root
  out

options:
  -h, --help   show this help message and exit
  --seal SEAL  Earlier wave replay instead of the new tagged cohort
```

### [phase7/replay.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/replay.py)

Re-executes archived placements and compares output decisions and digests to the previously stored records.

```text
python -m phase7.replay --help

usage: replay.py [-h] wave evidence out

Replay reviewed placements and compare file digests against archived decisions.

positional arguments:
  wave
  evidence
  out

options:
  -h, --help  show this help message and exit
```

### [phase7/verify71.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/verify71.py)

Rebuilds the cross-phase audit summary from its restricted evidence and verifies its recorded inputs.

```text
python -m phase7.verify71 --help

usage: verify71.py [-h] root out

Check the private audit bundle and rebuild its aggregate tables.

positional arguments:
  root
  out

options:
  -h, --help  show this help message and exit
```

### [phase7/transfer.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/transfer.py)

Prepares the later transfer cohort with previous uses excluded before reader output is considered.

```text
python -m phase7.transfer --help

usage: transfer.py [-h] archives flowers prior wave seal cameras out

Prepare a disjoint photo transfer check without looking at reader output.

positional arguments:
  archives
  flowers
  prior
  wave
  seal
  cameras
  out

options:
  -h, --help  show this help message and exit
```

### [phase7/rebuild72.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/rebuild72.py)

Recreates transfer inputs using the authorized exclusion records and the required photographic archives.

```text
python -m phase7.rebuild72 --help

usage: rebuild72.py [-h] records archives flowers out

Regenerate the new trial with private exclusions and pinned public archives. NTFS format
metadata can vary. Require exactly the same ordered photo IDs, digests, physical
placements and damaged clusters. Recheck the changed bits against a format-independent
fingerprint of the trial clusters.

positional arguments:
  records
  archives
  flowers
  out

options:
  -h, --help  show this help message and exit
```

### [phase7/trial72.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/trial72.py)

Runs the sealed groups through the applicable isolated readers, then checks candidate bytes against independent originals.

```text
python -m phase7.trial72 --help

usage: trial72.py [-h] [--jobs JOBS] [--camera] root out

Run each sealed group in isolated readers, then check files against the keys.

positional arguments:
  root
  out

options:
  -h, --help   show this help message and exit
  --jobs JOBS
  --camera
```

### [phase7/report72.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/report72.py)

Validates saved transfer observations and regenerates deep, standard and repeated-read counts.

```text
python -m phase7.report72 --help

usage: report72.py [-h] root out

Check the sealed observations and re-create aggregate transfer results.

positional arguments:
  root
  out

options:
  -h, --help  show this help message and exit
```

### [phase7/photos73.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/photos73.py)

Allocates distinct clean calibration and paired test photographs with prior cohorts excluded.

```text
python -m phase7.photos73 --help

usage: photos73.py [-h] records previous archives flowers out

Reserve independent clean calibration and paired test photographs.

positional arguments:
  records
  previous
  archives
  flowers
  out

options:
  -h, --help  show this help message and exit
```

### [phase7/calibrate73.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/calibrate73.py)

Chooses the family of warning cutoffs using clean controls before evaluation on new damaged examples.

```text
python -m phase7.calibrate73 --help

usage: calibrate73.py [-h] [--jobs JOBS] pilot trial out

Calibrate a family of warning tests on clean controls only.

positional arguments:
  pilot
  trial
  out

options:
  -h, --help   show this help message and exit
  --jobs JOBS
```

### [phase7/study73.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/study73.py)

Runs the single-image and fragmented integrity trials while separating original labels from the blind reader.

```text
python -m phase7.study73 --help

usage: study73.py [-h] [--jobs JOBS] trial out

Single-image integrity trial. Only the scorer has originals or labels.

positional arguments:
  trial
  out

options:
  -h, --help   show this help message and exit
  --jobs JOBS
```

### [phase7/verify73.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/verify73.py)

Audits the raw protected outputs independently of the restoration routine against known original bytes.

```text
python -m phase7.verify73 --help

usage: verify73.py [-h] trial runs out

Audit the raw protected trials against original data, independently of restore().

positional arguments:
  trial
  runs
  out

options:
  -h, --help  show this help message and exit
```

### [phase7/replay73.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/replay73.py)

Re-screens historical deep candidates without re-ranking. These retrospective cases cannot establish new generalization.

```text
python -m phase7.replay73 --help

usage: replay73.py [-h] previous runs out

Retrospective analysis of previously scored deep candidates, without reranking.

positional arguments:
  previous
  runs
  out

options:
  -h, --help  show this help message and exit
```

### [phase7/counterfactual73.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/counterfactual73.py)

Applies known bit differences to separately protected lab originals to test the benefit of prior protection.

```text
python -m phase7.counterfactual73 --help

usage: counterfactual73.py [-h] previous runs cases out

Replay the same bit differences on protected copies of known lab originals. This post-
trial diagnostic needs the private originals and does not repair the previously observed
unprotected bytes. It measures the JPEG step only.

positional arguments:
  previous
  runs
  cases
  out

options:
  -h, --help  show this help message and exit
```

### [phase7/report73.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/report73.py)

Validates stored observations and rebuilds the integrity summary without needing the original photographs.

```text
python -m phase7.report73 --help

usage: report73.py [-h] root out

Rebuild aggregate single-image results from private observations without photos.

positional arguments:
  root
  out

options:
  -h, --help  show this help message and exit
```

## Phase 8 · Reproducible research release

### [phase8/release.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase8/release.py)

Validates the permitted paths, regular files and digests, then optionally creates a stable source ZIP for the Phase 8 release.

```text
python -m phase8.release --help

usage: release.py [-h] [--out OUT]

Verify an explicit release inventory and optionally build an offline source ZIP.

options:
  -h, --help  show this help message and exit
  --out OUT   Create a new ZIP using the verified files
```

### [phase8/tables.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase8/tables.py)

Recomputes the three publication tables and paired group intervals from public counts with NumPy.

```text
python -m phase8.tables --help

usage: tables.py [-h] [--out OUT]

Recompute the paper tables from public counts. Only NumPy is required.

options:
  -h, --help  show this help message and exit
  --out OUT   Write a new Markdown file instead of comparing
```

### [phase8/demo.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase8/demo.py)

Creates the generated NTFS exercise and renders a self-contained demonstration from two actual reader outputs.

```text
python -m phase8.demo --help

usage: demo.py [-h] out

Build a self-contained side-by-side demonstration from two real reader runs.

positional arguments:
  out

options:
  -h, --help  show this help message and exit
```

### [phase8/replay.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase8/replay.py)

Checks four private inventories, rebuilds the eight stored aggregate outputs and re-derives the group counts.

```text
python -m phase8.replay --help

usage: replay.py [-h] parent

Verify four private archives and compare their outputs with committed results.

positional arguments:
  parent      Parent directory of records7, records71, records72 and records73

options:
  -h, --help  show this help message and exit
```

## Phase 9 · Studio and live demonstration

### [phase9/serve.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase9/serve.py)

Starts the loopback HTTP service. Validates host, origin, session key and input size. Runs simulations in temporary workers with a timeout.

```text
python -m phase9.serve --help

usage: serve.py [-h] [--port PORT]

Loopback-only Studio for live simulations. Never opens a user-supplied path.

options:
  -h, --help   show this help message and exit
  --port PORT
```

### [phase9/build.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase9/build.py)

Renders the webpage and builds the portable edition. Records cases, deduplicates chunks and embeds traces, weights, scripts and styles.

```text
python -m phase9.build --help

usage: build.py [-h] out

Generate the self-contained Studio. All portable outcomes come from the original reader.

positional arguments:
  out

options:
  -h, --help  show this help message and exit
```
