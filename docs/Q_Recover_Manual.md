# Q-Recover user and developer manual

Local edition · 28 December 2026 · [Revision 1912117](https://github.com/sudip-005/Q-Recover/tree/1912117b377f1dde6d15def088960cb73d49fcd8)

Start in the Local setup chapter. Use this editable edition for notes. The PDF includes the illustrations and the same phase-by-phase file directory.

## Start here · Local setup and first recovery

### Choose your starting point

Q-Recover is a research system for reconstructing baseline JPEGs from small, controlled NTFS volume images. Pick the shortest route that answers your question.

#### I want to…

**Show a recovery**<br>
Install the compact environment, start Studio and follow the Phase 9 tour. The sample photographs and disks are generated locally. No separate drive, GPU, ESP32 or training is required.

**See a real report**<br>
Build the Phase 8 lab and compare its review and checked folders. Use the next page on evidence before deciding what a JPEG means.

**Recover a known file**<br>
If an intact file still has an NTFS path, use Phase 1. If the path is gone but the bytes remain in free clusters, use the Phase 6 reader.

**Understand the code**<br>
Read the pipeline, then Phases 1–5 in order. Phase 3.5 has its own chapter. Phases 4.1, 4.2, 5.1 and 6.1 are grouped with their parent phases.

**Test the claims**<br>
Start with the public Phase 8 tables. Phase 7 separates the original benchmark from the later audit, transfer study and integrity tests.

**Locate one file**<br>
Search the PDF for its path or use the offline HTML file finder. Select a path for the pinned GitHub source. Expand Command help in the HTML edition to see the available arguments.

#### How to read the chapters

Each phase starts with the question it answers and a practical example. Its file directory lists every assigned path exactly once. Late additions appear where they are used or maintained. For example, Phase 7 introduced protection code that lives under phase6/.

> Start with generated data. A readable preview can have incorrect bytes. Blind automatic approval is disabled. Use a separate, trusted reference to establish an exact match.

### How a deleted photo survives

A filesystem can release storage before its contents disappear. The reader looks for surviving bytes and tests possible orders.

*A, C, B are separated on disk. Reading in file order requires A, B, C.*

#### Follow one file through the system

**1  Locate**<br>
NTFS records which clusters are in use. The blind reader searches free, aligned clusters for a JPEG start and possible continuation runs. Reused clusters may have lost the target data.

**2  Propose**<br>
Each run becomes a graph node. A directed edge asks whether one run can follow another. A Stop action lets a path end without forcing a bad join.

**3  Test**<br>
The prefix model scores possible moves. Beam search retains multiple plausible paths. The decoder checks whether the bytes form a viable JPEG. Physical constraints prevent a run being spent twice.

**4  Review**<br>
The reader checks the exported bytes against the disk offsets. It records a review candidate, a partial fragment or a rejection. Independent evidence can verify a full candidate or particular ranges.

#### Two questions with different answers

A correct copy of a source extent proves where the bytes were read. The disk may already contain corruption. To establish what the file held before loss, compare it to a separate record made while the original was trusted.

> This project cannot repair arbitrary drives, undo SSD discard or recreate missing pixels. The exercises work on controlled copies only.

### 01   Prepare Linux or Windows

The commands use Bash on x86-64 Linux and Python 3.12. Ubuntu 24.04 under WSL 2 is the Windows route. Native Linux users can skip the PowerShell step.

#### Windows only  /  elevated PowerShell

Open PowerShell as administrator. List the available distributions and use the spelling shown for Ubuntu 24.04. If already installed, open it instead of installing again.

```powershell
wsl --list --online
wsl --install -d Ubuntu-24.04
```

Restart if prompted. Launch Ubuntu, finish the Linux username and password setup, then check the version in PowerShell. Use the exact distribution name shown on your machine.

```powershell
wsl --list --verbose
```

If the Ubuntu row shows version 1, follow the Microsoft WSL instructions in the reference chapter to switch to version 2. Continue as a regular user in the Ubuntu terminal.

#### Ubuntu  /  Bash

```bash
uname -m
sudo apt-get update
sudo apt-get install -y git curl python3.12 python3.12-venv build-essential \
  libjpeg-dev ntfs-3g testdisk bubblewrap
python3.12 --version
command -v mkntfs ntfscp photorec bwrap make cc
```

Expect x86_64, Python 3.12.x and a path for each requested executable. TestDisk supplies PhotoRec for the race. On Debian with Python 3.12 available, the project lists libjpeg62-turbo-dev for the JPEG headers. Use your distribution’s supported equivalent.

#### What needs administrator rights

Installing the Linux packages may require sudo. The experiments use temporary regular files. Run the application and its tests as your own user. Use the Linux home directory for the checkout and generated examples.

> The example paths assume a new workspace. If you already have a working project, use a separate empty directory to reproduce this version without disturbing your changes.

### 02   Get the correct revision

Studio lives on the phase-9 branch. A default clone of an earlier branch or a Phase 8 release ZIP can leave you without the website.

#### Create a dedicated folder  /  Bash

```bash
mkdir -p ~/q-lab
cd ~/q-lab
git -c core.autocrlf=false clone --branch phase-9 --single-branch \
  https://github.com/sudip-005/Q-Recover.git
cd Q-Recover
git rev-parse HEAD
```

#### Pin the manual’s version in this fresh clone

```bash
git checkout --detach 1912117b377f1dde6d15def088960cb73d49fcd8
git rev-parse HEAD
git ls-files | wc -l
ls phase9/serve.py phase6/reader.py phase8/requirements.txt
```

The displayed commit should match the value above. Expect 333 files at this revision. Detached HEAD selects a snapshot. If you later want to edit, create your own branch with git switch -c my-experiment first.

#### How the paths work

**~/q-lab/Q-Recover**<br>
Repository root. Run every subsequent Bash command here unless the example explicitly changes directory.

**../qr**<br>
Python environment one level above the checkout. Never put private images or manifests inside an environment exposed to benchmark readers.

**../lab8**<br>
Generated demo, controls and trusted synthetic digests. Create this folder with the demo command. The repository supplies the generator.

**../review-a**<br>
Example destination beside the checkout. A fresh output means that the directory itself does not exist yet.

> If Git asks for access, use the GitHub account authorized for the repository. Keep credentials out of commands, screenshots and reports. A fresh Linux clone also avoids line-ending changes in pinned files.

### 03   Install and verify

Use the Phase 8 dependency lock for local Studio, the review reader and the public checks. The repository’s top-level requirements.txt alone covers only the early core.

#### Build the compact environment

```bash
python3.12 -m venv ../qr
source ../qr/bin/activate
python -m pip install -r phase8/requirements.txt
python -m pip check
make
test -s baseline/decoder.so && echo "Decoder built"
```

The compiler links baseline/decoder.c against libjpeg. The resulting shared library is specific to this environment. It is generated locally and excluded from the tracked file list.

#### Check the installation before opening the app

```bash
python -m phase8.release
python -m phase8.tables --out ../my-tables.md
cmp results/phase8/TABLES.md ../my-tables.md
python -m pytest -q test_phase1.py
```

Expect “Verified 312 listed files”, a silent cmp and eight passing tests. The 312 entries cover the Phase 8 payload. The manifest itself and 20 Phase 9 files account for the difference from 333. A warning about formatting a non-bootable temporary file can occur in the test.

#### Resume after closing your terminal

```bash
cd ~/q-lab/Q-Recover
source ../qr/bin/activate
python -c "import sys; print(sys.executable)"
```

The interpreter path should end with /qr/bin/python. Reactivate in every new terminal. Use deactivate when you finish. Reinstall only if the environment or dependency set changes.

> If a public check fails, keep its output. Do not edit the checksum list or approved models to hide a mismatch. See the troubleshooting chapter.

### 04   Launch Studio

Use this path for a live presentation or a simulation with your own JPEG. Keep the terminal open while you use the website.

#### Start the local server

```bash
python -m phase9.serve
```

Wait for the printed address. In a desktop browser on the same computer, open the exact address below. The service checks the host and origin, including the port.

<http://127.0.0.1:8090/>

**First click**<br>
Open Recovery lab and choose Demo tour. Select Delete & recover. Wait for the run to finish before using the next green button.

**First success**<br>
Use Show 3D path. Rotate the graph and follow the gold route. The original is retained separately by the simulator so the audience can see whether the exported bytes match.

**Control case**<br>
Choose Flip one bit and inspect the two digests. Both previews can look convincing. Try Verify signed copy to demonstrate what a pre-loss record changes.

**Finish**<br>
Show history and Export JSON before closing the tab. Stop the terminal process with Ctrl+C. Refreshing or closing the tab loses its in-memory history.

#### If port 8090 is busy

```bash
python -m phase9.serve --port 8091
```

<http://127.0.0.1:8091/>

Under WSL, try the printed 127.0.0.1 address in the Windows browser. If needed, test it with curl from a second Ubuntu terminal. Keep the service on loopback. The Phase 9 chapter has the complete tour and portable build.

> Opening phase9/index.html directly bypasses the application builder. Start the server or open a generated portable HTML file. Do not expose the demonstration service publicly.

### 05   Make a practice volume

This exercise creates a 16 MiB NTFS volume image in a folder you choose. It contains generated JPEGs and a known wrong join. No external dataset is needed.

#### Build the fixture once

```bash
python -m phase8.demo ../lab8
ls ../lab8
```

Open Q_Recover_Phase8_Demo.html inside lab8. Under WSL, use the following command from the repository root to open that folder in Windows Explorer.

```bash
(cd ../lab8 && explorer.exe .)
```

On a Linux desktop, use your file manager or xdg-open ../lab8/Q_Recover_Phase8_Demo.html. The page is self-contained. Use its case selector to compare Blind review with Trusted SHA-256 list.

**Split photo**<br>
A JPEG occupies separate runs. The blind reader keeps a candidate. The trusted list verifies the joined bytes and permits a complete output.

**Wrong join**<br>
The decoder accepts a header and image body from different originals. The inventory rejects their combined bytes. This is the most important negative control.

**Missing tail**<br>
The surviving first 4 KiB can be saved. An incomplete prefix cannot match a whole-file digest. The missing remainder stays unknown.

#### Keep these files for the later chapters

**example.img**<br>
A 16 MiB NTFS volume used as the same input for the baseline, GNN, solver and review exercises.

**trusted.txt**<br>
Digest-only reference for the known synthetic originals. It has no authority over any unrelated disk.

**review/ and checked/**<br>
Two independent output directories. Each contains index.html and report.json, which the next exercise teaches you to inspect.

> Later chapters assume ../lab8 exists. When restarting from scratch, choose a different empty parent folder or preserve the existing lab and reuse its input.

### 06   Run and grade a recovery

Hold the volume constant and change only the available evidence. Compare the same three headers across both reports.

#### Run twice in separate folders

```bash
python -m phase6.reader ../lab8/example.img ../review-a
python -m phase6.reader ../lab8/example.img ../verified-a \
  --known-sha256 ../lab8/trusted.txt
```

#### Inspect the reports from the terminal

```bash
python - <<'PY'
import json
from pathlib import Path
for name in ('review-a', 'verified-a'):
    report = json.loads((Path('..') / name / 'report.json').read_text())
    print(name, report['counts'])
    for row in report['outputs']:
        print(hex(row['header']), row['status'], row['reason'])
PY
```

#### Expected on the supplied exercise

**Blind run**<br>
2 review, 1 partial, 0 complete, 0 rejected. Neither full candidate has independent verification. No visual warning fired in the tested run.

**Trusted run**<br>
1 complete, 1 partial, 0 review, 1 rejected. Expect inventory_match for the split photo and inventory_mismatch for the wrong join.

**Cross-check**<br>
Open each index.html, select the same header and inspect the ranges. The original file remains untouched. The trusted pass changes what may be exported.

#### Verify the saved JPEG yourself

```bash
sha256sum ../verified-a/complete/*.jpg
cat ../lab8/trusted.txt
```

The first field of the computed line should equal an entry in the trusted list. The digest identifies bytes, independent of the displayed filename.

> This confirms one generated case. It does not estimate the recovery rate on your own files.

### 07   Use an authorized image

Only proceed with an unmounted, regular-file copy of a controlled NTFS volume. Studio imports JPEGs for simulation. The recovery reader takes a volume image.

#### Decide whether the input fits

**Volume**<br>
NTFS begins at byte zero, with 4,096-byte clusters and a size up to 256 MiB. A whole-disk dump starting with a partition table is outside this workflow.

**Targets**<br>
Cluster-aligned baseline, single-scan JPEGs. The standard search supports up to 256 graph runs, eight runs per file and 4 MiB per JPEG. Progressive files and unaligned fragments fall outside the target design.

**Location**<br>
Keep the evidence copy read-only and the output on separate storage. Never pass a live drive, device node, mounted partition or your only original to these examples.

#### Template for a compatible volume

Replace both quoted paths with real locations you control. The parent of the output directory must be available. Leave the final destination unused.

```bash
image="/path/to/authorized-copy.img"
out="/path/on/other-storage/case-001"
stat -c '%F  %s bytes' "$image"
sha256sum "$image"
```

Check that the type, size and known acquisition format fit. Record the first hash with your case notes. For deeper blind review, use this command once.

```bash
python -m phase6.reader "$image" "$out" --deep
sha256sum "$image"
ls "$out"
```

Compare the two image digests. If they differ, stop and investigate the copy. Open index.html locally, save report.json with the case, and keep review files distinct from verified ones.

> An empty result can reflect a missing header, reused storage or a format limit. It cannot establish that the disk never held a photo. Do not format, mount for writing or edit an image to force a result.

### File directory

**[README.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/README.md)**<br>
Project entry point for extraction, reports and the historical roadmap. Read PHASE9.md for Studio because the original roadmap stops at Phase 8.<br>
`GUIDE`

**[.gitignore](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/.gitignore)**<br>
Excludes local environments, images, build products and common private folders from Git. Check git status before committing any work.<br>
`CONFIG`

**[requirements.txt](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/requirements.txt)**<br>
Pins the early NTFS parser, Pillow and pytest. Use the Phase 8 environment for the end-to-end application.<br>
`DEPENDENCIES`

**[Makefile](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/Makefile)**<br>
Compiles the JPEG probe into baseline/decoder.so using the system compiler and libjpeg. Rebuild this target on each machine.<br>
`BUILD`

## Phase 1 · Known-file extraction

### Extract a file with a known path

Phase 1 asks whether an intact JPEG can be copied byte for byte from a controlled NTFS image while preserving the source.

#### Why this comes first

If the file still has a valid directory record, NTFS can tell the reader where its data lives. This gives a simple control experiment for later phases, where a deleted file may have lost its name and location. The Master File Table (MFT) is the filesystem’s record of files and their attributes.

**Input**<br>
A regular NTFS volume image beginning at byte zero, the absolute path inside that filesystem and a fresh output filename on the host.

**Process**<br>
Read and hash the image, resolve the path, find the supported data run, compare the filesystem stream to raw bytes and validate the JPEG structure and decode.

**Output**<br>
A new JPEG plus JSON on standard output. The image digest is checked again before writing. A pre-existing destination is refused.

#### Run the eight checks

```bash
python -m pytest -q -s test_phase1.py
```

The round trip builds a 32 MiB image with 4 KiB clusters in temporary storage. It creates a seeded 128 × 96 RGB JPEG, copies it into the image at /photo.jpg and tests extraction. Other cases exercise invalid data, progressive encoding and an end marker hidden inside metadata.

#### Understand the proof

The test compares original bytes, file output and the precise source slice. It also confirms that a second write to an existing destination fails. In a real case, the image digest can prove continuity of the copy across your run. It cannot tell you whether the photo was intact before imaging.

> If the directory entry has gone, do not guess a path or use the raw JPEG as the disk input. Use the generated lab and the Phase 6 free-space reader.

### Repeat the extraction by hand

Use the test’s own temporary volume to practice the real command without formatting anything yourself.

#### 01   Reserve a brand-new scratch directory

```bash
work=$(mktemp -d)
echo "$work"
python -m pytest -q test_phase1.py --basetemp="$work/tmp"
fixture="$work/tmp/test_roundtrip0"
ls "$fixture"
```

Use all four lines in one Bash session. The folder should contain test.img, original.jpg and recovered.jpg. Pytest manages its base directory and can clear previous contents. Use only the new scratch path above.

#### 02   Extract to a new path and compare

```bash
python recover.py "$fixture/test.img" /photo.jpg "$work/out.jpg"
cmp "$fixture/original.jpg" "$work/out.jpg"
sha256sum "$fixture/original.jpg" "$work/out.jpg"
```

Here /photo.jpg is the name inside NTFS. The final argument is a Linux path. cmp prints nothing when the two files agree. The two checksums should be identical even though the names differ.

#### 03   Interpret the JSON

**source_sha256**<br>
Fingerprint of the input image. NTFS creation metadata can change this value between newly built fixtures.

**offset_bytes**<br>
Start of the supported contiguous data on the volume. In the validation run this was 18,874,368. Read your own result before inspecting an offset.

**length_bytes**<br>
Number of JPEG bytes, excluding cluster slack. In the test run the reader extracted 11,648 bytes. Encoder versions can change the size.

**dimensions / jpeg_sha256**<br>
Decoded width and height, then the digest of the copied JPEG. Compare this digest to an independently known original when available.

> The synthetic tests demonstrate path resolution and byte handling. They provide no estimate of deleted-file recovery.

### File directory

**[PROTOCOL.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/PROTOCOL.md)**<br>
Defines the intact-file control, scope of evidence, acceptance criteria and original run. Use it to distinguish extraction from later carving.<br>
`GUIDE`

**[recover.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/recover.py)**<br>
Resolves a known NTFS path, reads bounded images, checks the JPEG and writes a new export. Later readers reuse its image and marker validation routines.<br>
`ENTRY POINT  /  validate_jpeg, volume_bitmap, read_image`

**[test_phase1.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/test_phase1.py)**<br>
Builds a seeded temporary volume, compares output to the raw slice and exercises overwrite refusal and malformed JPEG handling.<br>
`TEST  /  3 test functions`

## Phase 2 · The deletion benchmark

### Build a deletion benchmark

Phase 2 creates examples whose correct answers are known before any recovery method runs. Each target is a photograph in one layout.

#### How the pilot is constructed

Start from the TensorFlow Flowers archive. The builder selects photos, keeps related placements in the same split and records all original hashes and cluster maps. With seed 42, 20 groups of 15 photos appear in seven scenarios each.

**Training**<br>
14 groups, 210 photos, 98 volume images and 1,470 targets. Develop algorithms and inspect failures here.

**Validation**<br>
3 groups, 45 photos, 21 images and 315 targets. Use for method selection. Repeated use makes this a development result.

**Test**<br>
3 groups, 45 photos, 21 images and 315 targets. The project later used this partition for evaluation. It is historical data now.

#### Seven layouts, two kinds of deletion

**two, four, eight**<br>
Split a JPEG across separated runs. More pieces increase the number of plausible orders.

**reordered**<br>
Write four logical runs in physical order 1, 3, 2, 4. Sorting by address alone will produce the wrong file.

**interleaved**<br>
Place every photo’s first run, then every second run, and so on. Several files compete for nearby pieces.

**missing**<br>
Remove the second run of four. A header and end marker can still survive around missing bytes.

**ordinary**<br>
Copy files through NTFS, record their extents, unlink them and check that the clusters were freed. The other six scenarios place bytes directly into free space.

> The 2,100 placements consist of 1,800 complete and 300 incomplete targets. These are facts about the constructed inputs, before running any reader.

### Run the pilot and inspect a map

The test uses small local examples. The optional full pilot needs the approved archive, at least 3 GiB free, libntfs-3g.so.89 and unprivileged Bubblewrap namespaces.

#### 01   Test without downloading photos

```bash
python -m pytest -q test_phase2.py
python -c "import ctypes; ctypes.CDLL('libntfs-3g.so.89')"
```

If the library call fails, use a compatible Linux environment for the ordinary unlink workload. The interactive Studio path does not need this pilot.

#### 02   Choose one full-data route

With an existing authorized pilot, point replay at the extracted folder that contains inputs/ and private/. With no pilot, obtain the original archive under the dataset terms and run this optional build from the repository root.

```bash
base=https://storage.googleapis.com/download.tensorflow.org
curl -fL "$base/example_images/flower_photos.tgz" -o ../flower_photos.tgz
python -m benchmark build ../flower_photos.tgz ../pilot --seed 42
python -m benchmark replay ../pilot
```

The last line alone is the existing-pilot route. The builder verifies the archive. Use a fresh path and leave the archive unchanged. A regenerated NTFS image may have different timestamps from a prior generation.

#### 03   Understand the answer key

**inputs/<split>/**<br>
Only the opaque image under evaluation should be visible to a blind reader. A separate process later grades output against the private answers.

**private/manifest.json**<br>
Within a group, images[j].clusters[i][k] gives the physical cluster for logical cluster k of photo i on volume j. Multiply by 4,096 for its byte offset.

**Missing clusters**<br>
images[j].missing[i] marks removed positions. Do not replace these bytes with zeros and score them as a reconstruction. Trim the final cluster to the original file length.

> If a sandbox check fails, stop the benchmark and diagnose the host. A run that exposes answers to a reader cannot support a blind evaluation claim.

### File directory

**[PHASE2.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/PHASE2.md)**<br>
Records dataset selection, split boundaries, seven layouts, pilot setup, replay rules and how to interpret private logical-to-physical maps.<br>
`GUIDE`

**[phase2_results.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase2_results.json)**<br>
Stores aggregate pilot counts for seed 42. Check the expected target and missing-byte totals before judging a rebuilt fixture set.<br>
`RECORD`

**[benchmark/__init__.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/__init__.py)**<br>
Marks the benchmark package. Later phases reuse its NTFS builders and separation between readers and scorers.<br>
`PACKAGE`

**[benchmark/__main__.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/__main__.py)**<br>
Entry point for python -m benchmark. Dispatches the archive build and trusted manifest replay commands.<br>
`CLI  /  python -m benchmark`

**[benchmark/photos.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/photos.py)**<br>
Checks and selects Flowers archive JPEGs, records attribution and screens duplicates before split construction.<br>
`PYTHON  /  fingerprint, prepare`

**[benchmark/pilot.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/pilot.py)**<br>
Builds the grouped disk-image pilot and replays the maps. Owns the trusted manifests that stay outside reader processes.<br>
`PYTHON  /  generate, build, check_partitions`

**[benchmark/layouts.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/layouts.py)**<br>
Chooses physical cluster placements in logical file order. Inspect this when comparing reordered, interleaved and missing-run scenarios.<br>
`PYTHON  /  clusters, pieces, layout`

**[benchmark/volume.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/volume.py)**<br>
Formats only disposable images, reads allocation bits and drives the NTFS copy/unlink workload. Other phases reuse its geometry.<br>
`PYTHON  /  format_volume, bitmap, allocated`

**[benchmark/blind.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/blind.py)**<br>
Creates a restricted reader process with Bubblewrap. Supplies runtime files and one image while keeping private references outside.<br>
`PYTHON  /  sandbox, reader`

**[benchmark/probe.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/probe.py)**<br>
Runs inside the benchmark environment to check what the reader can see. A failed visibility check invalidates isolation.<br>
`ENTRY POINT  /  check_keys, scan`

**[test_phase2.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/test_phase2.py)**<br>
Exercises tiny offline pilot examples, replay and malformed inputs without downloading the complete Flowers dataset.<br>
`TEST  /  6 test functions`

## Phase 3 · Blind JPEG carving

### Carve a JPEG from free space

Phase 3 tries recovery without filenames or original cluster maps. Carving means identifying a file by its surviving bytes and format structure.

#### 01   Run the baseline on the generated volume

```bash
python -m pytest -q test_phase3.py
python -m baseline ../lab8/example.img ../base3
ls ../base3
```

The practice run exported two JPEGs, one .partial file and report.json. One of these JPEGs is the deliberately wrong join. The historical baseline uses “complete” for a structural decision. Treat its JPEGs as unverified.

#### 02   Follow the algorithm

**Free runs**<br>
Read NTFS allocation state, find headers and split candidate runs at boundaries. The earliest implementation relied heavily on zero gaps. Phase 3.5 added checks for nonzero gaps.

**Shortlist**<br>
Consider nearby forward and backward non-header runs. The original search considered up to 16 forward and eight backward moves per source. A missed true link limits all later ranking.

**Decode**<br>
The C helper asks libjpeg whether a prefix can continue and measures visible jumps. Truncated input can leave the decoder waiting. A warning can veto a proposed join.

**Rank and check**<br>
Physical distance, direction and seam evidence guide the search. Several paths survive. Test plausible endings and recheck the exact exported bytes before claiming completion.

#### 03   Ask which output is actually correct

```bash
sha256sum ../base3/*.jpg
cat ../lab8/trusted.txt
```

Compare each hash with the list. One candidate should match. Opening both images alone cannot make this distinction.

> The current baseline package contains later fixes. To attribute performance to an earlier version, use the exact historical revision recorded in PHASE3.md and the same input images.

### Compare with PhotoRec

This optional study pairs two readers on identical, read-only training or validation inputs. Prepare the pilot from Phase 2 first.

#### 01   Collect blind predictions

```bash
python -m benchmark.compare ../pilot ../compare3 --split validation
```

The comparison launches isolated readers under Bubblewrap. The baseline and PhotoRec receive the same volume, independent output areas and their runtime files. The manifest and original photos stay outside. PhotoRec uses its JPEG free-space configuration.

#### 02   Grade only after the readers exit

```bash
python -m benchmark.score ../pilot ../compare3 --split validation \
  > ../validation3.json
python -m json.tool ../validation3.json | head -50
```

The grader reads PhotoRec’s DFXML source ranges, records exact lengths and reconstructs the bytes from each declared extent. A valid full claim must be byte-identical at the correct header on an intact target. Missing source information is a grading failure.

#### 03   Stress the ordering assumptions

```bash
python -m benchmark.stress ../pilot ../stress3
python -m benchmark.compare ../stress3 ../stress3-runs
python -m benchmark.score ../stress3 ../stress3-runs > ../stress3.json
```

This extra workload uses training groups with uneven and shuffled fragments. Keep its outcomes distinct from the pilot validation result. The historical metrics are preserved under results/ and results/previous/.

#### What the published result supports

The revised reader recovered 270/270 surviving validation placements and returned 45 incomplete targets as prefixes. The same 45 source photos recur across seven layouts. That makes this a useful regression check with substantial dependence between rows.

> For an honest method comparison, keep the same engine settings and exact volume bytes. State the PhotoRec version, scanning mode, denominator and error counts alongside the headline rate.

### File directory

**[PHASE3.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/PHASE3.md)**<br>
Describes the carving heuristic, validation and stress layouts and the paired comparison commands.<br>
`GUIDE`

**[baseline/__init__.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/baseline/__init__.py)**<br>
Defines the blind JPEG baseline package that later readers also use for run discovery and decoder checks.<br>
`PACKAGE`

**[baseline/__main__.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/baseline/__main__.py)**<br>
Binds the volume and destination arguments to the baseline carver. Launch it through python -m baseline.<br>
`CLI  /  python -m baseline`

**[baseline/carve.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/baseline/carve.py)**<br>
Scans free clusters, builds and retries possible runs, tests joins and records copied extents. Includes later robustness improvements.<br>
`PYTHON  /  continuity, header_segments, scan_offset`

**[baseline/decoder.c](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/baseline/decoder.c)**<br>
Native libjpeg probe for partial and finished streams. Reports decoder viability and row discontinuities to the Python carver.<br>
`NATIVE CODE`

**[benchmark/compare.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/compare.py)**<br>
Launches isolated baseline and PhotoRec runs against the same input. Preserves the exact PhotoRec scan configuration.<br>
`ENTRY POINT  /  launch, run`

**[benchmark/score.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/score.py)**<br>
Checks the exported bytes and their declared source runs, interprets PhotoRec output and grades against the private reference.<br>
`ENTRY POINT  /  photorec, joins, verify_copy`

**[benchmark/stress.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/stress.py)**<br>
Creates uneven and shuffled fragment cases using the first three training groups. These cases remain development examples.<br>
`ENTRY POINT  /  build_stress`

**[test_phase3.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/test_phase3.py)**<br>
Covers the native decoder interface, physical range checks, blind carving, engine comparison and evaluator behaviour.<br>
`TEST  /  14 test functions`

**[results/previous/stress.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/previous/stress.json)**<br>
Original baseline before revision. Records uneven and shuffled cases built from earlier training groups.<br>
`RECORD`

**[results/previous/train.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/previous/train.json)**<br>
Original baseline before revision. Records training workloads and reader outcomes for development.<br>
`RECORD`

**[results/previous/validation.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/previous/validation.json)**<br>
Original baseline before revision. Records pilot validation placements, including incomplete controls.<br>
`RECORD`

**[results/stress.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/stress.json)**<br>
Revised baseline comparison. Records uneven and shuffled cases built from earlier training groups.<br>
`RECORD`

**[results/train.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/train.json)**<br>
Revised baseline comparison. Records training workloads and reader outcomes for development.<br>
`RECORD`

**[results/validation.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/validation.json)**<br>
Revised baseline comparison. Records pilot validation placements, including incomplete controls.<br>
`RECORD`

## Phase 3.5 · Robustness and generalization

### Remove easy boundary clues

Phase 3.5 checks what happens when the gaps contain other data, surviving pieces are shuffled or partially overwritten, and the photos come from other collections.

#### Why the original design struggled

A zero-filled gap offers an obvious boundary. In used storage, a JPEG run can be followed immediately by text, unrelated scan data or another image. An incorrect continuation can decode for a long time.

**Scan-aware cuts**<br>
Look for incompatible scan markers and sustained printable text. Respect JPEG byte stuffing, restart markers and parsed metadata so legal bytes are not casually split.

**Second attempt**<br>
Retry incomplete headers with larger available runs. Exclude already successful primary claims. Handle ambiguous endings and claims that compete for the same blocks.

**Damage control**<br>
Inspect decoder discontinuities and ambiguous joins. The conservative baseline can preserve just the first 4 KiB as a partial. Strong natural image edges can also trigger a rejection.

**Filesystem churn**<br>
Mix allocation, deletion, fragmentation and reuse. A reused header can leave no sensible starting point. This differs from simply inserting zeros.

#### What changed on the 40-photo Caltech evaluation

*Exact among intact placements increased from 81/178 to 156/178.*

Among 178 intact placements, exact recovery increased from 81 to 156. Across all complete claims, 15 of 96 were wrong before the changes and 1 of 157 afterwards. The remaining error involved shuffled fragments. Two previously recovered clean cases became partial.

> The other 102 of 280 placements were damaged or reused. Reporting only the intact rate hides these harder outcomes.

### Replay a robustness workload

Use the small regression tests first. The full build needs pinned archives and the benchmark isolation environment. Keep source photographs and answer keys private.

#### 01   Small local tests

```bash
python -m pytest -q test_phase35.py test_followup.py
```

#### 02   Supply the three archives for the optional build

**../sources35/pets.tgz**<br>
Oxford-IIIT Pet JPEG images. Used for development and later disjoint cohorts.

**../sources35/imagenette.tgz**<br>
Imagenette 320 edition. The exact variant matters for the archive hash.

**../sources35/caltech.zip**<br>
Caltech 101. The original evaluation and a separate 20-photo reserve had different roles. The reserve was subsequently used in Phase 7.

Use the archive addresses in PHASE35.md and follow the providers’ terms. The builder checks digests and screens duplicates. Renaming some other dataset will fail.

#### 03   Build and run one split

```bash
python -m benchmark.robust ../sources35 ../b35
python -m benchmark.robust_run ../b35 ../after-pets pets --jobs 4
python -m benchmark.robust_score ../b35 ../after-pets pets \
  > ../after-pets.json
```

Use corresponding split names and fresh output paths for further historical reproductions. Include missed headers, partial purity and wrong full claims when comparing methods.

#### Read the follow-up honestly

The independent release check recovered 432 of 434 intact placements from 80 new photos across eight layouts, compared with 397 before. After investigating the two misses a further patch recovered both on replay. Report 432/434 for the independent result.

> The follow-up directory preserves successive experiments. Use release-before and release-after for the frozen comparison, and post for the later regression. Avoid selecting the best number across rounds.

### File directory

**[PHASE35.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/PHASE35.md)**<br>
Reports the first robustness experiment, supported archives and results for clean, nonzero, shuffled and overwritten workloads.<br>
`GUIDE`

**[benchmark/churn.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/churn.py)**<br>
Simulates allocation pressure, unlinking, reuse and surviving fragments through NTFS operations.<br>
`PYTHON  /  workload`

**[benchmark/robust.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/robust.py)**<br>
Checks source archives, prepares distinct photo cohorts and constructs sealed robustness volumes with private ground truth.<br>
`ENTRY POINT  /  select, controlled, make_group`

**[benchmark/robust_run.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/robust_run.py)**<br>
Feeds a single split to isolated readers, one volume per process. Use --jobs to limit parallelism.<br>
`ENTRY POINT  /  run`

**[benchmark/robust_score.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/robust_score.py)**<br>
Checks exports against the secret target map, tracks damaged targets and counts correct, wrong, partial and absent outcomes.<br>
`ENTRY POINT  /  summary, evaluate`

**[benchmark/followup.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/followup.py)**<br>
Builds fresh Pet and Imagenette cohorts, applying exclusions from earlier rounds for the later boundary and conflict checks.<br>
`ENTRY POINT  /  exclusions, build`

**[test_phase35.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/test_phase35.py)**<br>
Tests the robustness changes on generated data, including the handling of residual data around signatures.<br>
`TEST  /  7 test functions`

**[test_followup.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/test_followup.py)**<br>
Preserves the later regression cases without requiring external photographs. Run after changing the carver or its retry logic.<br>
`TEST  /  14 test functions`

**[results/phase35/PROTOCOL.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/PROTOCOL.md)**<br>
Predeclared inputs, comparison rules and evaluation boundaries for the first nonzero-gap and overwrite study. Read before comparing archived results.<br>
`GUIDE`

**[results/phase35/after-caltech.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/after-caltech.json)**<br>
Revised boundary-aware reader measurements for Caltech 101 across the seven robustness layouts. Compare with the paired before file.<br>
`RECORD`

**[results/phase35/after-imagenette.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/after-imagenette.json)**<br>
Revised boundary-aware reader measurements for Imagenette across the seven robustness layouts. Compare with the paired before file.<br>
`RECORD`

**[results/phase35/after-pets.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/after-pets.json)**<br>
Revised boundary-aware reader measurements for Oxford-IIIT Pet across the seven robustness layouts. Compare with the paired before file.<br>
`RECORD`

**[results/phase35/audit-recheck.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/audit-recheck.json)**<br>
Historical audit rerun covering four-piece, missing, shuffled and residue cases. Compare against the original stress outcomes.<br>
`RECORD`

**[results/phase35/before-caltech.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/before-caltech.json)**<br>
Original baseline measurements for Caltech 101 across the seven robustness layouts. Compare with the paired after file.<br>
`RECORD`

**[results/phase35/before-imagenette.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/before-imagenette.json)**<br>
Original baseline measurements for Imagenette across the seven robustness layouts. Compare with the paired after file.<br>
`RECORD`

**[results/phase35/before-pets.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/before-pets.json)**<br>
Original baseline measurements for Oxford-IIIT Pet across the seven robustness layouts. Compare with the paired after file.<br>
`RECORD`

**[results/phase35/comparison.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/comparison.csv)**<br>
Paired before-and-after counts by collection and layout. Separate evaluation photos from development photos before quoting a rate.<br>
`TABLE`

**[results/phase35/followup/PROTOCOL.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/PROTOCOL.md)**<br>
Chronology of predeclared checks, exposed cases, revised safeguards and successive fresh cohorts.<br>
`GUIDE`

**[results/phase35/followup/README.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/README.md)**<br>
Overview of the 80-photo independent release check and later replay of the two misses. Contains the appropriate citation denominator.<br>
`GUIDE`

**[results/phase35/followup/check-after-imagenette.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/check-after-imagenette.json)**<br>
Safeguarded arm of the third, conflict-focused comparison for Imagenette. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/check-after-pets.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/check-after-pets.json)**<br>
Safeguarded arm of the third, conflict-focused comparison for Oxford-IIIT Pet. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/check-before-imagenette.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/check-before-imagenette.json)**<br>
Pre-change arm of the third, conflict-focused comparison for Imagenette. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/check-before-pets.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/check-before-pets.json)**<br>
Pre-change arm of the third, conflict-focused comparison for Oxford-IIIT Pet. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/conflict-seal.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/conflict-seal.json)**<br>
Third cohort manifest hashes, fixed for the competing-claim safeguard evaluation.<br>
`RECORD`

**[results/phase35/followup/corrected-imagenette.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/corrected-imagenette.json)**<br>
Metadata correction replay on the first follow-up examples for Imagenette. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/corrected-pets.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/corrected-pets.json)**<br>
Metadata correction replay on the first follow-up examples for Oxford-IIIT Pet. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/final-after-imagenette.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/final-after-imagenette.json)**<br>
Revised arm of the second frozen comparison for Imagenette. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/final-after-pets.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/final-after-pets.json)**<br>
Revised arm of the second frozen comparison for Oxford-IIIT Pet. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/final-before-imagenette.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/final-before-imagenette.json)**<br>
Earlier arm of the second frozen comparison for Imagenette. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/final-before-pets.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/final-before-pets.json)**<br>
Earlier arm of the second frozen comparison for Oxford-IIIT Pet. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/final-seal.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/final-seal.json)**<br>
Second cohort manifest hashes, fixed after the metadata correction.<br>
`RECORD`

**[results/phase35/followup/flowers-audit.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/flowers-audit.json)**<br>
Regression on the Flowers audit layouts, including missing pieces, shuffling and residue.<br>
`RECORD`

**[results/phase35/followup/guarded-imagenette.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/guarded-imagenette.json)**<br>
Conflict safeguard replay on previously examined cases for Imagenette. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/guarded-pets.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/guarded-pets.json)**<br>
Conflict safeguard replay on previously examined cases for Oxford-IIIT Pet. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/pilot-train.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/pilot-train.json)**<br>
Shipped-reader replay on the original training pilot to expose regressions in familiar layouts.<br>
`RECORD`

**[results/phase35/followup/pilot-validation.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/pilot-validation.json)**<br>
Shipped-reader replay on previously used validation photos. This is regression evidence.<br>
`RECORD`

**[results/phase35/followup/post-imagenette.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/post-imagenette.json)**<br>
Post-release retry fix on previously seen misses for Imagenette. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/post-pets.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/post-pets.json)**<br>
Post-release retry fix on previously seen misses for Oxford-IIIT Pet. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/reference-imagenette.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/reference-imagenette.json)**<br>
Original Phase 3.5 reader on the first follow-up cohort for Imagenette. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/reference-pets.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/reference-pets.json)**<br>
Original Phase 3.5 reader on the first follow-up cohort for Oxford-IIIT Pet. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/release-after-imagenette.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/release-after-imagenette.json)**<br>
Revised reader in the independent 432/434 release check for Imagenette. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/release-after-pets.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/release-after-pets.json)**<br>
Revised reader in the independent 432/434 release check for Oxford-IIIT Pet. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/release-before-imagenette.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/release-before-imagenette.json)**<br>
Reference arm of the independent release check for Imagenette. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/release-before-pets.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/release-before-pets.json)**<br>
Reference arm of the independent release check for Oxford-IIIT Pet. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/release-seal.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/release-seal.json)**<br>
Independent release manifest hashes. Use with release-before and release-after outcomes.<br>
`RECORD`

**[results/phase35/followup/revised-imagenette.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/revised-imagenette.json)**<br>
First revision on the initial follow-up cohort for Imagenette. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/revised-pets.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/revised-pets.json)**<br>
First revision on the initial follow-up cohort for Oxford-IIIT Pet. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/seal.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/seal.json)**<br>
Initial follow-up manifest hashes, fixing the input cohort for reference and revised runs.<br>
`RECORD`

**[results/phase35/followup/shipped-a-imagenette.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/shipped-a-imagenette.json)**<br>
Shipped-reader regression on the first follow-up cohort for Imagenette. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/shipped-a-pets.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/shipped-a-pets.json)**<br>
Shipped-reader regression on the first follow-up cohort for Oxford-IIIT Pet. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/shipped-b-imagenette.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/shipped-b-imagenette.json)**<br>
Shipped-reader regression on the second follow-up cohort for Imagenette. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/shipped-b-pets.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/shipped-b-pets.json)**<br>
Shipped-reader regression on the second follow-up cohort for Oxford-IIIT Pet. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/shipped-c-imagenette.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/shipped-c-imagenette.json)**<br>
Shipped-reader regression on the third follow-up cohort for Imagenette. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/shipped-c-pets.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/shipped-c-pets.json)**<br>
Shipped-reader regression on the third follow-up cohort for Oxford-IIIT Pet. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/shipped-old-caltech.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/shipped-old-caltech.json)**<br>
Shipped reader on the earlier robustness cohort for Caltech 101. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/shipped-old-imagenette.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/shipped-old-imagenette.json)**<br>
Shipped reader on the earlier robustness cohort for Imagenette. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/shipped-old-pets.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/shipped-old-pets.json)**<br>
Shipped reader on the earlier robustness cohort for Oxford-IIIT Pet. Includes full, partial and missing outcomes by layout.<br>
`RECORD`

**[results/phase35/followup/summary.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/followup/summary.csv)**<br>
Counts by reader version, cohort and scenario across the follow-up rounds, including intact, damaged and missing results.<br>
`TABLE`

**[results/phase35/reused-validation.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/reused-validation.json)**<br>
Regression on previously examined pilot validation photos. Use to check prior behaviour, never as new independent evidence.<br>
`RECORD`

**[results/phase35/seal.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase35/seal.json)**<br>
Manifest digests identifying the exact inputs for the first nonzero-gap and overwrite study. A rebuilt cohort can have a different seal.<br>
`RECORD`

## Phase 4 · Graph ranking and false recoveries

### Rank possible fragment joins

Phase 4 asks which surviving run should come next. A graph neural network (GNN) estimates the usefulness of possible moves. Search and verification still decide what can be exported.

*From A, one branch takes B to a stop. Another takes C to a possible ending at D.*

#### From disk to a ranked action list

**Node**<br>
A contiguous run of available bytes. Length, header and ending flags, byte histogram, entropy, stuffing and restart markers describe its content.

**Directed edge**<br>
A possible continuation. Direction matters. Consider gap, relative lengths, distribution differences and evidence at the proposed boundary. A target can have several incoming edges.

**Stop**<br>
An explicit action competes with successor links. A stop score cannot create a missing JPEG end marker. Search may end an unproductive branch.

**Supervision**<br>
The offline data builder aligns the blind graph with private cluster maps to label successors. Header identifiers and private originals are excluded from the model’s input evidence.

**Inference**<br>
Portable numeric weights score actions on the CPU. Every candidate still faces the decoder and physical consistency checks. If the true continuation was absent from the graph, its rank cannot rescue the path.

#### A simple distinction

Imagine a correct first piece A, a nearby piece B from another photo and a farther piece C. A local seam may favour B even when only C has a plausible continuation. A directed message can carry information about what happens after C.

> Measure candidate availability, ranking given availability and complete file recovery separately. Each can fail for a different reason.

### 4.1   Compare the two models

The updated prefix ranker looks at decoder evidence for a partial JPEG and uses information from feasible future transitions.

#### 01   Run the historical and prefix readers

```bash
python -m phase4.reader ../lab8/example.img ../gnn4 --method gnn
python -m phase4.prefix_reader ../lab8/example.img ../prefix41 \
  --method prefix
ls ../gnn4 ../prefix41
```

Both outputs contain report.json, actions.npz and provisional exports. On the generated fixture both produced two full candidates and a prefix. Use the lab’s original digest list to catch the mixed file.

#### 02   Inspect the numerical arrays without fitting

```bash
python - <<'PY'
import numpy as np
with np.load('../prefix41/actions.npz', allow_pickle=False) as a:
    for k in a.files:
        print(k, a[k].shape, a[k].dtype)
PY
```

The prefix and local models see the same per-link features. Only the graph version passes messages from possible future moves. Seeds 42, 43 and 44 give three checkpoints per neural family. Do not overwrite these files during training.

#### 03   Read the generalization result

**Matched layouts**<br>
On eight comparable layouts the top-1 training-to-fresh gap fell from 7.00 to 0.53 percentage points. The revised interval was −0.92 to 2.08 points. This is conditional on the evaluated collections.

**All ten layouts**<br>
The prefix GNN ranked the correct available successor first 91.89% of the time versus 78.50% for the local MLP. On intact files they recovered 1,763 and 1,762 out of 1,779 respectively.

> The file-recall difference was 0.06 percentage points with a 95% interval of −0.17 to 0.28. More accurate ranking did not establish superior whole-file recall.

### 4.2   Withhold disputed files

Two false recoveries exposed different gaps in the acceptance rules. Both errors could survive ordinary JPEG decoding.

#### Failure A  /  damaged metadata

An overwrite changed 509 bytes in the APP1 segment of a Pet photo. The length and decoded pixels stayed identical. The corruption broke the XML in its standard XMP packet. The revised rule inspects that packet before export.

**What to inspect**<br>
Look for invalid_xmp in the report and inspect the packet offset. When the packet starts inside the first cluster, the reader can reject even a prefix.

**Boundary**<br>
This rule covers standard XMP packets. It does not certify every field in EXIF, extended XMP or arbitrary application data.

#### Failure B  /  a competing header

A shorter JPEG assembled fragments from other images. A different unresolved header had a stronger feasible claim on a disputed piece. The rule compares physical clusters and relative link evidence, including Stop.

**What to inspect**<br>
Look for competing_header and the disputed location. A newly unresolved claim can trigger another check. A lower scoring alternative is insufficient by itself.

**Trade-off**<br>
Both known wrong full files became correct 4 KiB prefixes on replay. A separate fresh comparison lost one correct intact file, from 621 to 620 of 640.

#### Run the regression tests

```bash
python -m pytest -q -rs test_phase4.py test_acceptance.py
```

Install the development dependencies in the reference chapter to include the training checks. The safeguards themselves are implemented in phase4/acceptance.py and are reused downstream.

> If useful bytes are withheld, preserve the rejection evidence. Removing the guard to increase the number of JPEGs would reintroduce the very failures this test records.

### Reproduce prefix training

Optional research route. Start with the development environment and authorized training graphs. Ordinary Studio use loads the existing checkpoints and skips this process.

#### 01   Select the proper input

A prepared private graphs41 folder contains the development splits. For a rebuild you need the pilot, b35, the four chronological follow-up cohorts, data4 and approved archives. Follow PHASE4.md for the original training study and results/phase41/REPRODUCE.md for the prefix study.

#### 02   Build only if the graphs are missing

The sample paths a, b, c and release denote entire earlier cohort directories. They cannot be replaced by the public summary JSON files. Do not supply reserve photos as training data.

```bash
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -m phase4.data ../pilot ../b35 ../data4 ../graphs41 \
  --augment ../a ../b ../c ../release --context
```

#### 03   Train to a fresh location

```bash
python -m phase4.prefix_train ../graphs41 ../weights41
```

Both arms train on the same development graphs, labels, seeds and validation procedure. The directed message step is the key experimental difference. Keep the fitted weights and training.json outside the pinned release.

#### 04   Evaluate as a separate experiment

**Before scoring**<br>
Use phase4.holdout with the exclusions in REPRODUCE.md. Copy the new weights, training metadata and holdout seal to a fresh replica directory. Run prefix_eval on validation, then prefix_freeze.

**After freezing**<br>
Run prefix_eval on the holdout and transfer data separately. Build paired comparisons using prefix_report. Preserve warnings, missing true links and errors as well as successes.

> A change inspired by holdout failures requires a new independent group for confirmation. Re-running an old split after a fix is a regression check.

### File directory

**[PHASE4.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/PHASE4.md)**<br>
Entry point for the first GNN study, training dependencies, data builds, model selection and initial evaluation commands.<br>
`GUIDE`

**[requirements-ml.txt](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/requirements-ml.txt)**<br>
Extends the core dependencies with NumPy, scikit-learn, PyTorch and PyTorch Geometric for development and training.<br>
`DEPENDENCIES`

**[phase4/__init__.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/__init__.py)**<br>
Declares the directed fragment-ranking package. Training, graph export and portable inference have separate modules.<br>
`PACKAGE`

**[phase4/graph.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/graph.py)**<br>
Creates the bounded graph of runs and candidate actions from image bytes. Defines the node and edge feature schema without labels.<br>
`ENTRY POINT  /  ranges, histogram, describe`

**[phase4/context.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/context.py)**<br>
Computes decoder evidence for proposed JPEG prefixes on existing action lists. Supplies additional context for Phase 4.1.<br>
`ENTRY POINT  /  enrich, contextual`

**[phase4/data.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/data.py)**<br>
Builds labelled training examples from private cluster maps after blind graph construction. The reader must never receive these labels.<br>
`ENTRY POINT  /  volumes, labels, isolated`

**[phase4/splits.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/splits.py)**<br>
Checks provenance and duplicate examples and enforces separation between development partitions before fitting.<br>
`PYTHON  /  validate_index, unique_examples, separate`

**[phase4/fixtures.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/fixtures.py)**<br>
Builds the harder scatter development layouts and distinct original Phase 4 evaluation fixtures with exclusions.<br>
`ENTRY POINT  /  scattered, verify_groups, groups`

**[phase4/train.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/train.py)**<br>
Trains the original action rankers from grouped examples, including the neural and simpler comparison models.<br>
`ENTRY POINT  /  Directed, Ranker, loss`

**[phase4/scoring.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/scoring.py)**<br>
Loads numeric arrays and computes original model scores on CPU. Deployment can use the checkpoints without training packages.<br>
`PYTHON  /  inputs, mean_by_index, neural`

**[phase4/reader.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/reader.py)**<br>
Runs the original graph inference and search against a small volume. Applies later final checks when exporting candidates.<br>
`ENTRY POINT  /  predict, search, extent_key`

**[phase4/freeze.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/freeze.py)**<br>
Compares development trials using validation evidence and records the selected parameters and hashes before final scoring.<br>
`ENTRY POINT  /  quality, collect, dev_scores`

**[phase4/evaluate.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/evaluate.py)**<br>
Pairs reader arms on the same volumes, isolates them from labels and passes exported decisions to offline evaluation.<br>
`ENTRY POINT  /  one, check, ratio`

**[phase4/report.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/report.py)**<br>
Turns saved scores into the first Phase 4 tables. It does not perform another training or inference pass.<br>
`ENTRY POINT  /  source, summaries, diagnose`

**[phase4/holdout.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/holdout.py)**<br>
Defines the fresh prefix-ranking comparison cohort and seals exclusions so later model choices cannot silently change the sample.<br>
`ENTRY POINT  /  build, cohort`

**[phase4/prefix_train.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/prefix_train.py)**<br>
Fits matching local and directed prefix rankers under the same training schedule, split and seeds.<br>
`ENTRY POINT  /  PrefixRanker, convert, batches`

**[phase4/prefix_score.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/prefix_score.py)**<br>
Defines the prefix feature order, model seeds and portable forward pass. The Studio JavaScript implements the same scoring calculation.<br>
`PYTHON  /  features, forward, predict`

**[phase4/prefix_reader.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/prefix_reader.py)**<br>
Runs the revised prefix model or matched alternatives to generate candidate files, action arrays and a report.<br>
`ENTRY POINT  /  heuristic, recover`

**[phase4/prefix_freeze.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/prefix_freeze.py)**<br>
Pins the inputs, weights and validation evidence for the prefix comparison before opening the new cohort.<br>
`ENTRY POINT  /  lock`

**[phase4/prefix_eval.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/prefix_eval.py)**<br>
Runs paired prefix readers on shared blind graphs for validation, new photos and transfer workloads.<br>
`ENTRY POINT  /  one, results, verify`

**[phase4/prefix_report.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/prefix_report.py)**<br>
Recomputes grouped rank and file-level comparisons, including paired uncertainty, from saved evaluation output.<br>
`ENTRY POINT  /  source, matched, aggregate`

**[phase4/acceptance.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/acceptance.py)**<br>
Checks malformed standard XMP and competing physical claims. Shared with later search code before exporting complete candidates.<br>
`PYTHON  /  invalid_xmp, withheld`

**[phase4/acceptance_eval.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/acceptance_eval.py)**<br>
Builds or scores the Phase 4.2 replay and fresh cohort to measure the effect of the extra safeguards.<br>
`ENTRY POINT  /  build, score`

**[phase4/acceptance_report.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase4/acceptance_report.py)**<br>
Constructs the paired before-and-after table for the safeguards, including correct files lost as well as prevented errors.<br>
`ENTRY POINT  /  index, compare`

**[test_phase4.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/test_phase4.py)**<br>
Checks blind graphs, offline labels, training separation and portable inference. Some tests use the development dependencies.<br>
`TEST  /  20 test functions`

**[test_acceptance.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/test_acceptance.py)**<br>
Reproduces metadata damage and competing-fragment failures on controlled examples without storing evaluation photos.<br>
`TEST  /  9 test functions`

**[results/phase4/PROTOCOL.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/PROTOCOL.md)**<br>
Predeclared inputs, comparison rules and evaluation boundaries for the original graph ranking comparison. Read before comparing archived results.<br>
`GUIDE`

**[results/phase4/README.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/README.md)**<br>
Interpretation, measured outcomes and limitations of the original graph ranking comparison. Follow its links to the corresponding tables and protocol.<br>
`GUIDE`

**[results/phase4/candidates.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/candidates.json)**<br>
Per-instance candidate evidence indexed by opaque identifiers. Useful for tracing first-study ranking and candidate coverage.<br>
`RECORD`

**[results/phase4/expanded-training.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/expanded-training.json)**<br>
Training logs from the enlarged development graph set. Compare against initial-training before checking selection.<br>
`RECORD`

**[results/phase4/failures.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/failures.json)**<br>
Breakdown of missed reconstructions by reader arm. Use it to distinguish graph availability from downstream search issues.<br>
`RECORD`

**[results/phase4/freeze.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/freeze.json)**<br>
Pins the selected models, graph indexes, scoring revision and evaluation seal used before opening the final split.<br>
`RECORD`

**[results/phase4/fresh.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/fresh.csv)**<br>
Original graph-reader outcomes by workload and method on previously unused photos. Use for the 509/512 result.<br>
`TABLE`

**[results/phase4/initial-training.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/initial-training.json)**<br>
Model-fitting record for the original development set. Compare seeds and controls with the expanded study.<br>
`RECORD`

**[results/phase4/matched.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/matched.json)**<br>
Ranking comparison for corresponding layouts and sources across training, validation and fresh cases.<br>
`RECORD`

**[results/phase4/models/boost42.npz](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/models/boost42.npz)**<br>
Boosted baseline, seed 42. Numeric checkpoint loaded by the corresponding portable scorer. Keep this separate from other model families.<br>
`MODEL`

**[results/phase4/models/gnn42.npz](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/models/gnn42.npz)**<br>
Original GNN, seed 42. Numeric checkpoint loaded by the corresponding portable scorer. Keep this separate from other model families.<br>
`MODEL`

**[results/phase4/models/gnn43.npz](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/models/gnn43.npz)**<br>
Original GNN, seed 43. Numeric checkpoint loaded by the corresponding portable scorer. Keep this separate from other model families.<br>
`MODEL`

**[results/phase4/models/gnn44.npz](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/models/gnn44.npz)**<br>
Original GNN, seed 44. Numeric checkpoint loaded by the corresponding portable scorer. Keep this separate from other model families.<br>
`MODEL`

**[results/phase4/models/mlp42.npz](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/models/mlp42.npz)**<br>
Original multilayer perceptron, seed 42. Numeric checkpoint loaded by the corresponding portable scorer. Keep this separate from other model families.<br>
`MODEL`

**[results/phase4/models/mlp43.npz](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/models/mlp43.npz)**<br>
Original multilayer perceptron, seed 43. Numeric checkpoint loaded by the corresponding portable scorer. Keep this separate from other model families.<br>
`MODEL`

**[results/phase4/models/mlp44.npz](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/models/mlp44.npz)**<br>
Original multilayer perceptron, seed 44. Numeric checkpoint loaded by the corresponding portable scorer. Keep this separate from other model families.<br>
`MODEL`

**[results/phase4/paired.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/paired.json)**<br>
Paired differences between the graph method and comparison arms on the same evaluation groups.<br>
`RECORD`

**[results/phase4/retrieval.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/retrieval.json)**<br>
Summarizes candidate availability for the original and expanded graph sets before ranking is considered.<br>
`RECORD`

**[results/phase4/seal.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/seal.json)**<br>
Manifest digests identifying the exact inputs for the original graph ranking comparison. A rebuilt cohort can have a different seal.<br>
`RECORD`

**[results/phase4/selection.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/selection.json)**<br>
Validation decision, selected training condition and corresponding ranking statistics. Check it before interpreting fresh results.<br>
`RECORD`

**[results/phase4/validation.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase4/validation.csv)**<br>
Validation measurements for original model configurations. These data informed method selection.<br>
`TABLE`

**[results/phase41/PROTOCOL.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase41/PROTOCOL.md)**<br>
Predeclared inputs, comparison rules and evaluation boundaries for the prefix GNN and matched controls. Read before comparing archived results.<br>
`GUIDE`

**[results/phase41/README.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase41/README.md)**<br>
Interpretation, measured outcomes and limitations of the prefix GNN and matched controls. Follow its links to the corresponding tables and protocol.<br>
`GUIDE`

**[results/phase41/REPRODUCE.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase41/REPRODUCE.md)**<br>
Ordered commands for graph generation, matched training, validation, freezing and the two prefix evaluation routes.<br>
`GUIDE`

**[results/phase41/by_position.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase41/by_position.json)**<br>
Breaks ranking evidence down by position in the fragmented sequence. Later joins can have different difficulty.<br>
`RECORD`

**[results/phase41/dev.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase41/dev.csv)**<br>
Per-slice development measurements for the revised scorer and controls. Keep distinct from new-photo test results.<br>
`TABLE`

**[results/phase41/fresh.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase41/fresh.csv)**<br>
Fresh ten-layout comparison. Locate the 1,779 intact denominator and contrast ranking with exact file recall.<br>
`TABLE`

**[results/phase41/intervals.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase41/intervals.json)**<br>
Group-aware uncertainty for prefix GNN differences against the original scorer, fixed rule and matched local model.<br>
`RECORD`

**[results/phase41/lock.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase41/lock.json)**<br>
Records the precise model arrays, source references, seeds, graph indexes and cohort seal used for the prefix study.<br>
`RECORD`

**[results/phase41/matched.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase41/matched.json)**<br>
Matched eight-layout training and fresh ranking gap. This is the source for the reported 0.53 percentage point difference.<br>
`RECORD`

**[results/phase41/models/local42.npz](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase41/models/local42.npz)**<br>
Edge-local MLP control for the prefix comparison, seed 42. Numeric checkpoint loaded by the corresponding portable scorer. Keep this separate from other model families.<br>
`MODEL`

**[results/phase41/models/local43.npz](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase41/models/local43.npz)**<br>
Edge-local MLP control for the prefix comparison, seed 43. Numeric checkpoint loaded by the corresponding portable scorer. Keep this separate from other model families.<br>
`MODEL`

**[results/phase41/models/local44.npz](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase41/models/local44.npz)**<br>
Edge-local MLP control for the prefix comparison, seed 44. Numeric checkpoint loaded by the corresponding portable scorer. Keep this separate from other model families.<br>
`MODEL`

**[results/phase41/models/prefix42.npz](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase41/models/prefix42.npz)**<br>
Deployed prefix GNN ensemble member, seed 42. Used by the Phase 5 beam reader, the integrated review pipeline and Studio.<br>
`MODEL`

**[results/phase41/models/prefix43.npz](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase41/models/prefix43.npz)**<br>
Deployed prefix GNN ensemble member, seed 43. Used by the Phase 5 beam reader, the integrated review pipeline and Studio.<br>
`MODEL`

**[results/phase41/models/prefix44.npz](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase41/models/prefix44.npz)**<br>
Deployed prefix GNN ensemble member, seed 44. Used by the Phase 5 beam reader, the integrated review pipeline and Studio.<br>
`MODEL`

**[results/phase41/seal.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase41/seal.json)**<br>
Manifest digests identifying the exact inputs for the prefix GNN and matched controls. A rebuilt cohort can have a different seal.<br>
`RECORD`

**[results/phase41/training.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase41/training.json)**<br>
Learning records for the three local models and three prefix GNN fits under their shared schedule.<br>
`RECORD`

**[results/phase41/training_counts.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase41/training_counts.json)**<br>
Training action statistics per scorer used to assess ranking on examples seen in development.<br>
`RECORD`

**[results/phase41/transfer.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase41/transfer.csv)**<br>
Compares prefix scoring and alternatives on earlier robustness workloads. Treat it as a separate transfer diagnostic.<br>
`TABLE`

**[results/phase41/validation.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase41/validation.json)**<br>
Aggregates validation statistics for all prefix comparison arms before evaluation.<br>
`RECORD`

**[results/phase42/PROTOCOL.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase42/PROTOCOL.md)**<br>
Predeclared inputs, comparison rules and evaluation boundaries for the metadata and conflict safeguards. Read before comparing archived results.<br>
`GUIDE`

**[results/phase42/README.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase42/README.md)**<br>
Interpretation, measured outcomes and limitations of the metadata and conflict safeguards. Follow its links to the corresponding tables and protocol.<br>
`GUIDE`

**[results/phase42/comparison.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase42/comparison.csv)**<br>
Paired old and revised guard results. Inspect both incorrect outputs prevented and intact files withheld.<br>
`TABLE`

**[results/phase42/seal.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase42/seal.json)**<br>
Manifest digests identifying the exact inputs for the metadata and conflict safeguards. A rebuilt cohort can have a different seal.<br>
`RECORD`

## Phase 5 · Search and solver comparison

### Search across possible paths

Phase 5 tests ways to choose a whole ordered sequence of fragments under the same limits. It reuses the Phase 4.1 prefix scores.

#### What happens on one header

Start a path at a discovered JPEG header. For each proposed successor, test physical overlap, file size and decoder state. Score admissible moves, preserve promising prefixes and allow a stop. A completed path still has to pass the final export checks.

**Greedy**<br>
Always follow the highest-scoring feasible successor. This can fail when the best local choice leads to a dead end.

**Beam**<br>
Keep up to four live paths at each depth. This is the normal reader’s fixed-call strategy.

**Annealing**<br>
Change a priority bit. A temperature schedule sometimes admits a worse choice so another path can be explored.

**Genetic**<br>
Retain strong priority sequences, mix parent bits and mutate. Score the resulting paths using the shared evaluator.

**Quantum-inspired**<br>
Use real-valued amplitude pairs to sample decisions and rotate toward good solutions. QIEA runs on a conventional CPU. No quantum processor is required.

#### What the budgets mean

The default call budget is 512 scored prefixes per header, shared between passes. The time option allows 75 ms for the search. Graph generation, model inference and export add costs. A decoder operation in progress can finish after a deadline.

#### Reference comparison

The original fixed-call beam arm recovered 936/962 intact targets on 240 new photos. The equal-time arm recovered 935. The quantum-inspired arm trailed beam by 4.44 points under equal time. Present the negative result alongside the positive one.

> The current CLI adds a separate beam confirmation pass to alternative solvers. The original comparison and the later guarded reader answer different experimental questions.

### 5.1   Compare two searches

Run beam and a seeded alternative on exactly the same generated volume. Use the stored results for a historical, independent solver comparison.

#### 01   Try both configurations

```bash
python -m phase5.reader ../lab8/example.img ../beam5 \
  --method beam --regime calls
python -m phase5.reader ../lab8/example.img ../qiea5 \
  --method qiea --regime calls --seed 42
```

Other methods are greedy, anneal and genetic. Use --regime time for time budgets, --calls or --ms for custom limits. The --method all option creates 23 configurations and requires a filesystem with hard-link support.

#### 02   Compare the two reports

```bash
python - <<'PY'
from pathlib import Path
import json
for d in ('beam5','qiea5'):
    r = json.loads((Path('..') / d / 'report.json').read_text())
    print(d, [(x['header'], x['status']) for x in r['outputs']])
PY
```

Compare extents and lengths, then check hashes against the lab inventory. Equivalent contiguous paths are merged before judging ambiguity. Two different paths that spell the same physical bytes should not produce fake competition.

#### 03   Recheck the public statistics

```bash
python -m phase5.recheck
python -m pytest -q test_phase5.py test_phase51.py
```

The public recheck verifies 16 paired intervals. The revised fixed-call method recovered 940/962 on the earlier replay and 307/322 on the later 80-photo confirmation. Keep the two cohorts separate.

> A confirmation pass can block a solver’s correct choice if beam cannot confirm it. Agreement among solvers sharing this guard is dependent evidence. It cannot establish that the disk bytes were uncorrupted.

### File directory

**[PHASE5.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/PHASE5.md)**<br>
Lists the five search methods, default limits and the original comparison protocol. Read the 5.1 audit for current behaviour.<br>
`GUIDE`

**[phase5/__init__.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase5/__init__.py)**<br>
Declares the package that searches over the frozen prefix model’s candidate graph.<br>
`PACKAGE`

**[phase5/search.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase5/search.py)**<br>
Implements the shared search tree, feasible prefixes, stopping and scoring budgets for beam, greedy and randomized methods.<br>
`PYTHON  /  Exhausted, Budget, State`

**[phase5/reader.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase5/reader.py)**<br>
Loads pinned graph checkpoints, executes selected solvers and verifies ranges before export. Current alternatives also face beam confirmation.<br>
`ENTRY POINT  /  finalists, choose, approved`

**[phase5/evidence.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase5/evidence.py)**<br>
Defines the label-free candidate evidence passed to later confidence work. Keeps identifiers separate from quantitative inputs.<br>
`PYTHON  /  candidates`

**[phase5/fixtures.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase5/fixtures.py)**<br>
Builds a fresh photo cohort with earlier uses excluded. Also supplies history reconstruction to later evaluation builders.<br>
`ENTRY POINT  /  damaged, history, build`

**[phase5/evaluate.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase5/evaluate.py)**<br>
Schedules isolated reader runs and checks each output against original bytes with the scoring process.<br>
`ENTRY POINT  /  validate_report, run, evaluate`

**[phase5/familiar.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase5/familiar.py)**<br>
Applies new layouts to known training groups as a memorization check. Compare against fresh groups under matching conditions.<br>
`ENTRY POINT  /  familiar, run`

**[phase5/tiny.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase5/tiny.py)**<br>
Creates small graphs with independently calculable optima so search quality can be measured apart from disk recovery.<br>
`ENTRY POINT  /  instance, oracle, trial`

**[phase5/report.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase5/report.py)**<br>
Groups paired solver outcomes across layouts and seeds. Produces the comparison tables without treating repeats as new photos.<br>
`ENTRY POINT  /  write, breakdown, aggregate`

**[phase5/recheck.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase5/recheck.py)**<br>
Validates paired intervals from published group totals. No private photographs or full image builds are needed.<br>
`ENTRY POINT  /  check`

**[phase5/audit.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase5/audit.py)**<br>
Compares the original trial with guarded replay and the later confirmation cohort. Used to quantify changes after the search fixes.<br>
`ENTRY POINT  /  confirmation, audit`

**[benchmark/phase5_regression.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/benchmark/phase5_regression.py)**<br>
Replays the two historical false completes and checks the behaviour of all Phase 5 export configurations.<br>
`ENTRY POINT  /  check, replay`

**[test_phase5.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/test_phase5.py)**<br>
Checks small-graph solutions, solver budgets, physical constraints and stopping behaviour.<br>
`TEST  /  12 test functions`

**[test_phase51.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/test_phase51.py)**<br>
Tests guarded exports, reporting consistency and the integrity of paired evaluation cohorts.<br>
`TEST  /  9 test functions`

**[results/phase5/PROTOCOL.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase5/PROTOCOL.md)**<br>
Predeclared inputs, comparison rules and evaluation boundaries for budgeted solver comparisons. Read before comparing archived results.<br>
`GUIDE`

**[results/phase5/README.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase5/README.md)**<br>
Interpretation, measured outcomes and limitations of budgeted solver comparisons. Follow its links to the corresponding tables and protocol.<br>
`GUIDE`

**[results/phase5/by_layout.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase5/by_layout.csv)**<br>
Disaggregates solver outcomes by layout so a difficult fragmentation pattern is visible behind aggregate results.<br>
`TABLE`

**[results/phase5/fresh.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase5/fresh.csv)**<br>
Full fresh solver study grouped by method, budget and seed. Use this historical table for independent solver comparisons.<br>
`TABLE`

**[results/phase5/groups.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase5/groups.csv)**<br>
Anonymous counts per photo group and solver configuration. Input to the public paired-interval checker.<br>
`TABLE`

**[results/phase5/memorization.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase5/memorization.csv)**<br>
Compares known training photos on new layouts with the fresh cohort to examine memorization.<br>
`TABLE`

**[results/phase5/paired.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase5/paired.csv)**<br>
Paired solver differences and uncertainty. Use in conjunction with groups.csv and phase5.recheck.<br>
`TABLE`

**[results/phase5/regressions.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase5/regressions.json)**<br>
Records how the two earlier false-complete cases behaved across the solver configurations.<br>
`RECORD`

**[results/phase5/seal.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase5/seal.json)**<br>
Manifest digests identifying the exact inputs for budgeted solver comparisons. A rebuilt cohort can have a different seal.<br>
`RECORD`

**[results/phase5/tiny.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase5/tiny.csv)**<br>
Comparison with a known optimum on small controlled graphs. Measures search independently from the disk fixtures.<br>
`TABLE`

**[results/phase5/validation.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase5/validation.csv)**<br>
Development workload outcomes for solver and budget configurations before the fresh comparison.<br>
`TABLE`

**[results/phase51/PROTOCOL.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase51/PROTOCOL.md)**<br>
Predeclared inputs, comparison rules and evaluation boundaries for beam confirmation and the solver audit. Read before comparing archived results.<br>
`GUIDE`

**[results/phase51/README.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase51/README.md)**<br>
Interpretation, measured outcomes and limitations of beam confirmation and the solver audit. Follow its links to the corresponding tables and protocol.<br>
`GUIDE`

**[results/phase51/confirmation.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase51/confirmation.json)**<br>
Manifest hashes for the later independent confirmation cohort. Identifies the exact scheduled test volumes.<br>
`RECORD`

**[results/phase51/default.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase51/default.csv)**<br>
Results by workload for the default guarded beam on 80 new photos, including lost headers and partial outcomes.<br>
`TABLE`

**[results/phase51/replay.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase51/replay.csv)**<br>
Compares guarded and original configurations on previously scored inputs. This is the 940/962 replay, distinct from confirmation.<br>
`TABLE`

## Phase 6 · Review, verification and ranges

### Review a candidate safely

Phase 6 separates finding a plausible JPEG from deciding whether the recovered bytes are trustworthy. Use this reader for ordinary inspection.

#### Two levels of status in report.json

A nested beam record describes search. Its status may be complete even when the top-level output is review or rejected. Use outputs[].status and outputs[].reason for the final decision.

**review**<br>
Full candidate awaiting evidence. Files live in review/ with the .candidate extension. An unverified preview can still contain the wrong bytes.

**complete**<br>
An eligible full output matched the supplied trusted reference. In the integrated reader look in complete/ for the JPEG. A match does not establish ownership or the original name.

**partial**<br>
The blind reader may retain a first-cluster prefix. Indexed mode can save multiple independently matching ranges. Keep filename, offsets and gaps together.

**rejected**<br>
The reader withheld output. Inspect the reason, attempted extents and any conflict data. A mismatch can also arise when the inventory is incomplete.

#### Rebuild the original exercise

```bash
python -m phase6.demo ../six
python -m pytest -q test_phase6.py test_phase61.py
```

Open ../six/Q_Recover_Phase6_Demo.html. Compare review/index.html and checked/index.html. Filter by status, search for a header or checksum and switch decimal and hexadecimal display. Select a run to find the source range.

#### What to keep

Store report.json, actions.npz, the HTML viewer and output subdirectories together. The HTML contains previews and metadata. Treat this folder as sensitive even after removing exported JPEGs.

> Never rename a .candidate or .partial file to .jpg as a way of approving it. A changed extension supplies no new evidence.

### Read a report byte by byte

Worked example from the generated split photograph. Your own header and source hashes can differ if the fixture changes.

*12,288 bytes starting at 49,152 come before 56,555 bytes starting at 757,760.*

#### Interpret the fields

**header**<br>
49,152 decimal equals 0xc000. This is the starting byte offset in the volume. The corresponding generated filename is 00000000c000.jpg in complete/.

**extents**<br>
Each pair means physical start and byte count. Read 12,288 bytes from 49,152, followed by 56,555 bytes from 757,760. The logical file contains 68,843 bytes.

**sha256**<br>
Digest of the exported bytes. Compare it to the trusted original. The source_sha256 at report level covers the entire volume instead.

**threshold**<br>
The frozen value is null. The study estimate reflects the old workload mix. It does not permit automatic blind approval.

#### Independently reconstruct the verified example

```bash
python - <<'PY'
import hashlib, json
from pathlib import Path
lab = Path('../lab8')
img = (lab / 'example.img').read_bytes()
r = json.loads((lab / 'checked/report.json').read_text())
row = next(x for x in r['outputs'] if x['status'] == 'complete')
b = b''.join(img[s:s+n] for s,n in row['extents'])
assert b == (lab / 'checked' / row['name']).read_bytes()
assert hashlib.sha256(b).hexdigest() in (lab / 'trusted.txt').read_text().split()
print(len(b), 'verified bytes')
PY
```

> Run this snippet only on the supplied lab. It reads the volume into memory. The first assertion tests provenance. The second tests identity against the independent lab list.

### 6.1   Supply trusted evidence

Select a verification route based on what existed before the loss. Never build the reference from an unverified recovery.

#### Option A  /  whole-file digests

Use one 64-character hexadecimal SHA-256 value per line, without filenames, headings or blank lines. The exercise’s trusted.txt already has that format. For independent intact originals you control, the following template creates a separate list.

```bash
sha256sum ../originals/*.jpg | cut -d ' ' -f 1 > ../known.txt
python -m phase6.reader ../volume.img ../whole6 \
  --known-sha256 ../known.txt
```

The reader discards unmatched full candidates. An incomplete list can discard legitimate unknown files. Use a separate blind run if review of unknown files is important.

#### Option B  /  a trusted block index

```bash
python -m phase6.demo_blocks ../blocks6
python -m phase6.catalog ../known6.json ../blocks6/original-*.jpg
python -m phase6.reader ../blocks6/example.img ../ranges6 \
  --block-index ../known6.json
```

The generator supplies known intact synthetic originals. The catalog records length, whole-file hash and digests of 512-byte ranges. Open ../blocks6/Q_Recover_Phase61_Demo.html, then inspect ../ranges6/index.html.

#### What a verified gap means

For a localized mismatch, the reader requires a unique equal-length reference, at least 75% of blocks matching, two distinct matching digests and only one or two adjacent bad blocks. Check parts[] for file_offset and extents. Check gaps[] for omitted bytes.

The damaged example loses 512 bytes from logical offset 6,144 through 6,655 inclusive. One range ends before the gap. The next begins at 6,656. Use the recorded offsets. Concatenating these ranges would shift every subsequent byte.

> Use one of --known-sha256, --block-index, --compare-image or --read-set per invocation. Run --deep separately from either trusted inventory. An unmatched sector has no authenticated replacement in a single damaged image.

### Why confidence cannot approve files

The confidence study asks whether a whole-file estimate can safely automate acceptance. Its answer governs how the viewer behaves.

#### From a solver run to a policy

**Collect**<br>
Freeze the beam method first. Gather label-free features such as path cost, margin, run count, stop evidence and seam discontinuities. Only an outside evaluator compares the proposed file with original bytes.

**Fit**<br>
Use development groups to compare low-capacity estimators. Standardize features using fitted statistics. Keep identifiers, source coordinates and ground truth away from model inputs.

**Select**<br>
The validation procedure screened seven thresholds from 0.95 through 0.999. Each needed at least 50 accepted files from at least eight groups and at most 1% empirical error. None admitted even one file.

**Freeze**<br>
The committed model has a null threshold. The runtime preserves abstention. A numerical study estimate on a report should never be read as a verified probability for your device.

#### What the tests found

The original evaluation used 160 photos across 80 volumes. Of 539 intact placements, 508 were recovered exactly. Another 62 full candidates decoded despite being incorrect. All 570 full candidates remained in review without independent evidence.

The later Phase 6.1 visual screen flagged only 6 of 190 wrong full candidates in its bit-damage workloads. A trusted block index localized all 190 and retained 99.20% of their candidate bytes in separate verified ranges. This percentage describes bytes retained.

#### Replicate without replacing the deployed estimator

```bash
python -m phase6.replicate ../inputs6 ../replica6 --jobs 4
```

This optional study needs the sealed cohort prepared by phase6.fixtures and the exclusions listed in PHASE6.md. Phase 6.1 uses a separate validation lock before confirmation. Use PHASE61.md for that sequence.

> Do not lower the threshold to make the demonstration show a success. With no approvals the error rate among approvals is undefined.

### File directory

**[PHASE6.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/PHASE6.md)**<br>
Explains the first whole-file confidence study and review interface. Use the later 6.1 document for the current report format.<br>
`GUIDE`

**[PHASE61.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/PHASE61.md)**<br>
Explains the warning screen, catalogs, matching rules, omitted ranges and validation-before-confirmation sequence.<br>
`GUIDE`

**[requirements-protection.txt](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/requirements-protection.txt)**<br>
Adds the numerical and signature dependencies to the base set. The compact Phase 8 environment also includes them.<br>
`DEPENDENCIES`

**[phase6/__init__.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/__init__.py)**<br>
Declares the integrated review package. Later integrity and repeat-read tools share this namespace.<br>
`PACKAGE`

**[phase6/reader.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/reader.py)**<br>
Main review CLI. Coordinates beam output, reference options, deep review, source consistency checks, status assignment and export.<br>
`ENTRY POINT  /  inventory, check_bytes, decide`

**[phase6/viewer.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/viewer.py)**<br>
Builds an offline report page with checked payloads, thumbnails and range information from the final decisions.<br>
`PYTHON  /  uri, render`

**[phase6/viewer.html](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/viewer.html)**<br>
Browser template for report filtering, preview selection, physical extent inspection and downloads.<br>
`TEMPLATE`

**[phase6/demo.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/demo.py)**<br>
Creates synthetic split, wrong-join and missing-tail controls. Runs the reader in blind and trusted modes on the same fixture.<br>
`ENTRY POINT  /  sample, build, demo`

**[phase6/demo_blocks.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/demo_blocks.py)**<br>
Builds the Phase 6.1 exercise with a verified file, damaged region, unrelated join and prefix. Includes known originals.<br>
`ENTRY POINT  /  demo`

**[phase6/catalog.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/catalog.py)**<br>
Generates and validates trusted whole-file and 512-byte block digests. Locates eligible gaps and checks surviving ranges.<br>
`ENTRY POINT  /  chunks, bounded, make_index`

**[phase6/features.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/features.py)**<br>
Defines the approved set of file-level evidence and extracts it from the candidate and search trace.<br>
`PYTHON  /  jumps, measurements`

**[phase6/model.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/model.py)**<br>
Implements numerical fitting, score calculation and threshold evaluation under the fixed beam policy.<br>
`PYTHON  /  matrix, sigmoid, train`

**[phase6/runtime.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/runtime.py)**<br>
Reads the pinned whole-file policy and checks its compatibility at inference time. Keeps training separate from the reader.<br>
`PYTHON  /  load_model`

**[phase6/fixtures.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/fixtures.py)**<br>
Builds disjoint fitting, validation and evaluation volumes. Protect its original-photo manifests from blind processes.<br>
`ENTRY POINT  /  bit_errors, build, cohort`

**[phase6/observe.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/observe.py)**<br>
Extracts evidence without labels. The outer process, which can see original data, performs the final matching.<br>
`ENTRY POINT  /  observe`

**[phase6/collect.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/collect.py)**<br>
Runs the fixed reader in isolation and assigns whole-file labels from known originals after recovery.<br>
`ENTRY POINT  /  isolated_report, one, collect`

**[phase6/train.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/train.py)**<br>
Fits on development groups and uses validation to select the estimator and decision threshold. Writes the locked model files.<br>
`ENTRY POINT  /  read, distinct, data`

**[phase6/report.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/report.py)**<br>
Measures the fixed policy on evidence splits without further fitting. Reports coverage and candidate quality.<br>
`ENTRY POINT  /  metrics, reliability, intervals`

**[phase6/replicate.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/replicate.py)**<br>
Orchestrates a separate replication in new folders. Leaves the deployed study and its hashes unchanged.<br>
`ENTRY POINT  /  replicate`

**[phase6/screen.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/screen.py)**<br>
Extracts blind anomaly evidence from the JPEG. A warning is advisory and cannot establish a match.<br>
`ENTRY POINT  /  edges, plane_scores, screen`

**[phase6/warning.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/warning.py)**<br>
Loads the warning limit selected on intact validation controls. This is separate from the approval threshold.<br>
`PYTHON  /  warning_limit`

**[phase6/metadata.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/metadata.py)**<br>
Examines application metadata spans and suspect joins whose changes might be invisible to the pixel decoder.<br>
`PYTHON  /  suspect_clusters, locate`

**[phase6/fixtures61.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/fixtures61.py)**<br>
Creates fresh paired clean and damaged volumes for the second-stage warning and localization study.<br>
`ENTRY POINT  /  exclusions, change, build`

**[phase6/audit61.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/audit61.py)**<br>
Scores blind alerts before assessing trusted-index localization and retention on the same cases.<br>
`ENTRY POINT  /  audit_one, cutoff, summarize`

**[phase6/check61.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/check61.py)**<br>
Checks original record digests and regenerates group-resampled uncertainty estimates for the 6.1 audit.<br>
`ENTRY POINT  /  grouped, intervals, check`

**[phase6/regression61.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/regression61.py)**<br>
Replays integrated blind and indexed behaviour following the metadata safeguard. Compare to the frozen warning study.<br>
`ENTRY POINT  /  verify, run`

**[phase6/counter.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/counter.py)**<br>
Restores injected bits on copies of the controlled stress layout for a counterfactual comparison.<br>
`ENTRY POINT  /  restore, paired`

**[phase6/corroboration.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/corroboration.py)**<br>
Compares two observations for disagreements. Shared corruption can persist even when observations agree.<br>
`PYTHON  /  read_again, changed_sectors, conflicting_copies`

**[phase6/consensus.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/consensus.py)**<br>
Builds the three-read view from observed, majority-supported sectors and records disagreements.<br>
`PYTHON  /  choose, combine, acquire`

**[phase6/deep.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/deep.py)**<br>
Retries difficult baseline JPEGs with headers spanning multiple clusters. Limits work and withholds ambiguous reconstructions.<br>
`PYTHON  /  thumbnail, viable, blocks`

**[phase6/residue.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/residue.py)**<br>
Inspects conflicting data in surviving runs, including evidence that lacks a second intact JPEG header.<br>
`PYTHON  /  inspect`

**[phase6/shift.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/shift.py)**<br>
Detects persistent brightness steps across JPEG scan rows. Also supports calibration using intact pilot examples.<br>
`ENTRY POINT  /  step_score, shift, calibrate`

**[phase6/forensics.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/forensics.py)**<br>
Combines later single-image tests for suspicious changes. Supplies advisory visual evidence to the review path.<br>
`ENTRY POINT  /  borders, block_scores, ac_score`

**[phase6/protect.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/protect.py)**<br>
Generates a key pair, inserts a signed record into a clean JPEG and verifies a possible single-bit correction during restore.<br>
`ENTRY POINT  /  parity, slot, protect`

**[phase6/signed_volume.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase6/signed_volume.py)**<br>
Checks contiguous, previously protected JPEGs in unallocated NTFS space against an independently trusted public key.<br>
`ENTRY POINT  /  extents, recover`

**[test_phase6.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/test_phase6.py)**<br>
Tests the frozen confidence policy, evidence extraction and read-only behaviour of the integrated reader.<br>
`TEST  /  13 test functions`

**[test_phase61.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/test_phase61.py)**<br>
Covers advisory warning decisions, index validation and gap-preserving exports of matching ranges.<br>
`TEST  /  8 test functions`

**[results/phase6/PROTOCOL.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase6/PROTOCOL.md)**<br>
Predeclared inputs, comparison rules and evaluation boundaries for file-level calibration and review. Read before comparing archived results.<br>
`GUIDE`

**[results/phase6/README.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase6/README.md)**<br>
Interpretation, measured outcomes and limitations of file-level calibration and review. Follow its links to the corresponding tables and protocol.<br>
`GUIDE`

**[results/phase6/frozen/model.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase6/frozen/model.json)**<br>
Runtime estimator parameters, feature normalization and null approval threshold. Changing this alters the deployed policy.<br>
`RECORD`

**[results/phase6/frozen/selection.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase6/frozen/selection.json)**<br>
Records how validation evidence determined the estimator and the decision to abstain.<br>
`RECORD`

**[results/phase6/seal.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase6/seal.json)**<br>
Manifest digests identifying the exact inputs for file-level calibration and review. A rebuilt cohort can have a different seal.<br>
`RECORD`

**[results/phase6/trial/metrics.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase6/trial/metrics.csv)**<br>
File-level metrics by study condition, including calibration and decision performance.<br>
`TABLE`

**[results/phase6/trial/paired.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase6/trial/paired.json)**<br>
Paired comparisons and intervals for the original whole-file estimation study.<br>
`RECORD`

**[results/phase6/trial/summary.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase6/trial/summary.json)**<br>
Aggregate counts and policy outcomes from the first locked Phase 6 test. Check it for totals across workloads.<br>
`RECORD`

**[results/phase6/trial/test_groups.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase6/trial/test_groups.csv)**<br>
Group-level held-out measurements. Keep repeated layouts together when recomputing intervals.<br>
`TABLE`

**[results/phase61/PROTOCOL.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase61/PROTOCOL.md)**<br>
Predeclared inputs, comparison rules and evaluation boundaries for the warning and block-index study. Read before comparing archived results.<br>
`GUIDE`

**[results/phase61/README.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase61/README.md)**<br>
Interpretation, measured outcomes and limitations of the warning and block-index study. Follow its links to the corresponding tables and protocol.<br>
`GUIDE`

**[results/phase61/confirmation.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase61/confirmation.json)**<br>
Independent paired clean, one-bit and burst-damage results for blind warnings and trusted localization.<br>
`RECORD`

**[results/phase61/groups.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase61/groups.csv)**<br>
Per-group counts for the new warning and localization checks. Used to assess variation between photo groups.<br>
`TABLE`

**[results/phase61/intervals.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase61/intervals.json)**<br>
Uncertainty for detection on bit-damage workloads and false warnings on exact files.<br>
`RECORD`

**[results/phase61/lock.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase61/lock.json)**<br>
Pins the advisory cutoff, validation records and cohort information. This value controls warnings only.<br>
`RECORD`

**[results/phase61/records.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase61/records.json)**<br>
Records the validation, confirmation and replay evidence identifiers used to check the audit.<br>
`RECORD`

**[results/phase61/regression.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase61/regression.json)**<br>
Integrated reader replay after the metadata check. Compare alert behaviour with the pre-change confirmation.<br>
`RECORD`

**[results/phase61/replay.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase61/replay.json)**<br>
Re-evaluation of known Phase 6 bit-error cases under the later screen and catalog checks.<br>
`RECORD`

**[results/phase61/seal.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase61/seal.json)**<br>
Manifest digests identifying the exact inputs for the warning and block-index study. A rebuilt cohort can have a different seal.<br>
`RECORD`

**[results/phase61/validation.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase61/validation.json)**<br>
Clean and damaged development observations used before locking the 6.1 warning study.<br>
`RECORD`

## Phase 7 · Evaluation and silent damage

### Evaluate on held-out images

Phase 7 asks how the frozen reader behaves when the evaluation photographs and disk layouts have been kept out of development.

#### The main comparison

The original wave used 225 source photos across 83 primary NTFS volumes. The 935 placements included 743 intact and 192 damaged or unavailable targets. Sixteen paired-copy control volumes were measured separately.

*The exact counts among 743 intact placements were 721 for Q-Recover, 461 for the Phase 3 reader and 54 for PhotoRec.*

**Q-Recover**<br>
721 exact, 54 incorrect full candidates and 149 partial exports. The exact rate is 97.04% among intact placements and 77.11% among all placements.

**Phase 3**<br>
461 exact, 12 incorrect full outputs and 451 partial exports. Its intact recall was 62.05% under these same workload conditions.

**PhotoRec 7.2**<br>
54 exact, zero incorrect full outputs and zero partials. Its JPEG-only free-space configuration reached 7.27% intact recall on these deliberately fragmented fixtures.

#### Avoid a misleading comparison

For Q-Recover, the wrong fraction among full candidates is 54 divided by 775, or 6.97%. This is a different question from the fraction of intact targets recovered. A full candidate can be counted by the evaluator while still being withheld from the user as unverified.

**Uncertainty**<br>
Resampling kept groups together within collections. The 95% paired interval for the gain over Phase 3 was 31.67 to 38.22 percentage points. Repeated layouts of one photo are related.

> These numbers describe a controlled comparison. The camera mix, fragmentation process and acquisition conditions limit transfer to other devices. No blind safety threshold was established.

### 7.1   Audit the recovery claims

The audit checked earlier phases, replayed the archived decisions and evaluated a separate route for users with a trusted catalog.

#### What the independent audit separated

The archived 99-volume replay checked consistency with past outputs. A distinct test of 32 photographs with camera-model tags measured transfer. The blind reader recovered 20 of the 32 intact photos exactly. The trusted index route found 32 of 32.

Camera tags are a proxy. A tag does not establish that the model has never seen the device or photographer. The audit’s lower blind result is relevant when explaining why the highest benchmark rate cannot be promised on unfamiliar data.

#### Try direct catalog recovery on generated data

First create ../blocks6 and ../known6.json with the Phase 6.1 exercise. The following command uses the trusted record to guide the search itself.

```bash
python -m phase7.indexed ../blocks6/example.img ../known6.json ../indexed7
ls ../indexed7
python -m pytest -q test_phase7.py test_system_audit.py
```

#### Three operations that sound similar

**Blind review**<br>
phase6.reader searches without originals. It keeps a candidate in review even when an evaluator later determines that the bytes are exact.

**Verify candidates**<br>
phase6.reader --block-index starts from the candidate process and checks matching files and surviving ranges. The verifier can discard unsupported claims.

**Search by index**<br>
phase7.indexed looks for matching sectors directly in free clusters. It uses the catalog to establish placements, withholds unresolved matches and records ranges in report.json.

> Store any trusted index separately from the source. A reference built after loss from the candidate itself would only prove that the candidate agrees with its own copy.

### 7.2   Deep review and repeat reads

A long metadata header may occupy several clusters. The deep mode retries these difficult cases and performs extra integrity checks. More results can include more corruption.

#### Exercise the deeper reader

```bash
python -m phase6.reader ../lab8/example.img ../deep7 --deep
python -m pytest -q test_transfer.py
```

On the 128-photo transfer study, deep review raised exact intact results from 94 to 113. For one damaged read it also increased wrong full candidates from 71 to 81. The original warning checks missed 79 of the 81.

#### Two actual acquisitions  /  optional templates

Only use independently acquired, aligned copies of the same stationary volume. The commands below assume read-a.img, read-b.img and any additional data already exist. Duplicating one copy cannot supply independent observations.

```bash
python -m phase6.reader ../read-a.img ../compare7 \
  --compare-image ../read-b.img
```

With a separate trusted index, the next route can test complementary sectors against a prior record. The first acquisition determines the placement. A conflicting second copy alone cannot establish which one is right.

```bash
python -m phase7.reconcile ../read-a.img ../read-b.img \
  ../trusted-blocks.json ../reconciled7
```

#### Three actual acquisitions

```bash
python -m phase6.reader ../read-a.img ../three7 \
  --read-set ../read-b.img ../read-c.img
```

This invokes deep review. A chosen sector must be observed and supported by the byte votes. A shared error can defeat agreement. The simulated independently damaged reads yielded 113 exact files and 15 partials. No blind approval followed.

> Use one acquisition mode at a time. Reject comparisons across different filesystem states. The goal is to detect disagreement or verify complementary bytes without inventing data.

### 7.3   Recognize silent damage

A one-bit change can turn a valid JPEG into a different valid JPEG. A decoder can establish structural validity while remaining unable to identify the original.

#### Read the single-photo experiment as a sequence

*Of 420 faults, 149 failed validation. Of the 271 remaining cases, 29 triggered warnings and 242 stayed silent.*

**Clean controls**<br>
The combined checks flagged 16 of 420 clean photographs. Some natural image edges look like faults, so a warning calls for inspection.

**Decodable errors**<br>
The original checks warned on 16 of the 271 incorrect yet decodable files. The combined screen warned on 29. The remaining 242 had no alert.

**Separate subset**<br>
In the fragmented 64-photo arm, deep review recovered 61 intact photos exactly. With one flipped bit, there were 36 wrong full outputs and 28 partials. One wrong full output raised a warning.

#### What the new checks look for

The screen considers unusual frequency components in 8 × 8 blocks and brightness or colour steps crossing scan rows. It can highlight a suspicious area in the viewer. Metadata checks cover some changes a pixel-only test cannot see. Leaving the area unmarked provides no guarantee.

#### Recheck the warning logic

```bash
python -m pytest -q test_integrity.py
```

The historical 81 wrong deep outputs were also re-screened. The combined checks warned on six, leaving 75 silent. They were previously seen examples, so the independent 420-photo result carries a different meaning.

> The 1% automatic-acceptance requirement remains unmet. Retain the affected image, provenance and evidence. Seek a trustworthy independent record when exact identity matters.

### Protect a future photograph

Optional workflow for an original you already trust. A signed record must exist before damage. This cannot retrospectively protect a lost, unrecorded file.

#### 01   Practice with a known synthetic original

Use original-0.jpg from the generated block exercise. The keys below are disposable demonstration keys. Each destination must be new. The compact environment already includes the required dependency.

```bash
python -m phase6.protect keygen ../demo-keys
python -m phase6.protect protect ../demo-keys/signing.key \
  ../blocks6/original-0.jpg ../protected.jpg
python -m phase6.protect restore ../demo-keys/trusted.pub \
  ../protected.jpg ../restored.jpg
cmp ../blocks6/original-0.jpg ../restored.jpg
```

A clean demonstration reports verified_original. The protected JPEG contains an additional 91-byte APP15 record, so compare the restored file with the original. The comparison should be silent.

#### 02   Understand the limit

The record carries information to propose at most one bit correction and an Ed25519 signature. A correction is accepted only if verification succeeds against the independently trusted public key. A damaged signature, wrong key or missing bytes can prevent restoration.

#### 03   Optional volume route

```bash
python -m phase6.signed_volume ../volume.img ../keys/trusted.pub \
  ../signed-recovery
```

Use this template only for a compatible image containing contiguous protected JPEGs and the corresponding trusted key. The 420/420 controlled protected result depended on that prior preparation. It does not apply to ordinary unprotected JPEGs.

> Keep the signing key private, back up the public key independently and verify its fingerprint separately. Never sign an uncertain candidate as an original. A signed copy is not a replacement for a backup.

### File directory

**[PHASE7.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/PHASE7.md)**<br>
Defines the locked wave, cohorts, comparison methods, exclusions, repeat-read route and original evidence workflow.<br>
`GUIDE`

**[AUDIT.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/AUDIT.md)**<br>
Documents the cross-phase audit, archived replay, camera-tag study and separate trusted-index recovery mode.<br>
`GUIDE`

**[TRANSFER.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/TRANSFER.md)**<br>
Explains long metadata, deep review and independent-read simulation. Separates new results from the camera-tag replay.<br>
`GUIDE`

**[INTEGRITY.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/INTEGRITY.md)**<br>
Summarizes the single-image corruption study, protective record, trusted-key workflow and remaining deployment limits.<br>
`GUIDE`

**[phase7/__init__.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/__init__.py)**<br>
Separates locked evaluations from development and training packages.<br>
`PACKAGE`

**[phase7/history.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/history.py)**<br>
Reconstructs the prior set of 2,775 development and audit photos for exclusion before building the first wave.<br>
`ENTRY POINT  /  build`

**[phase7/fixtures.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/fixtures.py)**<br>
Prepares primary volumes and paired controls, seals manifests and tracks which test data were reserved.<br>
`ENTRY POINT  /  verified, paired, encode`

**[phase7/run.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/run.py)**<br>
Executes the solver, blind or reference-assisted study arms in separate processes. Saves outputs for private scoring.<br>
`ENTRY POINT  /  launch, child, measure`

**[phase7/score.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/score.py)**<br>
Checks the correct target, hashes, source ranges and outcome labels after inference. Requires restricted answer material.<br>
`ENTRY POINT  /  obstacle, truth_for, check_damage`

**[phase7/report.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/report.py)**<br>
Converts private per-target observations into the public summary, scenario and solver tables.<br>
`ENTRY POINT  /  write, interval, solvers`

**[phase7/profile.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/profile.py)**<br>
Measures memory in a separate replay and checks exported bytes against the primary runs before using the profile.<br>
`ENTRY POINT  /  exports, profile, run`

**[phase7/rss.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/rss.py)**<br>
Measures peak resident memory of the actual process in the isolated environment, excluding the sandbox wrapper.<br>
`ENTRY POINT`

**[phase7/audit.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/audit.py)**<br>
Checks method pairing, correct use of references and outcome consistency before allowing aggregate publication.<br>
`PYTHON  /  verify_outcomes, audit`

**[phase7/check.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/check.py)**<br>
Verifies the extracted wave evidence and regenerates primary tables for later release and replication checks.<br>
`ENTRY POINT  /  inventory, check`

**[phase7/nist.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/nist.py)**<br>
Grades the separate NIST CFReDS graphics fixtures. Keep this external control outside the NTFS denominators.<br>
`ENTRY POINT  /  score, evaluate`

**[phase7/raw.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/raw.py)**<br>
Experimental sector-based whole-image carving for small controlled raw fixtures. It has a separate scope from the review CLI.<br>
`ENTRY POINT  /  proposals, run`

**[phase7/reconcile.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/reconcile.py)**<br>
Tests complementary sectors across two stationary reads against a trusted catalog. Preserves the first blind placement and source provenance.<br>
`ENTRY POINT  /  choose, provenance, replay`

**[phase7/indexed.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/indexed.py)**<br>
Finds pre-indexed data directly in unallocated clusters and exports matching files or supported ranges instead of a blind ranking.<br>
`ENTRY POINT  /  placements, intervals, write_entry`

**[phase7/cameras.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/cameras.py)**<br>
Selects unseen photographs with distinct observed EXIF camera model tags for the audit. The tags are proxies for device diversity.<br>
`ENTRY POINT  /  model, select, build`

**[phase7/recheck.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/recheck.py)**<br>
Runs the later independent index-assisted comparison on audit or wave fixtures and checks the matching evidence.<br>
`ENTRY POINT  /  camera_items, check_index, evaluate`

**[phase7/replay.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/replay.py)**<br>
Re-executes archived placements and compares output decisions and digests to the previously stored records.<br>
`ENTRY POINT  /  decisions, replay`

**[phase7/verify71.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/verify71.py)**<br>
Rebuilds the cross-phase audit summary from its restricted evidence and verifies its recorded inputs.<br>
`ENTRY POINT  /  cases, verify`

**[phase7/transfer.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/transfer.py)**<br>
Prepares the later transfer cohort with previous uses excluded before reader output is considered.<br>
`ENTRY POINT  /  select, perturb, prepare`

**[phase7/rebuild72.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/rebuild72.py)**<br>
Recreates transfer inputs using the authorized exclusion records and the required photographic archives.<br>
`ENTRY POINT  /  fingerprint, rebuild, persistent`

**[phase7/trial72.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/trial72.py)**<br>
Runs the sealed groups through the applicable isolated readers, then checks candidate bytes against independent originals.<br>
`ENTRY POINT  /  stale, trial, group_run`

**[phase7/report72.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/report72.py)**<br>
Validates saved transfer observations and regenerates deep, standard and repeated-read counts.<br>
`ENTRY POINT  /  checked, interval, content_counts`

**[phase7/photos73.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/photos73.py)**<br>
Allocates distinct clean calibration and paired test photographs with prior cohorts excluded.<br>
`ENTRY POINT  /  build`

**[phase7/calibrate73.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/calibrate73.py)**<br>
Chooses the family of warning cutoffs using clean controls before evaluation on new damaged examples.<br>
`ENTRY POINT  /  extract, upper, fit`

**[phase7/study73.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/study73.py)**<br>
Runs the single-image and fragmented integrity trials while separating original labels from the blind reader.<br>
`ENTRY POINT  /  original, damage, change`

**[phase7/verify73.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/verify73.py)**<br>
Audits the raw protected outputs independently of the restoration routine against known original bytes.<br>
`ENTRY POINT  /  audit`

**[phase7/replay73.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/replay73.py)**<br>
Re-screens historical deep candidates without re-ranking. These retrospective cases cannot establish new generalization.<br>
`ENTRY POINT  /  rgb, replay`

**[phase7/counterfactual73.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/counterfactual73.py)**<br>
Applies known bit differences to separately protected lab originals to test the benefit of prior protection.<br>
`ENTRY POINT  /  replay`

**[phase7/report73.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase7/report73.py)**<br>
Validates stored observations and rebuilds the integrity summary without needing the original photographs.<br>
`ENTRY POINT  /  read, calibration, check_alert`

**[test_phase7.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/test_phase7.py)**<br>
Tests damage boundaries, allocation and offset accounting, repeated reads, duplicate controls and raw benchmark handling.<br>
`TEST  /  14 test functions`

**[test_system_audit.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/test_system_audit.py)**<br>
Checks fixes from the cross-phase audit on generated inputs. No model selection on the evaluation outputs is needed.<br>
`TEST  /  13 test functions`

**[test_transfer.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/test_transfer.py)**<br>
Exercises metadata retry, disagreement detection, supported sector selection and transfer reporting invariants.<br>
`TEST  /  9 test functions`

**[test_integrity.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/test_integrity.py)**<br>
Tests valid-but-different JPEGs, warning behaviour, record signing and recovery, wrong keys and malformed evidence.<br>
`TEST  /  8 test functions`

**[results/phase7/README.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase7/README.md)**<br>
Interpretation, measured outcomes and limitations of the first locked NTFS comparison. Follow its links to the corresponding tables and protocol.<br>
`GUIDE`

**[results/phase7/nist.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase7/nist.csv)**<br>
Separate NIST graphics comparison by fixture level and engine. Excludes these external tests from NTFS primary counts.<br>
`TABLE`

**[results/phase7/nist_sources.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase7/nist_sources.json)**<br>
Source information for the CFReDS fixture set. Use it to check which external controls were considered.<br>
`RECORD`

**[results/phase7/scenarios.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase7/scenarios.csv)**<br>
Breaks the locked NTFS comparison down by workload, so layout-specific failures remain visible.<br>
`TABLE`

**[results/phase7/solvers.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase7/solvers.csv)**<br>
Shared-graph search counts by method, budget and seed. Supplies the second Phase 8 table.<br>
`TABLE`

**[results/phase7/sources.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase7/sources.csv)**<br>
Reader results by source collection. Inspect differences between photographic sources before pooling.<br>
`TABLE`

**[results/phase7/summary.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase7/summary.json)**<br>
Machine-readable primary wave and control summaries. Use with the source and scenario tables to retain denominators.<br>
`RECORD`

**[results/phase71/audit.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase71/audit.json)**<br>
Cross-phase audit outputs covering the archived replay, the new camera-tag test and catalog-guided recovery.<br>
`RECORD`

**[results/phase72/results.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase72/results.json)**<br>
Deep review, corruption, repeat-acquisition and historical replay results. Distinguishes independent faults from shared errors.<br>
`RECORD`

**[results/phase73/PROTOCOL.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase73/PROTOCOL.md)**<br>
Predeclared inputs, comparison rules and evaluation boundaries for the single-image warning and signed recovery trials. Read before comparing archived results.<br>
`GUIDE`

**[results/phase73/results.json](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase73/results.json)**<br>
Clean alerts, single-bit damage, fragmented subset and prior-protection outcomes. Supplies the Phase 8 screening table.<br>
`RECORD`

## Phase 8 · Reproducible research release

### Recompute the published tables

Phase 8 turns archived observations into a reproducible research package. It also supplies the offline practice volume used throughout this manual.

#### Fast public route

If you already ran the installation checks, the first two commands are enough for a second look. The tables use NumPy and committed aggregate counts. No photo download, model training or private inventory is required.

```bash
python -m phase8.release
python -m phase8.tables
python -m phase8.tables --out ../recomputed8.md
cmp results/phase8/TABLES.md ../recomputed8.md
```

**Table 1**<br>
results/phase8/groups.csv contains 21 anonymous groups × three readers. The calculation aggregates exact counts and resamples 10,000 paired group draws within collections.

**Table 2**<br>
results/phase7/solvers.csv covers the separate solver comparison on shared candidate graphs. Beam reached 152/160 under both budgets. The three randomized entries represent seeds.

**Table 3**<br>
results/phase73/results.json supplies the paired single-image screening counts. Compare clean alerts with silent damage before drawing conclusions.

#### Offline exercise and tests

```bash
python -m phase8.demo ../lab8-second
python -m pytest -q test_phase8.py
```

Open ../lab8-second/Q_Recover_Phase8_Demo.html. Check Split photo, Wrong join and Missing tail. The two generated reader runs and their reports make it possible to trace the display back to actual bytes.

#### Which document to read

MANUSCRIPT.md explains the study and stated limitations. PHASE8.md documents independent checks. TABLES.md is the rendered statistical output. These files have different purposes and should agree.

> Rebuilding a table proves arithmetic consistency with recorded observations. It does not independently repeat the original experiment on new photographs.

### Package or replay the release

The public source package and the restricted evidence archives support different levels of checking.

#### Build a clean source ZIP

```bash
python -m phase8.release --out ../release8.zip
python -m zipfile -t ../release8.zip
python -m zipfile -e ../release8.zip ../unpacked8
(cd ../unpacked8/Q-Recover-phase-8 && python -m phase8.release)
```

The verifier checks an explicit list, path restrictions and file digests. The archive excludes loose datasets, private records, generated binaries and Phase 9. To run the Studio demonstration use the phase-9 checkout. Rebuild the native decoder after extraction for reader experiments.

#### Optional restricted replay

Only authorized holders of the original evidence can perform this check. Extract the four archives into sibling directories under ../evidence. Avoid an extra wrapper folder. Each inventory.json belongs directly in its listed folder.

**records7**<br>
Q_Recover_Phase7_Evidence.zip rebuilds summary.json plus sources, scenarios, solvers and NIST tables.

**records71**<br>
Q_Recover_Phase71_Audit.zip rebuilds the audit aggregate.

**records72**<br>
Q_Recover_Phase72_Evidence.zip rebuilds the deep transfer aggregate.

**records73**<br>
Q_Recover_Phase73_Evidence.zip rebuilds the integrity aggregate.

```bash
python -m phase8.replay ../evidence
```

The replay checks inventory digests and compares eight resulting public files byte for byte. It also recomputes the public group counts. If private records are unavailable, use the public commands on the preceding page.

> A checksum manifest tests consistency with a chosen release. Record the trusted commit separately. Preserve failures and do not regenerate the manifest to conceal unexpected changes.

### File directory

**[PHASE8.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/PHASE8.md)**<br>
Guides the public checks, synthetic demo, private replay, deterministic packaging and independent replication.<br>
`GUIDE`

**[MANUSCRIPT.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/MANUSCRIPT.md)**<br>
Research manuscript describing the method, comparison scope and limitations. Compare its claims to the recomputed tables.<br>
`GUIDE`

**[phase8/__init__.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase8/__init__.py)**<br>
Declares the publication and independent verification package.<br>
`PACKAGE`

**[phase8/requirements.txt](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase8/requirements.txt)**<br>
Pins the compact runtime and test dependencies. Use this file for Studio and review without ML training.<br>
`DEPENDENCIES`

**[phase8/SHA256SUMS](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase8/SHA256SUMS)**<br>
Lists 312 frozen release payload digests. The manifest is separate from its entries and does not cover the later Studio files.<br>
`MANIFEST`

**[phase8/release.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase8/release.py)**<br>
Validates the permitted paths, regular files and digests, then optionally creates a stable source ZIP for the Phase 8 release.<br>
`ENTRY POINT  /  acceptable, checked_bytes, collect`

**[phase8/tables.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase8/tables.py)**<br>
Recomputes the three publication tables and paired group intervals from public counts with NumPy.<br>
`ENTRY POINT  /  groups, paired, comparison`

**[phase8/demo.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase8/demo.py)**<br>
Creates the generated NTFS exercise and renders a self-contained demonstration from two actual reader outputs.<br>
`ENTRY POINT  /  demo`

**[phase8/demo.html](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase8/demo.html)**<br>
Template for switching between example files and comparing blind decisions with independent verification. Build it through phase8.demo.<br>
`TEMPLATE`

**[phase8/replay.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase8/replay.py)**<br>
Checks four private inventories, rebuilds the eight stored aggregate outputs and re-derives the group counts.<br>
`ENTRY POINT  /  public_counts, replay`

**[test_phase8.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/test_phase8.py)**<br>
Tests release verification, table rebuilds and rejection of inconsistent evidence or invalid blind error-rate reporting.<br>
`TEST  /  7 test functions`

**[results/phase8/TABLES.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase8/TABLES.md)**<br>
Rendered public comparison, search and integrity tables. Compare this file byte for byte to the phase8.tables output.<br>
`GUIDE`

**[results/phase8/groups.csv](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/results/phase8/groups.csv)**<br>
Anonymous primary-wave group counts, timing and memory by engine. The first Phase 8 table uses these 63 rows.<br>
`TABLE`

## Phase 9 · Studio and live demonstration

### Choose a Studio mode

Phase 9 presents the research through a simulated deletion, graph exploration, a reader comparison and an integrity check.

#### Live service  /  your own JPEG or generated samples

```bash
python -m phase9.serve
```

<http://127.0.0.1:8090/>

This version constructs a disposable 16 MiB NTFS volume, scatters JPEG runs among unrelated data, calls the real reader and grades the output against the saved synthetic ground truth. The incoming JPEG is a simulation target. It does not scan your computer.

#### Portable version  /  no Python on stage

```bash
python -m phase9.build ../Q_Recover_Studio.html
```

This optional build takes several minutes and needs a fresh filename. Transfer the generated HTML to the presentation computer. Open it with a recent desktop browser supporting JavaScript, Canvas, gzip DecompressionStream and Web Crypto with Ed25519.

**Recorded**<br>
Three synthetic photographs × eight fragment counts × thirteen damage settings give 312 cases. The page stores real reader outcomes, compressed chunks, model weights and presentation assets.

**Computed in browser**<br>
The browser computes neural rankings from the saved graph and model weights, checks the output bytes and validates the signed demonstration. It replays the disk experiment.

**Live only**<br>
Import JPEG requires the Python service. Use it whenever you want to run a new input through the backend. Keep the portable edition as a presentation fallback.

#### Before the audience arrives

Check that PhotoRec is installed if you want all three race lanes. Run Demo tour through the single-bit check. Confirm that the report downloads and the browser can verify the signature. Clear the tab history before starting again.

> The reference portable grid had 16 exact outputs, 47 differing full candidates, 225 partials and 24 with no target output. These teaching cases were deliberately chosen and are unsuitable for estimating accuracy.

### 9.1–9.4   Explore the recovery lab

Use the supplied Blue Ridge.jpg first. Alter a single control at a time and compare the resulting experiment with the previous one.

#### 9.1   Dashboard and target

Choose the target, fragment count and damage type. The other generated options are Solar dunes.jpg and Polar lights.jpg. History keeps up to 20 experiments in memory. Before refreshing or closing the tab, export the evidence you want to keep.

#### 9.2   Virtual disk

Rotate the 3D platter by dragging or use the keyboard arrows with the view focused. Zoom in, expand the view or switch to the flat map. Select a cluster or a File fragments row. Use Escape to leave the expanded view.

**Physical location**<br>
A cluster is 4 KiB on this volume. The disk map follows numeric cluster order, which can put logically consecutive pieces far apart.

**Logical order**<br>
The photograph consumes its runs in file order. Use the selected run and index to move between the physical and logical views.

#### 9.3   Deletion and damage

**A clean case**<br>
Try one run first. Raise the count to five to show separated pieces. The simulation represents released space and keeps the original outside the blind search.

**Bit flips**<br>
Use four runs and one changed bit. Then try four changed bits. A similar preview can conceal different bytes.

**Overwrite**<br>
Start at 25%. The number of target clusters is rounded up. At 100% the target header is gone even though unrelated runs can remain.

#### 9.4   GNN explorer

Select a graph node. Read its outgoing alternatives and the Stop action. Rotate the view or step through candidates. A high rank is a suggestion to the solver. The decoder can block an action and a later conflict can invalidate a path.

> The simulator knows where it placed the original. Its grading information must stay outside the search inputs. Use history to compare decisions and explain failure cases.

### 9.5–9.8   Explain the evidence

The last four panels connect the reconstruction path to the original bytes, the historical research and an optional physical display.

#### 9.5   Race readers

Race Q-Recover, Phase 3 and PhotoRec on the same image. Check the exactness and byte counts after watching the times. A reader can finish first because it found no target. Toggle the historical comparison between 743 intact and 935 total placements.

#### 9.6   Integrity lab

Inspect byte offsets, SHA-256 values and the saved pre-loss record. Compare the blind output with the separately verified repair. The lab tests at most one bit correction. Download verified JPEG becomes available only after the required check. A manually entered digest alone cannot unlock that button.

#### 9.7   Interactive path

Select Show 3D path and Play path. Follow gold for the exported route and red for decoder-blocked actions. Use the graph details to explain why the highest raw score may not be the final choice. A partial path can end early.

#### 9.8   LED wall

The on-screen 16 × 16 matrix works offline. Each cell groups 16 adjacent 4 KiB clusters. It summarizes 4,096 clusters on a 16 MiB volume. Damage, released space and read-back have separate colours. Only palette values are sent to the optional display.

**Optional board**<br>
Follow phase9/hardware/README.md for the intended ESP32, panel, board support and NeoPixel library. Keep Panel.h beside the sketch. After programming, close Serial Monitor and use a browser with Web Serial.

**Connection**<br>
Choose LED wall, Connect ESP32 and your own board’s port. Run a case and then Disconnect. USB open means the serial port is writable. The one-way protocol cannot confirm lit pixels.

```bash
python -m pytest -q test_phase9.py -k serial_protocol
```

> The host-side parser test requires Node.js and g++. It does not test panel wiring or real board operation. The entire tour works with the virtual display.

### Give a three-minute demonstration

Launch the local URL or generated portable page. Click Demo tour and use the green button to advance only after each result is ready.

**0:00   Demo tour**<br>
“This photograph is stored in five pieces. The spaces between them contain unrelated data.” Rotate the disk, then show one fragment on the flat map.

**0:20   Delete & recover**<br>
“The filesystem can release the clusters while the original bytes still survive. The reader has to work out the order without the answer key.”

**0:45   Show 3D path**<br>
“The graph ranks possible next pieces. Search keeps several choices alive and checks their JPEG structure.” Follow the gold route.

**1:10   Race readers**<br>
Compare exported bytes and hashes. In the reference tour Q-Recover matched all 157,845 bytes, Phase 3 returned a 4 KiB prefix and PhotoRec found no target. Separate this case from the historical table.

**1:35   Flip one bit**<br>
The tour switches to four fragments. Ask the audience which preview is correct. Reveal the mismatch in the two hashes even though both images open.

**2:00   Verify signed copy**<br>
“We saved a record before deletion. The corrected file has to pass verification.” Show the changed byte at offset 156326 in the reference case. Download only the verified result.

**2:25   Overwrite tail**<br>
Show 25% overwrite and the remaining 4 KiB prefix. “A reference can expose missing data. It cannot recreate an erased tail.”

**2:45   Show history**<br>
Choose Export JSON, then Finish. Explain the three outcomes and keep the independently verified repair separate from the blind run.

#### A useful audience challenge

Try seven fragments with no damage on Blue Ridge. The reference case stops at a prefix. This is a good way to explain why recall and trustworthiness need separate measurements.

> Manual changes exit the guided tour. Use Exit for free exploration and Clear before a new presentation. Results and timing can vary by build and input.

### Try your own photograph

Use the live service on the same computer. Work with a copy of a trusted, non-sensitive JPEG. The app simulates how that photo could be fragmented and damaged.

#### 01   Check the file

Choose a baseline single-scan RGB or grayscale JPEG between 32 KiB and 1 MiB, with at least 48 pixels per side and at most four million pixels. Progressive and unusually encoded JPEGs may be rejected.

```bash
python - <<'PY'
from pathlib import Path
from PIL import Image
p = Path('../my-photo.jpg')
with Image.open(p) as im:
    print(p.stat().st_size, im.format, im.size, im.mode)
    print('progressive flag', bool(im.info.get('progressive')))
PY
```

Replace ../my-photo.jpg with your chosen copy for this optional precheck. Studio also needs at least 100 usable scan bytes beyond the scan start or first 4 KiB, whichever is later. Re-encoding produces different bytes, so keep any converted example separate from real evidence.

#### 02   Run a controlled sequence

**Import**<br>
Open Target file and select Import JPEG. Wait for preparation. Set one fragment, no damage and Run recovery. Record the clean result first.

**Scatter**<br>
Change the fragment count to four or five without damage. Compare the graph and the final path with the single-run control.

**Damage**<br>
Keep the same fragment count and introduce one bit flip. Inspect the mismatch and signed check. Next try a tail overwrite to show the difference between changed and absent bytes.

**Save**<br>
Export JSON includes filenames, hashes, settings and evidence. Review metadata before sharing. It excludes file contents and thumbnails. Keep your own original separately.

#### 03   End the session

Close the tab and stop the service with Ctrl+C. A cancelled browser request may leave its worker finishing temporarily. Workers use temporary directories and a 45-second limit.

> The service receives JPEG bytes on loopback. Keep the port private. The standalone replay has no general file-upload backend.

### File directory

**[PHASE9.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/PHASE9.md)**<br>
Studio operating guide, scripted tour, simulation design, live import constraints, rebuild steps and reference scenario counts.<br>
`GUIDE`

**[phase9/__init__.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase9/__init__.py)**<br>
Declares the Studio package for live simulations and portable builds.<br>
`PACKAGE`

**[phase9/serve.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase9/serve.py)**<br>
Starts the loopback HTTP service. Validates host, origin, session key and input size. Runs simulations in temporary workers with a timeout.<br>
`ENTRY POINT  /  worker, Site, site`

**[phase9/engine.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase9/engine.py)**<br>
Generates synthetic scenes, lays out a disposable NTFS volume, applies the requested damage and grades the real reader’s outputs.<br>
`PYTHON  /  uri, sample, validate`

**[phase9/compare.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase9/compare.py)**<br>
Runs baseline and PhotoRec comparisons, checks copied ranges and separates the pre-loss record from the signed check.<br>
`PYTHON  /  encode_bytes, preloss, signed_check`

**[phase9/build.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase9/build.py)**<br>
Renders the webpage and builds the portable edition. Records cases, deduplicates chunks and embeds traces, weights, scripts and styles.<br>
`ENTRY POINT  /  encode, benchmark, inputs`

**[phase9/index.html](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase9/index.html)**<br>
Main browser template with controls, experiment panels and placeholders. Serve it through the builder for a usable page.<br>
`TEMPLATE`

**[phase9/studio.js](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase9/studio.js)**<br>
Manages experiment state, live requests and portable lookup, history, export and the animation loop.<br>
`BROWSER CODE`

**[phase9/disk.js](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase9/disk.js)**<br>
Draws the virtual disk and cluster map. Handles rotation, camera controls and the link between physical positions and selections.<br>
`BROWSER CODE`

**[phase9/network.js](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase9/network.js)**<br>
Computes prefix-model scores in JavaScript and draws the interactive candidate graph. Compare its predictions with the Python inference code.<br>
`BROWSER CODE`

**[phase9/showcase.js](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase9/showcase.js)**<br>
Coordinates the guided tour, race, path playback and signed verification. Uses the same active experiment as the recovery lab.<br>
`BROWSER CODE`

**[phase9/wall.js](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase9/wall.js)**<br>
Maps cluster state to palette frames for the virtual LED matrix and sends optional serial frames to a connected controller.<br>
`BROWSER CODE`

**[phase9/style.css](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase9/style.css)**<br>
Defines the core Studio layout, typography, controls and responsive presentation.<br>
`STYLES`

**[phase9/showcase.css](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase9/showcase.css)**<br>
Adds styling for the presentation features, including tour scenes, comparison panels and expanded visual displays.<br>
`STYLES`

**[phase9/inter.b64](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase9/inter.b64)**<br>
Encoded Inter font data embedded by the page builder so the portable application can render offline.<br>
`FONT`

**[phase9/Inter-LICENSE.txt](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase9/Inter-LICENSE.txt)**<br>
License terms accompanying the embedded Inter typeface. Keep them with any redistributed font assets.<br>
`LICENSE`

**[phase9/hardware/README.md](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase9/hardware/README.md)**<br>
Optional board setup, exact display assumptions, wiring reference, serial mapping and a host-side parser test.<br>
`GUIDE`

**[phase9/hardware/StudioMatrix/Panel.h](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase9/hardware/StudioMatrix/Panel.h)**<br>
Defines display positions and the frame parser. Checks the palette message and maps row order to serpentine pixels.<br>
`FIRMWARE`

**[phase9/hardware/StudioMatrix/StudioMatrix.ino](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/phase9/hardware/StudioMatrix/StudioMatrix.ino)**<br>
ESP32 sketch consuming the palette frames and driving the NeoPixel matrix. Clears the display when valid updates stop.<br>
`FIRMWARE`

**[test_phase9.py](https://github.com/sudip-005/Q-Recover/blob/1912117b377f1dde6d15def088960cb73d49fcd8/test_phase9.py)**<br>
Covers live Studio behaviour, simulation outcomes, model parity, integrity controls and the host-side serial protocol.<br>
`TEST  /  16 test functions`

## Reference · Troubleshooting and references

### Developer setup and tests

The compact environment is sufficient for recovery and Studio. Install a second environment when you want to train models or run every development check.

#### Create the development environment

Start a new Ubuntu terminal, or deactivate the compact environment first. Use a CPU build of PyTorch for this workflow. It can require a substantial download.

```bash
cd ~/q-lab/Q-Recover
python3.12 -m venv ../qr-dev
source ../qr-dev/bin/activate
python -m pip install --index-url https://download.pytorch.org/whl/cpu \
  torch==2.6.0
python -m pip install -r requirements-ml.txt -r requirements-protection.txt
python -m pip check
make
```

#### Verify optional test tools

```bash
node --version
g++ --version
command -v bwrap photorec mkntfs ntfscp
```

Use Node.js 22 or newer for the browser parity and Web Crypto checks. If it is missing or too old, install a supported Linux build from the Node.js download page in the references. Hardware is unnecessary. Some benchmark tests require user namespaces and the libntfs-3g.so.89 ABI.

#### Run and retain the summary

```bash
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python -m pytest -q -rs
git status --short
```

**Development run**<br>
315 passed on the tested Linux host with the ML dependencies. A full green suite checks behaviour on these tests. It cannot establish real-world accuracy.

**Compact run**<br>
311 passed and 4 skipped here. The Phase 8 and 9 subset alone passed all 53 checks. Use -rs to see exactly what your machine skipped.

> Install optional tools before treating a smaller pass count as equivalent. The reference host used Python 3.12.16 and Node.js 24.24.0. Other supported versions can yield different timings or generated bytes.

### Fix installation problems

Start at the first failed check. Re-run only that step after correcting it. Use a fresh output path when a previous attempt left files behind.

**No module named phase9**<br>
Check pwd, git rev-parse HEAD and ls phase9/serve.py. The module runner expects the repository root. A Phase 8 source ZIP omits Studio.

**Package not found**<br>
Check python -V and python -m pip --version. Use the active Python 3.12 environment. Install from the phase8 lock for Studio. Check package index access before changing pins.

**Missing decoder.so**<br>
Run make in the checkout. If jpeglib.h is missing, install the JPEG development headers. Rebuild after moving between systems using make -B.

**mkntfs not found**<br>
Install ntfs-3g and use command -v mkntfs. If installed under /usr/sbin, add that directory to your Bash PATH as shown below. Avoid running the app as root.

**PhotoRec unavailable**<br>
Check command -v photorec after installing testdisk. Restart the server from the same terminal so its child processes inherit the corrected PATH.

**Namespace denied**<br>
The benchmark needs a Linux configuration that permits unprivileged Bubblewrap namespaces. Use a compatible host for isolated trials. Preserve isolation and leave system protection settings in place.

**Checksum mismatch**<br>
Confirm the exact commit, LF endings and original weights. Inspect git diff and use a new Linux clone when uncertain. Do not regenerate the expected checksums in a verification run.

```bash
export PATH="/usr/sbin:/sbin:$PATH"
command -v mkntfs ntfscp photorec
python -m phase8.release
```

> Native Windows Python cannot directly load the Linux decoder.so built in WSL. Install, compile and execute in the same Linux environment. Use the Windows browser only for viewing.

### Fix a run or a web session

Use the symptom to decide whether the problem is with the server, input, filesystem or recovery policy.

**No website appears**<br>
Wait for the printed address. Keep the terminal running. In another Ubuntu shell try curl -fsS http://127.0.0.1:8090/ -o /dev/null. If the server is reachable there, check WSL connectivity and the browser address.

**Forbidden or stale tab**<br>
Use the exact 127.0.0.1 host and port printed by the current server. Reload after restarting it. The page and POST requests share a session-specific key.

**Port occupied**<br>
Stop your old process with Ctrl+C or use --port 8091 and open the new address. Leave other users’ processes alone.

**Import unavailable**<br>
Choose live mode. Portable HTML supports recorded cases. Check size, dimensions, single-scan baseline format and colour mode before retrying a JPEG.

**Timeout or busy**<br>
Let earlier runs finish. The server limits simultaneous workers to two and each worker to 45 seconds. Try one built-in sample. Compare its response with the failing custom case.

**Output already exists**<br>
Use a new directory or filename. Store old runs under their case IDs. Never reuse a nonempty folder for a second method.

**No verified output**<br>
Check reference_mode, counts and the final output reasons. In blind mode review is expected. Missing headers or partial files cannot become full merely by supplying a list.

**Unrecognized volume**<br>
Check that the input is a regular NTFS volume image, not a JPEG or a whole drive beginning with a partition table. Re-run the generated practice lab before diagnosing the source.

```bash
python -m phase6.reader --help
python -m phase9.serve --help
```

> When asking for help, share the exact command, branch, platform and redacted error. Keep image data, keys, private filenames, hashes and embedded previews out of public bug reports.

### Glossary and recording checklist

Use the same vocabulary when explaining the demonstration and when comparing historical research results.

**Sector / cluster**<br>
The index checks 512-byte sectors. A 4 KiB cluster contains eight of them. The allocation bitmap marks clusters that NTFS considers in use.

**Run / extent**<br>
A run spans adjacent storage locations. An extent gives an offset and a byte count. A file’s logical order can differ from ascending disk order.

**SOI / EOI**<br>
JPEG start-of-image and end-of-image markers. Their presence alone cannot establish that all intervening bytes belong together.

**Prefix / seam**<br>
A prefix consists of the bytes from the start of a file up to a given point. A seam is the boundary where a proposed continuation joins it. A visible jump might be an incorrect join or a real edge.

**GNN / MLP**<br>
A graph neural network exchanges information between connected items. A multilayer perceptron supplies a simpler independent scoring control in this study.

**Exact / intact**<br>
Exact means byte-identical to the expected original in the benchmark. Intact means all target bytes remain available under the workload’s definition.

**Coverage / error**<br>
Coverage counts what the policy approves out of eligible items. Error among approvals divides incorrect approvals by approvals. If that denominator is zero, the error is undefined.

**Seal / checkpoint**<br>
A seal fixes study inputs or rules by recording identifiers and digests. A checkpoint holds saved model parameters. Changing either changes the reproduction.

#### Minimum run record

Keep the commit, host and package versions, tool settings, source digest, output location, model and reference identifiers, per-status counts, warnings, wall time and any skipped checks. For a study also record distinct photographs, placement counts, workload, exclusions and prior exposure.

> Evidence, a replay, a new experiment and a stage demonstration each answer different questions. Label which one you are presenting.

### Source revision and validation

This edition documents the project at one fixed snapshot. Each linked source path opens at that revision. The instructions assume a separate clean workspace.

#### Project snapshot  /  28 December 2026

<https://github.com/sudip-005/Q-Recover/tree/1912117b377f1dde6d15def088960cb73d49fcd8>

The verified Git tree was 83476f647ba04b96ffcd3871ffafb404d9e23b8a. The directory counts come from all 333 tracked paths, including hidden files, model arrays, frontend assets and test code. Generated outputs, virtual environments and private evidence belong outside that count.

#### What was checked for this edition

**Local execution**<br>
On Linux x86-64, built the C decoder, exercised extraction, compared the baseline, graph and solver readers, generated the practice labs and inspected blind, digest and catalog reports. A signed synthetic original round trip matched byte for byte.

**Reproducibility**<br>
Verified the 312-entry payload, rebuilt and compared the public tables, tested a source ZIP and matched eight private aggregate outputs. No evaluation photographs were added to training.

**Studio**<br>
The loopback page returned HTTP 200. Live synthetic requests showed an exact review file, a wrong but readable file and a partial result. A synthetic JPEG sent through the custom path worked. A fresh portable build reproduced the outcome counts across all 312 scenarios.

**Limits of this check**<br>
Windows and WSL steps are guidance for the Windows user. The tested runtime was Linux. No physical ESP32, external drive, full data recollection, new model training or independent second host was used.

#### Platform references

<https://learn.microsoft.com/en-us/windows/wsl/install>

<https://learn.microsoft.com/en-us/windows/wsl/filesystems>

<https://learn.microsoft.com/en-us/windows/wsl/networking>

<https://nodejs.org/en/download>

<https://packages.ubuntu.com/noble/libjpeg-dev>
