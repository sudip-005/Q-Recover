# Q-Recover · Fragmented JPEG recovery and the limits of single-image verification

Research manuscript draft · 28 December 2026 · Version 1 · [Code and reproduction guide](PHASE8.md)

## 1. Abstract and research questions

A corrupted JPEG can decode without warning. We studied how often a reader can reconstruct the original bytes of a deleted photo and how reliably it can recognize a plausible but incorrect reconstruction. Q-Recover ranks candidate fragment joins with a graph neural network, searches possible sequences with a bounded beam and records the physical source of each exported range.

On 83 controlled NTFS volumes, the reader returned byte-identical candidates for **721 of 743 intact placements (97.04%)**. A decoder-based baseline recovered 461 and PhotoRec recovered 54. The improvement over the baseline was 34.99 percentage points, with a paired 95% bootstrap interval of 31.67 to 38.22. Most of the advantage came from deliberately scattered files. The reader also returned 54 incorrect full candidates for review. It made no automatic blind approvals.

In a separate experiment with 420 previously unused photos, 271 files passed structural validation after a single bit changed. Combined visual checks warned on 29 of those files and on 16 clean originals. A separate protected-storage experiment restored all 420 originals using a signed record inserted before damage. It required an independently trusted public key and contiguous storage.

**Conclusion.** Bounded graph search improved candidate recovery under the tested layouts. The available evidence does not justify automatically accepting unverified candidates. We recommend beam search for this implementation and independent verification whenever exact recovery matters.

### Motivation and prior work

Object validators can prune candidate reconstructions during carving [1]. Metaheuristic methods have also been studied for two intertwined JPEG fragments [2]. We ask how search behaves when order and stopping position are uncertain, and whether an improvement in recovered candidates translates into trustworthy file claims. We evaluate the search methods on shared inputs and keep the independent verification experiments separate.

## 2. Reader and evaluation design

### Candidate generation and ranking

The reader accepts a bounded NTFS volume image, reads its allocation bitmap and considers 4 KiB free clusters. It searches for aligned baseline JPEG headers and potential fragment runs. A candidate action appends a compatible run or ends a proposed file. Prefix decoding supplies evidence about the partial stream. Impossible paths and repeated blocks are excluded. The path can jump backwards on disk.

The graph model combines local features, including gaps, byte statistics, decoder state and seam changes, with messages from compatible prefixes. A learned transformation and component-wise maximum aggregate incoming messages. An output layer scores each action. Inference averages three checkpoints trained with seeds 42, 43 and 44. Inputs omit absolute addresses, camera labels and original file lengths.

### Search and export

The main reader retains up to four paths at each expansion and limits search to 512 prefix evaluations per header. It checks JPEG structure, continuity and competing claims on clusters before export. Candidate bytes come from recorded source ranges. A surviving prefix can be exported separately. Without trusted verification the reader labels a full result for review, regardless of its confidence score.

### Locked evaluation

The first evaluation used 225 photos in 21 groups from Flowers, Caltech, Imagenette and Pets. The 83 primary 16 MiB volumes contained 935 placements, including 192 damaged or unavailable instances. Variable scatter, overwrite, file churn and alternate encodings were included. Sixteen duplicate-copy controls were excluded from the primary estimate. The blind processes received a volume and runtime files. A separate scorer compared outputs to private originals, checked allocation and verified the physical source offsets.

The primary denominator is intact placements. An exact match requires the original bytes at the corresponding source header. All-target yield retains the damaged placements in the denominator. Wrong full outputs are counted even when withheld from automatic approval. Partial outputs never increase exact counts. We resampled whole groups within each collection 10,000 times, keeping layouts and readers paired. Intervals use the 2.5th and 97.5th percentiles of differences in pooled recall.

## 3. End-to-end recovery

