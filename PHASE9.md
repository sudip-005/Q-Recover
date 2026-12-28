# Q-Recover Studio · Phase 9.1–9.8

Run a three-minute JPEG recovery demonstration using synthetic data. Studio keeps the existing [reader](phase6/reader.py), [three prefix GNNs](results/phase41/models/) and [Phase 8 release](PHASE8.md) unchanged. **Blind automatic acceptance stays disabled.** No training, recalibration or access to reserved photographs is involved.

| Subphase | What to try |
| --- | --- |
| 9.1 Dashboard | Set up an experiment in Recovery lab. Compare the last 20 runs, inspect hashes and byte ranges, or export JSON. |
| 9.2 Virtual disk | Rotate, zoom or expand the 3D platter. Switch to a flat map and select clusters or a row in File fragments. |
| 9.3 Deletion and damage | Place a JPEG in one to eight runs. Simulate releasing its clusters, flipping scan bits or overwriting tail clusters. |
| 9.4 GNN explorer | Rotate the 3D candidate graph. Select a node or step through candidates to inspect its outgoing scores and Stop action. |
| 9.5 Reader comparison | Race Q-Recover, the Phase 3 baseline and PhotoRec on one image. Switch between intact and all placements in the Phase 8 benchmark. |
| 9.6 Integrity lab | Compare raw bytes and SHA-256, test the saved signed record, inspect a corrected bit and download only a verified JPEG. |
| 9.7 Interactive 3D paths | Play the exported path in gold. Inspect decoder-blocked actions in red. |
| 9.8 LED wall | Map the same disk to a virtual 16 × 16 matrix or [mirror it to an ESP32](phase9/hardware/README.md). |

## A three-minute presentation

Open the private web app in your account or download the portable HTML and open it in a recent desktop browser. For a presentation away from your laptop, bring the HTML on a USB drive. Use a browser with JavaScript, Canvas 2D, gzip DecompressionStream and Web Crypto with Ed25519. The portable page runs without a network connection. The optional panel is the only part that needs extra hardware.

Select **Demo tour** in the Recovery lab. The green button advances one scene at a time. Wait for a run to finish before advancing. The tour uses synthetic files and leaves your real disks alone. The hosted and portable pages replay actual reader outputs. They calculate neural rankings and check the signed result in the browser. The local Python version runs the readers again.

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

