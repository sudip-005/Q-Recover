# Q-Recover Studio · Phase 9

Explore deletion and JPEG recovery with a virtual NTFS disk, a 3D fragment graph and real reader comparisons. Choose a launch method below.

| Mode | How to start | What it runs |
| --- | --- | --- |
| **Offline demo** | Save [Q_Recover_Studio.html](Q_Recover_Studio.html) with **Download raw file** and open it in a recent desktop browser. | 312 recorded simulations, in-browser ranking and signed verification. Works without Python, an internet connection or hardware. |
| **Windows live website** | Double-click [run.cmd](run.cmd) in the extracted folder. | The website and Python backend start together. Supports your own JPEGs and live recovery. |
| **Linux live website** | Run `bash run.sh` in this directory and open [127.0.0.1:8090](http://127.0.0.1:8090/). | Python serves the website, creates disposable disk images and runs the reader. You can import a JPEG of your own. |

## Start the full application

### Windows 10 or 11 · x64

You can run the live Studio directly on Windows. Python is the only required installation. You can skip Python and open [the offline page](Q_Recover_Studio.html) if you just want the guided tour.

1. Install [Python 3.12 for Windows](https://www.python.org/downloads/release/python-31210/) using **Windows installer (64-bit)**. Keep pip and the Python launcher enabled and select **Add python.exe to PATH**. Skip this step if you have 64-bit Python 3.12.
2. [Download the project ZIP](https://github.com/sudip-005/Q-Recover/archive/refs/heads/main.zip). Right-click it and choose **Extract All**. Use a short writable path such as `C:\Projects`. You can also use an up-to-date Git checkout.
3. Open **Q-Recover-main → phase9** in File Explorer. Double-click [run.cmd](run.cmd). With file extensions hidden, look for **run** of type **Windows Command Script**.
4. Keep the console open while you use Studio. The launcher opens your default browser. If needed, open [127.0.0.1:8090](http://127.0.0.1:8090/) in Edge or Chrome.
5. Choose **Demo tour** or **Target file → Import JPEG**. Stop Studio with **Ctrl+C**. Start it again with the same launcher.

On first launch, Studio downloads the [pinned Windows packages](windows/requirements.txt) into its own environment. Later launches reuse it. The included x64 decoder and blank NTFS image work without Ubuntu, WSL, Docker, a compiler, or a physical drive. The optional PhotoRec lane requires `photorec_win.exe` on PATH. With that lane unavailable, the two built-in readers still run.

**If you have only the phase9 folder**, keep its name. On first launch [the helper](windows/fetch_reader.py) downloads a pinned GitHub archive, checks its inventory and file hashes, then caches the shared reader and models under `.runtime-win`. The full ZIP avoids that download.

<details>
<summary>Windows troubleshooting and checks</summary>

Run these commands individually in PowerShell from the extracted `phase9` folder.

```powershell
py -3.12 --version
.\run.cmd --test
.\run.cmd --port 8091
```

- If port 8090 is busy, the last command starts Studio at [127.0.0.1:8091](http://127.0.0.1:8091/).
- If Python cannot be found, rerun the 64-bit installer and enable the launcher and PATH options. Reopen the terminal.
- If the project moved, close Studio and rename `.venv-win` to `.venv-win-old` before restarting. The launcher creates a new environment.
- If downloads are blocked, use the offline HTML page. A decoder or policy checksum error calls for a fresh ZIP. Keep the integrity checks enabled.

[Windows build notes](windows/README.md) · [Windows test workflow](../.github/workflows/studio-windows.yml)

</details>

### Linux · x86-64

Use Ubuntu 24.04 or a compatible system. Install the system tools once.

```bash
sudo apt-get update
sudo apt-get install -y git python3.12 python3.12-venv build-essential libjpeg-dev ntfs-3g testdisk
```

For a fresh copy, run these commands. If you already have the latest repository, start with the `cd` line.

```bash
git -c core.autocrlf=false clone --depth 1 --branch main https://github.com/sudip-005/Q-Recover.git
cd Q-Recover/phase9
bash run.sh
```

Wait for **Open http://127.0.0.1:8090/**. Keep the terminal running and open that address in your browser. Choose **Demo tour**, then **Delete & recover**. Stop the server with **Ctrl+C**. To restart, run `bash run.sh` again. If the port is occupied, run `bash run.sh --port 8091` and open the address it prints.

- **First launch** creates `.venv/`, installs the pinned Python requirements and compiles the JPEG decoder. Internet access is needed for initial package downloads. No Node build step, GPU or ESP32 is required.
- **Full checkout** reuses the [shared recovery code](../phase6/reader.py) and [three trained models](../results/phase41/models/) from the parent project. Running `bash phase9/run.sh` at the repository root works too.
- **Only this folder** also works. Keep its name `phase9`. On first launch Git fetches the [Phase 8 source](https://github.com/sudip-005/Q-Recover/tree/2afc06295d19322d0eedea51e43e2f78e2396c07) into `.runtime/` and checks its Git tree before using it. Later launches reuse that local copy. Use a full checkout if GitHub access is unavailable during setup.
- **Missing comparison lane** means PhotoRec may be absent. Install TestDisk and check `command -v photorec`. The other readers can still run.

## Where each subphase lives

The [website template](frontend/index.html) and shared styles live in [frontend](frontend/). The [builder](build.py) assembles the scripts and injects the data for both modes. Open the portable file or the local URL instead of opening the unbuilt template.

| Subphase | What to try |
| --- | --- |
| [9.1 Dashboard](frontend/9.1-dashboard/) | Set up an experiment in Recovery lab. Compare the last 20 runs, inspect hashes and byte ranges, or export JSON. |
| [9.2 Virtual disk](frontend/9.2-virtual-disk/) | Rotate, zoom or expand the 3D platter. Switch to a flat map and select clusters or a row in File fragments. |
| [9.3 Deletion and damage](frontend/9.3-deletion-and-damage/) | Place a JPEG in one to eight runs. Simulate releasing its clusters, flipping scan bits or overwriting tail clusters. |
| [9.4 GNN explorer](frontend/9.4-gnn-explorer/) | Rotate the 3D candidate graph. Select a node or step through candidates to inspect its outgoing scores and Stop action. |
| [9.5 Reader comparison](frontend/9.5-reader-comparison/) | Race Q-Recover, the Phase 3 baseline and PhotoRec on one image. Switch between intact and all placements in the Phase 8 benchmark. |
| [9.6 Integrity lab](frontend/9.6-integrity-lab/) | Compare raw bytes and SHA-256, test the saved signed record, inspect a corrected bit and download only a verified JPEG. |
| [9.7 Interactive 3D paths](frontend/9.7-recovery-path/) | Play the exported path in gold. Inspect decoder-blocked actions in red. |
| [9.8 LED wall](frontend/9.8-led-wall/) | Map the same disk to a virtual 16 × 16 matrix or [mirror it to an ESP32](hardware/README.md). |

## Backend and tests

| Component | Responsibility |
| --- | --- |
| [run.cmd](run.cmd), [run.sh](run.sh) and [serve.py](serve.py) | Prepare the environment and start the local Python service. The existing `python -m phase9.serve` entry point remains available. |
| [backend/serve.py](backend/serve.py) | Serve the page at `GET /` and dispatch `POST /trial/…` requests to bounded, temporary workers. |
| [backend/engine.py](backend/engine.py) | Validate input, place and damage fragments, run the recovery engine and collect evidence. |
| [backend/compare.py](backend/compare.py) | Compare the three readers against a shared fixture and check pre-loss evidence separately. |
| [tests](tests/test_phase9.py) | Run `.\run.cmd --test` on Windows or `bash run.sh --test` on Linux to check the backend, graph, portable page, integrity checks and display protocol. Node.js 22+ and g++ enable the optional browser parity and hardware parser checks. |
| [hardware](hardware/) | Optional ESP32 firmware and setup. The on-screen wall works without a board. |

**Blind automatic approval remains disabled.** A quiet warning screen cannot prove that a recovered JPEG matches the pre-loss original.

## A three-minute presentation

Open the local site or the portable HTML file. For a presentation away from your laptop, bring the HTML on a USB drive. Use a browser with JavaScript, Canvas 2D, gzip DecompressionStream and Web Crypto with Ed25519. The portable page runs without a network connection. The optional panel is the only part that needs extra hardware.

Select **Demo tour** in the Recovery lab. The green button advances one scene at a time. Wait for a run to finish before advancing. The tour uses synthetic files and leaves your real disks alone. The portable page replays actual reader outputs. Both modes calculate neural rankings and check the signed result in the browser. The local Python version runs the readers again.

| Time | Click or show | What to say |
| --- | --- | --- |
| 0:00 | **Demo tour** | “This JPEG occupies five separate runs. Other data sits between them.” Rotate the disk. Use 2D for exact cluster locations. |
| 0:20 | **Delete & recover** | “The file's clusters become available for reuse. The reader sees surviving bytes and has no map of where the pieces belong.” The original is kept separately for grading. |
| 0:45 | **Show 3D path** | “The neural network ranks possible joins. The decoder and beam search check them. Gold follows the recovered file in order.” Drag to rotate or use Play path to repeat. |
| 1:10 | **Race readers** | “The first reader to finish may recover nothing.” In this sample, Q-Recover matched all 157,845 bytes, Phase 3 exported a 4 KiB prefix and PhotoRec found no target. The historical benchmark below is a different experiment. |
| 1:35 | **Flip one bit** | The tour switches to a four-run case. Ask which preview is correct before revealing the different digests. “Both images open. One byte differs and the visual check stayed quiet.” |
| 2:00 | **Verify signed copy** | “The lab saved a signed record before the loss. The proposed one-bit repair must pass the signature and the original hash.” For this fixture the changed byte is at offset 156326. Show the highlighted bit and optionally choose **Download verified JPEG**. |
| 2:25 | **Overwrite tail** | The tour replaces 25% of the clusters rounded up. “Red lights show damage. We have a 4 KiB prefix. A signature cannot recreate missing data.” |
| 2:45 | **Show history**, **Export JSON**, **Finish** | Compare exact, mismatched and partial blind output. Point out that the signed repair is a separate result. Finish restores the default case. |

The history is stored in memory for the tab. Use **Clear** before another presentation. Editing the case manually exits the tour. Use **Exit** to explore independently.

### Audience questions to try

- **What if the file is contiguous?** Select one fragment, no damage and run the Blue Ridge sample. All three readers recovered this case in the portable build.
- **Does the neural network always win?** Select seven fragments, no damage. Q-Recover retained only a prefix. Avoid using a handful of demonstration cases to claim generalization.
- **What if four bits change?** With Blue Ridge and four fragments, select Bit flips and move the control to 4. The output decodes, but the signed check fails and download stays locked.
- **Can the system recover everything?** Set Overwrite to 100%. No target header survives. The graph may still contain unrelated runs.

Focus the disk or graph and use the arrow keys, or drag to rotate. The disk controls include zoom, camera reset, pause and expanded view. Escape leaves expanded view. The interface respects reduced-motion preferences.

## Run on your own JPEG

Open [the local studio](http://127.0.0.1:8090/) in your browser. Choose **Target file** and **Import JPEG**. Use a trusted single-scan baseline RGB or grayscale JPEG, 32 KiB to 1 MiB, up to 4 million pixels and at least 48 pixels per side. Stop the server with Ctrl+C. Use `--port 8091` if needed.

The server listens only on loopback and accepts JPEG bytes without a user-supplied filesystem path. It prepares the graph when settings change and starts a fresh run when requested. The worker uses temporary files and a 45-second time limit. Cancellation discards the result in the browser. A worker already running can finish before its temporary directory is removed. The source file is never changed. Keep this local demonstration off public networks.

History exists only in the current tab. Exported JSON includes filenames, hashes, damage settings and recovery evidence. It excludes thumbnails and file contents. Review the metadata before sharing.

## How the experiment works

- **Placement.** The [simulator](backend/engine.py) copies a checked, empty 16 MiB NTFS image into a temporary directory. It reads the allocation bitmap, places generated background bytes and unrelated JPEG runs, and scatters the target into free space. The switch models deletion logically. It does not delete operating system files or simulate NTFS directory updates. The platter is an illustration of 4,096 logical clusters, each 4 KiB.
- **Faults.** Bit flips affect 1, 2, 4, 8, 32 or 100 distinct bytes within the scan, preserving the first cluster and end marker. Overwrite replaces the last 5, 10, 25, 50, 75 or 100 percent of the file's clusters, rounded up. Inputs and damage seeds are fixed so the presentation is repeatable.
- **Evidence.** The blind reader receives the image without the target map, original file or a reference index. Studio checks each output against its physical extents and compares bytes to the lab original only after search. An exact match is a lab measurement. A decodable review candidate can still be wrong. Incomplete output never gets a fabricated preview.
- **Graph.** The [browser implementation](frontend/9.4-gnn-explorer/network.js) executes the three frozen networks on reader features, pools incoming messages by maximum, and checks the mean logits against Python within 0.0001. It displays a per-source softmax including Stop and blocked actions. These are relative scores. A high score does not establish integrity. The 3D graph shows candidate relationships. Step through visits disk order, which can differ from the search path.
- **Playback.** The progress animation illustrates stages after an engine run. Its duration is independent of computation time. The portable build replays stored reader outputs and recomputes the graph scores in the browser. The local service also executes the reader on demand.

### How to interpret the comparisons

Studio times each reader separately on the same read-only image, in order. The Python readers run in-process and the PhotoRec measurement includes subprocess startup. The [comparison code](backend/compare.py) uses the project's free-space JPEG settings and checks output extents against source bytes before grading the target at its header. All three readers were available when the portable cases were built. Durations illustrate single measurements on the build host and vary with system load. Replay scales those durations for viewing.

The saved [Phase 8 table](../results/phase8/TABLES.md) covers 83 volumes. For Q-Recover, 721 exact results among 743 intact placements give 97.04%. Including 192 damaged or unavailable placements changes the denominator to 935 and the percentage to 77.11%. The five search strategies below the table share a graph and use their own separate experiment.

### Verification and export

Studio creates a temporary Ed25519 key and saves a detached copy of the 91-byte [protection record](../phase6/protect.py) before simulating loss. No private key is bundled. The blind readers have no reference. After the search, a full candidate can be checked using that saved record. The verified repair path is separate from the blind result.

The portable page deduplicates actual reader output in 4 KiB chunks. It reassembles only these output bytes, checks their size and hash, applies at most one bit correction, and independently verifies the Ed25519 signature and original digest before enabling JPEG download. A manually supplied digest is a separate comparison and cannot enable export. The key and reference travel with this classroom demonstration. For real evidence a trusted key or reference must be kept separately before loss. See [the integrity study](../INTEGRITY.md).

## Rebuild and verify

On Linux with a full checkout, run the following from inside `phase9/` after the launcher has completed setup. Choose a fresh output filename. Building the portable page runs 312 cases across three generated JPEGs, eight fragment counts and thirteen damage settings. The builder embeds compressed traces, sample images, model weights, JavaScript, CSS and [Inter with its license](frontend/Inter-LICENSE.txt). It takes several minutes. The page does not load remote assets.

```bash
bash run.sh --test
(cd .. && phase9/.venv/bin/python -m phase9.build ../Q_Recover_Studio.html)
(cd .. && phase9/.venv/bin/python -m phase8.release)
```

Use Node.js 22 or later for the browser parity and Web Crypto tests, and g++ for the firmware parser test. Studio uses its packaged NTFS template. The wider Linux benchmark suite still needs `mkntfs`. The complete repository test suite additionally requires the [development dependencies](../PHASE8.md).

The generated page is written next to the repository. After changing the frontend, rebuild and replace the tracked portable page once you have checked it. The tests check every bundled script and all 312 case keys.

The demonstration includes unsuccessful cases. In the reference build, 16 outputs matched, 47 full candidates differed, 225 were partial and 24 had no target output. The signed demonstration separately verified 16 clean candidates and 16 corrected single-bit candidates. The other 31 differing full outputs stayed locked. These deliberately selected synthetic scenarios do not estimate real-world recovery accuracy or generalization. The demonstration adds no new evidence for automatic approval.