| Reader | Exact / intact | Exact / all | Wrong full | Partial | Wall s | Peak MiB |
|---|---:|---:|---:|---:|---:|---:|
| Q-Recover | 721/743 | 721/935 | 54 | 149 | 256.17 | 92.66 |
| Phase 3 | 461/743 | 461/935 | 12 | 451 | 262.35 | 47.30 |
| PhotoRec 7.2 | 54/743 | 54/935 | 0 | 0 | 4.37 | 12.16 |

Table 1. The same 83 volumes were used for all readers. Wall time includes process startup. PhotoRec used JPEG-only free-space scanning. Two additional embedded previews were tracked separately. Partial-output policies differ by reader.

Q-Recover recovered **77.11% of all placements**. Its intact recall exceeded PhotoRec by 89.77 points (95% interval 87.62 to 91.66). On the earlier reserved layouts, Q-Recover and the Phase 3 baseline recovered 353 and 352 of 359 intact placements. On the remaining layouts the corresponding counts were 368 and 109 of 384. This concentration of the gain limits extrapolation to less fragmented media.

### Failure analysis

Of 22 missed intact placements, the audit assigned 12 to scoring rank, five to search limits, two to missing retrieval actions, one to an acceptance guard and two to unresolved search failures. All 149 exported prefixes matched the expected bytes. Among 775 full review candidates, 54 were incorrect (6.97%). All 54 occurred under single-bit damage and only two triggered warnings in the original trial. This mismatch rate describes proposals. With zero blind approvals, the error rate among approved files is undefined.

### External and camera checks

On a separate set of six NIST graphic fixtures [3], the original raw adapter and PhotoRec each recovered four of six intact JPEG placements. The fixtures reuse two objects and have no NTFS allocation model. The original result is retained separately from the subsequent adapter revision.

A follow-up with 32 previously unseen EXIF model tags recovered 20/32 intact photos in blind mode and 32/32 with a trusted pre-loss catalog. Only 34 earlier photos had readable model tags. Absent tags preclude a claim of device independence.

## 4. Ranking, search and deeper review

### Does the graph model help?

In the earlier matched comparison, the prefix graph model ranked the correct next join first on 91.89% of 5,921 available joins. The matched multilayer perceptron achieved 78.50%. At file level the graph model recovered 1,763 of 1,779 intact targets and the perceptron recovered 1,762. The difference of 0.06 points had a 95% interval of −0.17 to 0.28. The search can recover lower-ranked alternatives, so the file-level advantage remains inconclusive.

### Which search worked best?

| Search method | 512 evaluations | 75 ms |
|---|---:|---:|
| Beam | 152 | 152 |
| Greedy | 144 | 144 |
| Simulated annealing | 143, 144, 144 | 143, 143, 143 |
| Genetic | 144, 144, 143 | 144, 145, 144 |
| Quantum-inspired | 145, 144, 144 | 145, 144, 143 |

Table 2. Exact recoveries out of 160 intact targets on 16 shared graphs. Triples give seeds 42, 43 and 44 in order. Budgets are per header and exclude graph construction, inference and export.

Beam exceeded mean quantum-inspired recall by 4.79 points under the call limit (95% interval 1.25 to 8.96). The alternatives also received a beam confirmation step outside the search budget. These are results for guarded implementations. The time limit depends on machine load. All methods ran on classical hardware.

### What did deeper search cost?

On 128 new photos, deep review retained 94 exact standard recoveries and added 19, reaching 113/128. The paired gain was 14.84 points (95% interval 9.38 to 20.31). With one bit changed per photo, wrong full candidates rose from 71 to 81. Before the later warning revision, each method flagged only two. On a separate simulation with three differently damaged reads, the combiner recovered 113 exactly. Repeated observations with identical errors preserved those errors.

## 5. Single-image integrity

### Prospective paired screening

Development used 210 pilot training photos. We used 360 separate clean controls to set the 97.5th percentile cutoff for the maximum normalized score. The tests look for inconsistent block frequencies and persistent offsets across scan rows. We retained earlier warnings, froze the policy and excluded 3,160 prior references before evaluating 420 additional photos. Each clean file was paired with one altered copy. A seeded draw flipped a single scan bit after the first cluster. No invalid file was resampled.

