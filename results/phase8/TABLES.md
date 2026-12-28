# Q-Recover · Recomputed tables

## 1. Recovery from the same 83 volumes

| Reader | Exact / intact | Exact / all | Wrong full | Partial | Wall s | Peak MiB |
|---|---:|---:|---:|---:|---:|---:|
| Q-Recover | 721/743 (97.04%) | 721/935 (77.11%) | 54 | 149 | 256.17 | 92.66 |
| Phase 3 | 461/743 (62.05%) | 461/935 (49.30%) | 12 | 451 | 262.35 | 47.30 |
| PhotoRec 7.2 | 54/743 (7.27%) | 54/935 (5.78%) | 0 | 0 | 4.37 | 12.16 |

The 935 placements include 192 damaged or unavailable instances. The 225 source photos recur across layouts. Timing includes process startup. Each row covers 1,328 MiB.

| Paired recall gain for Q-Recover | Points | 95% interval |
|---|---:|---:|
| Against Phase 3 | 34.99 | 31.67 to 38.22 |
| Against PhotoRec 7.2 | 89.77 | 87.62 to 91.66 |

We resampled 21 paired groups within four collections 10,000 times. The controls with duplicated copies are excluded.

## 2. Search with shared candidate graphs

| Method | Exact out of 160 at 512 calls | Exact out of 160 at 75 ms |
|---|---:|---:|
| Beam | 152 | 152 |
| Greedy | 144 | 144 |
| Annealing | 143, 144, 144 | 143, 143, 143 |
| Genetic | 144, 144, 143 | 144, 145, 144 |
| Quantum-inspired | 145, 144, 144 | 145, 144, 143 |

Three entries give seeds 42, 43 and 44 in order. Search budgets apply per header. The alternatives share a beam confirmation step outside the search budget.

## 3. Single-file corruption screening

| Source | Clean alerts / clean | Failed validation | Previous alerts / decodable errors | Combined alerts / decodable errors | Silent errors |
|---|---:|---:|---:|---:|---:|
| Flowers | 5/120 | 55 | 6/65 | 9/65 | 56 |
| Pets | 4/120 | 34 | 2/86 | 7/86 | 79 |
| Imagenette | 2/120 | 40 | 4/80 | 9/80 | 71 |
| Caltech | 5/60 | 20 | 4/40 | 4/40 | 36 |
| Overall | 16/420 | 149 | 16/271 | 29/271 | 242 |

The single-file trial is distinct from the fragmented recovery subset and the prior-protection experiment. No blind approvals were issued. Error among approved files is undefined.
