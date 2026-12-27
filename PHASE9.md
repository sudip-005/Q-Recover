# Q-Recover Studio · Phase 9.1–9.4

Run a three-minute JPEG recovery demonstration using synthetic data. Studio keeps the existing [reader](phase6/reader.py), [three prefix GNNs](results/phase41/models/) and [Phase 8 release](PHASE8.md) unchanged. **Blind automatic acceptance stays disabled.** No training, recalibration or access to reserved photographs is involved.

| Subphase | What to try |
| --- | --- |
| 9.1 Dashboard | Set up an experiment in Recovery lab. Compare the last 20 runs, inspect hashes and byte ranges, or export JSON. |
| 9.2 Virtual disk | Rotate, zoom or expand the 3D platter. Switch to a flat map and select clusters or a row in File fragments. |
| 9.3 Deletion and damage | Place a JPEG in one to eight runs. Simulate releasing its clusters, flipping scan bits or overwriting tail clusters. |
| 9.4 GNN explorer | Rotate the 3D candidate graph. Select a node or step through candidates to inspect its outgoing scores and Stop action. |

## Present the demo

Open the portable HTML in a recent desktop browser with JavaScript, Canvas 2D and gzip DecompressionStream support. No GPU, external disk, administrator access or network connection is needed to run the downloaded file.

1. Keep **Blue Ridge.jpg**, four fragments and no damage. Switch **Simulate deletion** off, inspect a stored fragment and switch it back on. Select **Run recovery**. The sample matches byte for byte. Open **View details** to compare the original and candidate.
2. Select **Bit flips** and keep one bit. Run again. Both images open, but a byte differs. The reader gives no visual warning in this example. Only the lab comparison reveals the mismatch.
3. Choose **Overwrite** at 5% and repeat. Inspect the retained prefix. At 100% the JPEG header is gone. The graph may still include unrelated runs.
4. Open **GNN explorer** and choose a candidate. Inspect the alternatives, then compare the outcomes in **Run history**. Clear the history before the next presentation.

Drag the disk or graph, or focus the canvas and use the arrow keys. Use the disk zoom controls, press Escape to leave expanded view and use the rotation control to pause. The interface respects reduced-motion preferences.

## Run on your own JPEG

The local Python service runs the full reader. Use Linux x86-64 with Python 3.12, a C compiler, Make, libjpeg development headers and NTFS-3G tools including `mkntfs` on PATH. Run from the root of the phase-9 checkout. The [Phase 8 environment](PHASE8.md#fast-public-check) with its full requirements is sufficient.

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

## Rebuild and verify

Choose a fresh output filename. Building the portable page runs 312 cases across three generated JPEGs, eight fragment counts and thirteen damage settings. The builder embeds compressed traces, sample images, model weights, JavaScript, CSS and [Inter with its license](phase9/Inter-LICENSE.txt). It takes several minutes. The page does not load remote assets.

```bash
python -m phase9.build ../Q_Recover_Studio.html
python -m pytest -q test_phase9.py
python -m phase8.release
```

The browser parity test needs Node.js. Integration tests require `mkntfs` and the compiled decoder. The complete repository test suite additionally requires the [development dependencies](PHASE8.md).

The demonstration includes unsuccessful cases. In the reference build, 16 outputs matched, 47 full candidates differed, 225 were partial and 24 had no target output. These deliberately selected synthetic scenarios do not estimate real-world recovery accuracy or generalization. The demonstration adds no new evidence for automatic approval.