| Collection | Clean alerts | Failed validation | Previous warnings | Combined warnings | Silent errors |
|---|---:|---:|---:|---:|---:|
| Flowers | 5/120 | 55 | 6/65 | 9/65 | 56 |
| Pets | 4/120 | 34 | 2/86 | 7/86 | 79 |
| Imagenette | 2/120 | 40 | 4/80 | 9/80 | 71 |
| Caltech | 5/60 | 20 | 4/40 | 4/40 | 36 |
| Overall | 16/420 | 149 | 16/271 | 29/271 | 242 |

Table 3. Warning denominators include only damaged files that passed validation. The previous screen warned on 10/420 clean controls. Two of the 13 additional damaged alerts also appeared on the clean counterpart.

The combined screen left **242 of 271 decodable errors unflagged**. In a fragmented subset of 64 photos, 61 were recovered exactly when intact. After damage the same layouts produced 36 wrong full candidates, one warning and 28 partial prefixes. The 420 already include these 64 cases.

### A different storage assumption

An optional 91-byte JPEG application record contains byte and position parity and an Ed25519 signature. The reader tries at most one correction and exports the original bytes only after signature verification with a separately trusted key. In 42 NTFS volumes with contiguous protected files, all 420 single-bit cases were restored exactly. All 1,260 wrong-key, two-bit and damaged-signature controls were refused. A retrospective simulation reproduced the 81 historical errors on protected originals and corrected all 81. This requires pre-loss preparation and cannot restore the old unprotected files from the damaged bytes alone.

## 6. Limitations, availability and conclusions

### Interpretation

A single observed JPEG can be valid both as an original in one scenario and as the result of a bit change in another. In the historical replay, 64 of the 81 incorrect candidates changed at most 64 decoded pixels. The revised checks warned on six. Three of the four new alerts also appeared on the clean counterparts. A warning helps prioritize inspection. Its absence cannot establish authenticity.

The benchmarks use small volumes, aligned headers, baseline single-scan JPEGs, known photo collections and controlled damage. Repeated layouts share content. A new filename or camera tag cannot establish an independent photographer or device. The comparison omits Scalpel3. No field error rate follows from a laboratory mix of intact and deliberately damaged files. The protected trial does not address missing records, fragmented protected files, lost keys or faults outside the tested regime.

### Reproducibility and data access

The repository includes reader code, a synthetic NTFS generator, the offline viewer, frozen weights, evaluation scripts, anonymous group counts and results. Run `python -m phase8.tables` to compare three public tables and two paired intervals. Authorized holders of the four private archives can run `python -m phase8.replay` with the parent directory to check eight archived outputs. Repeating physical recovery requires original fixtures. Source photographs, disk images, answer keys and signing keys are excluded.

We rebuilt all eight archived outputs byte-for-byte in a fresh Python 3.12 environment on the original host. Independent-host replication and trials on camera-disjoint real media remain open. Phase 8 changed no recovery policy or model weights. The 1% automatic-error criterion remains unmet for blind recovery.

### References and study records

1. S. L. Garfinkel (2007). [Carving contiguous and fragmented files with fast object validation](https://doi.org/10.1016/j.diin.2007.06.017). Digital Investigation, 4, S2–S12.
2. R. R. Ali et al. (2023). [A Meta-Heuristic Method for Reassemble Bifragmented Intertwined JPEG Image Files in Digital Forensic Investigation](https://doi.org/10.1109/ACCESS.2023.3321680). IEEE Access.
3. NIST CFReDS. [Forensic images for file carving](https://cfreds-archive.nist.gov/FileCarving/index.html). Graphic fixtures and reference files.
4. Q-Recover. [Ranking](results/phase41/README.md), [primary trial](results/phase7/README.md), [camera audit](AUDIT.md), [transfer](TRANSFER.md) and [integrity](INTEGRITY.md). See the [recomputed tables](results/phase8/TABLES.md) for the public comparison.
