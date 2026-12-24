# Phase 2 | JPEG deletion benchmark

The pilot measures whether we can create and replay known damage. It supplies 2,100 test targets from 300 distinct photos. These are ground-truth counts. Recovery performance will be measured in Phase 3.

## Reproduce the experiment

Use a Linux x86-64 environment with Python 3.12, ntfs-3g (libntfs-3g.so.89), Bubblewrap and unprivileged user namespaces. The tested environment used Debian 13 and ntfs-3g 2022.10.3. Allow 3 GiB of free space. Run from the project root in a fresh virtual environment. No device, FUSE mount or physical drive is needed.

```bash
sudo apt-get update
sudo apt-get install -y python3-venv ntfs-3g bubblewrap curl
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q test_phase1.py test_phase2.py
```

If you have the pilot ZIP, extract it outside the repository. For example, with the extracted pilot folder next to the repository, run

```bash
python -m benchmark replay ../pilot
```

To create a new run from scratch, choose a destination that does not exist. The builder checks the archive SHA-256 before reading it. Keep the pilot outside your Python installation and virtual environment.

```bash
curl -fL https://storage.googleapis.com/download.tensorflow.org/example_images/flower_photos.tgz -o ../flower_photos.tgz
python -m benchmark build ../flower_photos.tgz ../pilot-new --seed 42
python -m benchmark replay ../pilot-new
```

Use trusted local manifests only. If Bubblewrap cannot create its filesystem namespace, replay fails. Use a Linux host that supports user namespaces to run this check. Do not run the benchmark as root.

## Dataset and split

The [TensorFlow Flowers dataset](https://www.tensorflow.org/datasets/catalog/tf_flowers) provides the source JPEGs. The archive credits the Flickr photographers under [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/). The builder retains the original credits and individual attribution lines. Preserve these with any copies. The original JPEGs are unchanged. Test volumes contain rearranged or partially removed copies.

Seed 42 determines source ordering and layout. Eligible baseline JPEGs must pass the Phase 1 decoder and be 32,768 to 159,999 bytes. Each photo comes from a different Flickr account URL. Reject equal decoded pixel hashes and 64-bit difference hashes within five bits of an earlier selection. This heuristic cannot establish camera identity or guarantee that all similar views have been found. The pilot does not evaluate same-camera bursts.

Each group of 15 photos stays together across all seven scenarios. Only an empty filesystem template is shared across groups. For later comparisons, resample groups together to account for repeated photos.

| Split | Groups | Distinct photos | NTFS images | Targets |
|---|---:|---:|---:|---:|
| Train | 14 | 210 | 98 | 1,470 |
| Validation | 3 | 45 | 21 | 315 |
| Test | 3 | 45 | 21 | 315 |
| Total | 20 | 300 | 140 | 2,100 |

## Scenarios

Each image is a 16 MiB NTFS volume with 4,096-byte clusters. Every scenario runs once per group.

| Case | Physical placement |
|---|---|
| two, four, eight | Split the JPEG into that many runs with gaps between runs. |
| reordered | Place four logical runs in physical order 1, 3, 2, 4. |
| interleaved | Write run 1 of every photo before run 2 of any photo and repeat for four rounds. |
| missing | Zero the entire second run of four. Preserve the header and end marker. |
| ordinary | Use ntfscp to write files, record actual NTFS extents, then unlink each file through ntfs-3g. Verify directory removal, free clusters and surviving bytes. |

The six controlled layouts place bytes directly in unallocated clusters. Only ordinary runs use filesystem deletion. They model deletion before reuse and do not emulate SSD discard or a Windows workload.

## Inspect the manifest

Each file under `inputs/<split>/` has an opaque name. Keep `private/` exclusively with the evaluator. It contains the original JPEGs named by SHA-256, attribution, a blank template and `manifest.json`.

Within each group, `images[j].clusters[i][k]` is the volume cluster holding logical cluster k of `photos[i]` in image j. Indices start at zero. Multiply the volume cluster by 4,096 for its byte offset. Trim the last block at the original length. Entries in `images[j].missing[i]` identify logical clusters whose original bytes were removed. The evaluator must leave these positions missing. File and image hashes provide independent integrity checks.

## Acceptance results

The [run summary](phase2_results.json) records seed 42. Replay checked 21,357,873 original bytes, 1,800 complete targets and 300 incomplete targets. The missing cases intentionally removed 5,648,384 bytes.

- The 120 controlled volumes replayed byte for byte from the saved template.
- The 20 ordinary workloads reproduced cluster maps and all file bytes. NTFS timestamps can change on replay, so whole-volume equality is checked against the stored input hash only. New builds also generate fresh template metadata.
- For each image a Bubblewrap process tried to open the manifest, template and 15 originals. All 2,380 attempts failed. A fresh process with the same file mounts and no key arguments read one volume and counted 15 surviving JPEG headers in free clusters. This checks filesystem visibility for the benchmark reader. It does not sandbox arbitrary hostile programs or disable networking.

The offline suite also checks malformed maps, near duplicates, changed images, overwrite prevention and invalid archives. No training, parameter tuning or recovery scoring has used these test images.
