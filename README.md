# ![Q-Recover · Find the fragments. Rebuild the photo. Verify the bytes.](docs/assets/recovery.svg)

<p align="center">
  <a href="#try-the-demo"><strong>Try the demo</strong></a> &nbsp;·&nbsp;
  <a href="#run-studio-locally"><strong>Run locally</strong></a> &nbsp;·&nbsp;
  <a href="#how-recovery-works"><strong>How it works</strong></a> &nbsp;·&nbsp;
  <a href="#research-results"><strong>Results</strong></a> &nbsp;·&nbsp;
  <a href="docs/Q_Recover_Manual.pdf"><strong>92-page manual</strong></a>
</p>

**Could you spot a single wrong bit in a photograph that still opens?** Q-Recover reconstructs deleted JPEGs from scattered fragments on small NTFS volume images. Its interactive lab lets you break a photo into pieces, watch a graph neural network rank possible joins and check the recovered bytes against the original.

> [!IMPORTANT]
> **Research software · Phases 1–9**
>
> A photo can look perfect and still contain damaged bytes. Q-Recover keeps blind results in review. Automatic approval without independent evidence remains disabled.

## Try the demo

**No installation, spare disk or special hardware needed.** Open the [portable Studio file](phase9/Q_Recover_Studio.html) on GitHub, choose **Download raw file**, then open the saved HTML in a recent desktop browser. If you already cloned the full repository, open `phase9/Q_Recover_Studio.html` directly.

Choose **Demo tour** in **Recovery lab**. Advance with the green button after each run finishes.

| Action | What to look for |
| --- | --- |
| **Delete & recover** | Five pieces of *Blue Ridge.jpg* survive after deletion. Drag the 3D disk or switch to the flat cluster map. |
| **Show 3D path** | Follow the gold path through the graph. Select a node to inspect the next possible joins. Red marks moves blocked by the JPEG decoder. |
| **Race readers** | On this example Q-Recover finds all 157,845 bytes, the Phase 3 reader keeps a 4 KiB prefix and PhotoRec finds no target. |
| **Flip one bit** | The tour switches to a four-fragment photo. Compare the previews before revealing the two different hashes. |
| **Verify signed copy** | A record saved before the simulated loss lets the lab correct one bit at byte offset 156,326 and verify the original bytes. |
| **Overwrite tail** | Watch what happens when the final clusters disappear. A signature cannot replace missing data. |
| **Show history** | Compare the three outcomes and export JSON before closing the tab. |