The local Python service runs the full reader. Install PhotoRec from TestDisk for all three race lanes. Studio shows Unavailable for a missing PhotoRec executable. Use Linux x86-64 with Python 3.12, a C compiler, Make, libjpeg development headers and NTFS-3G tools including `mkntfs` on PATH. Run from the root of the phase-9 checkout. The [Phase 8 environment](PHASE8.md#fast-public-check) with its full requirements is sufficient.

```bash
python3.12 -m venv ../qr9
. ../qr9/bin/activate
python -m pip install -r phase8/requirements.txt
make
python -m phase9.serve
```

Open [the local studio](http://127.0.0.1:8090/) in your browser. Choose **Target file** and **Import JPEG**. Use a trusted single-scan baseline RGB or grayscale JPEG, 32 KiB to 1 MiB, up to 4 million pixels and at least 48 pixels per side. Stop the server with Ctrl+C. Use `--port 8091` if needed.

The server listens only on loopback and accepts JPEG bytes without a user-supplied filesystem path. It prepares the graph when settings change and starts a fresh run when requested. The worker uses temporary files and a 45-second time limit. Cancellation discards the result in the browser. A worker already running can finish before its temporary directory is removed. The source file is never changed. Keep this local demonstration off public networks.

History exists only in the current tab. Exported JSON includes filenames, hashes, damage settings and recovery evidence. It excludes thumbnails and file contents. Review the metadata before sharing.

## How the experiment works

- **Placement.** The [simulator](phase9/engine.py) formats a disposable 16 MiB NTFS image. It reads the allocation bitmap, places generated background bytes and unrelated JPEG runs, and scatters the target into free space. The switch models deletion logically. It does not delete operating system files or simulate NTFS directory updates. The platter is an illustration of 4,096 logical clusters, each 4 KiB.
- **Faults.** Bit flips affect 1, 2, 4, 8, 32 or 100 distinct bytes within the scan, preserving the first cluster and end marker. Overwrite replaces the last 5, 10, 25, 50, 75 or 100 percent of the file's clusters, rounded up. Inputs and damage seeds are fixed so the presentation is repeatable.
- **Evidence.** The blind reader receives the image without the target map, original file or a reference index. Studio checks each output against its physical extents and compares bytes to the lab original only after search. An exact match is a lab measurement. A decodable review candidate can still be wrong. Incomplete output never gets a fabricated preview.
- **Graph.** The [browser implementation](phase9/network.js) executes the three frozen networks on reader features, pools incoming messages by maximum, and checks the mean logits against Python within 0.0001. It displays a per-source softmax including Stop and blocked actions. These are relative scores. A high score does not establish integrity. The 3D graph shows candidate relationships. Step through visits disk order, which can differ from the search path.
- **Playback.** The progress animation illustrates stages after an engine run. Its duration is independent of computation time. The portable build replays stored reader outputs and recomputes the graph scores in the browser. The local service also executes the reader on demand.

### How to interpret the comparisons

Studio times each reader separately on the same read-only image, in order. The Python readers run in-process and the PhotoRec measurement includes subprocess startup. The [comparison code](phase9/compare.py) uses the project's free-space JPEG settings and checks output extents against source bytes before grading the target at its header. All three readers were available when the portable cases were built. Durations illustrate single measurements on the build host and vary with system load. Replay scales those durations for viewing.

The saved [Phase 8 table](results/phase8/TABLES.md) covers 83 volumes. For Q-Recover, 721 exact results among 743 intact placements give 97.04%. Including 192 damaged or unavailable placements changes the denominator to 935 and the percentage to 77.11%. The five search strategies below the table share a graph and use their own separate experiment.

### Verification and export

Studio creates a temporary Ed25519 key and saves a detached copy of the 91-byte [protection record](phase6/protect.py) before simulating loss. No private key is bundled. The blind readers have no reference. After the search, a full candidate can be checked using that saved record. The verified repair path is separate from the blind result.

The portable page deduplicates actual reader output in 4 KiB chunks. It reassembles only these output bytes, checks their size and hash, applies at most one bit correction, and independently verifies the Ed25519 signature and original digest before enabling JPEG download. A manually supplied digest is a separate comparison and cannot enable export. The key and reference travel with this classroom demonstration. For real evidence a trusted key or reference must be kept separately before loss. See [the integrity study](INTEGRITY.md).

## Rebuild and verify

Choose a fresh output filename. Building the portable page runs 312 cases across three generated JPEGs, eight fragment counts and thirteen damage settings. The builder embeds compressed traces, sample images, model weights, JavaScript, CSS and [Inter with its license](phase9/Inter-LICENSE.txt). It takes several minutes. The page does not load remote assets.

```bash
python -m phase9.build ../Q_Recover_Studio.html
python -m pytest -q test_phase9.py
python -m phase8.release
```

Use Node.js 22 or later for the browser parity and Web Crypto tests, and g++ for the firmware parser test. Integration tests require `mkntfs` and the compiled decoder. The complete repository test suite additionally requires the [development dependencies](PHASE8.md).

The demonstration includes unsuccessful cases. In the reference build, 16 outputs matched, 47 full candidates differed, 225 were partial and 24 had no target output. The signed demonstration separately verified 16 clean candidates and 16 corrected single-bit candidates. The other 31 differing full outputs stayed locked. These deliberately selected synthetic scenarios do not estimate real-world recovery accuracy or generalization. The demonstration adds no new evidence for automatic approval.