The portable page replays **312 recorded cases** and computes graph scores and signature checks in your browser. The [live Python service](#run-studio-locally) runs the readers again and accepts your own test JPEG. Both use disposable simulations. The optional [ESP32 display](phase9/hardware/README.md) mirrors the virtual LED wall.

[Three-minute presentation script](phase9/README.md#a-three-minute-presentation) · [Interactive manual download](docs/Q_Recover_Manual.html) · [Browse the manual on GitHub](docs/Q_Recover_Manual.md)

## Run Studio locally

### Windows 10 or 11 · x64

1. Install [Python 3.12 for Windows](https://www.python.org/downloads/release/python-31210/) using **Windows installer (64-bit)**. Select **Add python.exe to PATH**.
2. [Download the ZIP](https://github.com/sudip-005/Q-Recover/archive/refs/heads/main.zip), choose **Extract All**, and open **Q-Recover-main → phase9**.
3. Double-click [run.cmd](phase9/run.cmd). Keep the console open. The browser opens automatically at [127.0.0.1:8090](http://127.0.0.1:8090/).

The first launch installs the required Python packages. The live backend and website run together on Windows without Ubuntu or WSL. Choose **Demo tour** or try your own JPEG below. [Windows help and tests](phase9/README.md#windows-10-or-11--x64).

### Linux · x86-64

These commands use Ubuntu 24.04 and Python 3.12.

```bash
sudo apt-get update
sudo apt-get install -y git python3.12 python3.12-venv build-essential \
  libjpeg-dev ntfs-3g testdisk bubblewrap
git -c core.autocrlf=false clone --branch main https://github.com/sudip-005/Q-Recover.git
cd Q-Recover
```

Launch the frontend and backend together.

```bash
bash phase9/run.sh
```

The [phase9 folder](phase9/) contains [all eight subphases](phase9/frontend/), the [Python backend](phase9/backend/), browser assets, the offline page and tests. The launcher creates a local Python environment on the first run and builds the native decoder. Inside `phase9/` you can simply run `bash run.sh`.

Open **[http://127.0.0.1:8090/](http://127.0.0.1:8090/)** on the same computer. Keep the terminal open. Stop the service with **Ctrl+C**. If the port is busy, run `bash phase9/run.sh --port 8091` and use the printed address.

### Try a photo you own

Choose **Target file → Import JPEG**. Use a trusted, baseline, single-scan RGB or grayscale JPEG from 32 KiB to 1 MiB, at least 48 pixels per side and at most four million pixels. Start with one fragment and no damage. Repeat with five fragments, then introduce one bit flip. Compare the hashes in **History**.

<details>
<summary><strong>Restart Studio, build a portable copy or fix a missing dependency</strong></summary>

On Windows, double-click [run.cmd](phase9/run.cmd) again. On Linux, use these commands at the repository root.

```bash
command -v mkntfs ntfscp photorec
bash phase9/run.sh
```

- **Missing decoder** — Run `make -B` with the libjpeg development headers installed.
- **PhotoRec unavailable** — Install TestDisk and restart Studio from a shell where `photorec` is on PATH.
- **Import JPEG missing** — Use the local server. The portable file contains fixed cases.
- **Rebuild the portable page** — Run `phase9/.venv/bin/python -m phase9.build ../Q_Recover_Studio.html`. Choose a fresh filename and allow several minutes for all 312 cases.

[Windows setup and troubleshooting](phase9/README.md#windows-10-or-11--x64) · [Studio requirements and controls](phase9/README.md)

</details>

## How recovery works

Deleting a file can release its clusters while leaving the bytes behind. The reader must work out which pieces belong together and which order restores the JPEG. In the five-fragment demo, **the last piece is the first one on disk**.

![The five fragments appear on disk as F5, F1, F3, F2, F4. File order starts at clusters 813, 3214, 1305, 3733 and 165.](docs/assets/fragment-order.svg)

The diagram uses the recorded *Blue Ridge.jpg* run. Each NTFS cluster is 4,096 bytes. Four pieces contribute 32,768 bytes each, and the final piece contributes 26,773 bytes. The total is **157,845 bytes**.

| Stage | Decision | Implementation |
| --- | --- | --- |
| Find | Which free clusters contain a JPEG header or a possible continuation? | [Carver](baseline/carve.py) · [Native decoder](baseline/decoder.c) |
| Connect | Which runs could follow each other? Each run becomes a node. A directed edge represents a possible join. | [Graph builder](phase4/graph.py) · [Prefix evidence](phase4/context.py) |
| Rank | Which next piece has the strongest support from the current bytes and possible later joins? The model also scores stopping. | [Prefix GNN](phase4/prefix_score.py) · [Frozen weights](results/phase41/models/) |
| Search | Keep up to four promising paths and check JPEG structure, overlaps and conflicting claims. The default budget is 512 evaluations per header. | [Beam search](phase5/search.py) · [Export checks](phase4/acceptance.py) |
| Review | Check the exported bytes against their source ranges. Use independent evidence to verify a file or retain matching ranges. | [Reader](phase6/reader.py) · [Block catalog](phase6/catalog.py) · [Viewer](phase6/viewer.py) |

## Run a real recovery exercise

For the research commands below, use the Linux environment and a terminal at the repository root. The following commands generate a **16 MiB NTFS practice image** and run the same reader twice. Use new output directories each time.

```bash
source phase9/.venv/bin/activate
python -m phase8.demo ../lab8
python -m phase6.reader ../lab8/example.img ../review-a
python -m phase6.reader ../lab8/example.img ../verified-a \
  --known-sha256 ../lab8/trusted.txt
```

Open `../lab8/Q_Recover_Phase8_Demo.html` for a side-by-side view. For the underlying reports, open `../review-a/index.html` and `../verified-a/index.html`.

| Example | Blind review | With trusted original hashes |
| --- | --- | --- |
| Split photo | Full candidate | **Complete** · original bytes match |
| Wrong join | Full candidate that opens | **Rejected** · header and body came from different photos |
| Missing tail | Partial prefix | **Partial** · the remaining bytes are unavailable |

Read `outputs[].status` and `outputs[].reason` in `report.json` for the final decision. A nested beam result describes an earlier search step. Keep reports private because they include metadata and previews.

<details>
<summary><strong>Work on an authorized NTFS volume copy</strong></summary>

Use an unmounted, read-only **regular file** with NTFS starting at byte zero. Write output to separate storage. This research reader supports volumes up to 256 MiB, 4 KiB clusters and aligned baseline JPEGs up to 4 MiB. The standard search is bounded to 256 graph runs and eight runs per file. Live drives and whole-disk dumps containing a partition table fall outside this workflow.

```bash
# Intact file with a known path inside NTFS
python recover.py volume.img /photo.jpg ../extracted.jpg

# Deleted file with no prior index
python -m phase6.reader volume.img ../review-deep --deep

# Independent whole-file inventory, one SHA-256 digest per line
python -m phase6.reader volume.img ../verified --known-sha256 trusted.txt

# Trusted catalog of original files and 512-byte ranges
python -m phase6.reader volume.img ../ranges --block-index trusted-blocks.json
```

Run the mode that fits your evidence. Use `--deep` separately from trusted verification. A missing entry in an incomplete inventory can cause rejection. Preserve the offsets of verified ranges and leave gaps explicit. Never create an integrity reference from the candidate being checked.

[Catalog and range guide](PHASE61.md) · [Independent reads](TRANSFER.md) · [Optional pre-loss protection](INTEGRITY.md)

</details>

## Research results

**How often did the recovered bytes match?** Three readers saw the same 83 primary NTFS images. The 225 photographs recur across layouts, giving 935 placements. Of these, 743 retained every original byte and 192 were damaged or unavailable.

| Reader | Exact among intact | Exact among all | Wrong full candidates | Partials |
| --- | ---: | ---: | ---: | ---: |
| **Q-Recover** | **721/743 · 97.04%** | **721/935 · 77.11%** | 54 | 149 |
| Phase 3 baseline | 461/743 · 62.05% | 461/935 · 49.30% | 12 | 451 |
| PhotoRec 7.2 | 54/743 · 7.27% | 54/935 · 5.78% | 0 | 0 |

These are controlled JPEG workloads. The evaluator could compare full candidates to the originals after recovery. The blind reader did not have that evidence during search. The demo grid is a separate teaching exercise.

### Why verification matters

- **Silent damage.** In a separate 420-photo test, 149 single-bit faults failed JPEG validation. Of the remaining 271 corrupted images, only 29 raised a warning. **242 errors went undetected.** The same checks flagged 16 clean controls.
- **Generalization.** A separate camera-tag audit recovered 20/32 intact photos blindly. The revised GNN improved join ranking, but its whole-file advantage over the matched MLP remained inconclusive.
- **Prior protection.** A signed record created before loss and a separately trusted public key enabled 420/420 exact single-bit restorations in a controlled test. That result depends on prior preparation.

**The 1% error target for blind automatic approval remains unmet.** With zero blind approvals, error among approved files is undefined.

[Full tables](results/phase8/TABLES.md) · [Manuscript](MANUSCRIPT.md) · [Cross-phase audit](AUDIT.md) · [Integrity study](INTEGRITY.md)

## Project map

| Phase | Question | Guide and evidence |
| --- | --- | --- |
| 1 · Extraction | Can we copy an intact JPEG without changing its source? | [Protocol](PROTOCOL.md) · [Reader](recover.py) |
| 2 · Benchmark | Can we recreate deletion and fragmentation with known answers? | [300-photo pilot](PHASE2.md) · [Counts](phase2_results.json) |
| 3 · Carving | How much can we recover without a filename? | [Baseline and PhotoRec](PHASE3.md) · [Validation](results/validation.json) |
| 3.5 · Robustness | What if the gaps contain unrelated bytes, or pieces were overwritten? | [Study](PHASE35.md) · [Follow-up](results/phase35/followup/README.md) |
| 4 · Graph ranking | Can a model identify the next fragment on unseen photos? | [GNN](PHASE4.md) · [4.1 transfer](results/phase41/README.md) · [4.2 safeguards](results/phase42/README.md) |
| 5 · Search | Which solver finds the best valid path under a fixed budget? | [Five solvers](PHASE5.md) · [5.1 audit](results/phase51/README.md) |
| 6 · Confidence | When should we withhold a full image or save only a verified range? | [Review](PHASE6.md) · [6.1 localization](PHASE61.md) |
| 7 · Evaluation | What survives new workloads and single-bit damage? | [Locked evaluation](PHASE7.md) · [7.1 audit](AUDIT.md) · [7.2 deep review](TRANSFER.md) · [7.3 integrity](INTEGRITY.md) |
| 8 · Reproduction | Can someone else verify the research tables? | [Release guide](PHASE8.md) · [Anonymous counts](results/phase8/groups.csv) |
| 9 · Studio | Can we see the whole process, including failures? | [9.1–9.8 tour](phase9/README.md) · [Web application](phase9/) · [LED wall](phase9/hardware/README.md) |

## Verify the project

Run these checks from the repository root with the compact environment active. Use Node.js 22 or newer for all Studio checks. The public table comparison uses anonymous counts. A successful `cmp` prints nothing.

```bash
source phase9/.venv/bin/activate
python -m phase8.release
python -m phase8.tables --out ../recomputed8.md
cmp results/phase8/TABLES.md ../recomputed8.md
python -m pytest -q -rs test_phase1.py test_phase8.py phase9/tests
```

The Phase 8 inventory covers **312 files**. The source ZIP contains the research release. For the animated README, Studio and the manuals, use the full checkout. The [original Phase 8 branch](https://github.com/sudip-005/Q-Recover/tree/phase-8) retains the earlier README and source package.

<details>
<summary><strong>Run the full development suite</strong></summary>

Use Node.js 22 or newer and g++ for browser and serial-protocol checks. Some tests also require Bubblewrap with unprivileged user namespaces and `libntfs-3g.so.89`. From the repository root, create a separate development environment.

```bash
python3.12 -m venv ../qr-dev
source ../qr-dev/bin/activate
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0
python -m pip install -r requirements-ml.txt -r requirements-protection.txt
make
python -m pytest -q -rs
```

Check skipped tests before comparing runs. Historical photo archives and private answer keys are separate from the public repository. A successful replay confirms the stored results. New accuracy claims require independently held-out data.

</details>

## Documentation

| Resource | Best use |
| --- | --- |
| [Manual on GitHub](docs/Q_Recover_Manual.md) · [PDF](docs/Q_Recover_Manual.pdf) | Read the complete guide. Start on page 5 for setup, page 53 for review or page 83 for the presentation. |
| [Searchable offline manual](docs/Q_Recover_Manual.html) | Download the HTML, open it locally and search by filename, command or symptom. |
| [File index](docs/Repository_File_Index.csv) | Look up the purpose, location and GitHub source of each of the 333 files in the documented [Phase 9 snapshot](https://github.com/sudip-005/Q-Recover/tree/1912117b377f1dde6d15def088960cb73d49fcd8). |
| [Command reference](docs/Command_Reference.md) | Check arguments and subcommands for 82 Python entry points. |

The manuals and file index describe the original Phase 9 snapshot. For current paths and one-command startup, use the [Studio folder guide](phase9/README.md). The earlier `python -m phase9.serve` command still works from the repository root with an activated environment.
