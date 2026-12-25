# Phase 4.1 | Generalization and fragment ranking

**The train-to-test gap fell from 7.00 to 0.53 percentage points** on the same new photos and eight comparable workloads. The revised graph model beat the matched MLP at ranking in all 24 fresh groups. Complete file recovery differed by just one file. The evidence supports using the revised model to study search in Phase 5. The original reader remains useful when speed matters.

[Run the reader](REPRODUCE.md) · [Protocol](PROTOCOL.md) · [Results by workload](fresh.csv) · [Paired intervals](intervals.json) · [Checkpoints](models/)

## Did the ranking gap shrink?

For this comparison we matched the eight layouts represented in training, validation and test on Pets and Imagenette. Each number measures how often the true next fragment was ranked first when it was available. Stop competes with every possible link.

| Scorer | Training, 60 photos | Validation, 20 photos | Fresh, 240 photos | Train minus fresh, points (95% interval) |
|---|---:|---:|---:|---:|
| Original GNN | 80.95% | 76.78% | 73.95% | +7.00 [4.42, 9.53] |
| Prefix GNN | 94.81% | 93.67% | 94.28% | +0.53 [−0.92, 2.08] |

The [full interval](matched.json) for the revised model fits inside the predeclared ±3-point margin. This is evidence of similar performance on these workloads. The earlier 73.01% result used a different 80-photo cohort. Here both models were evaluated on the same new inputs. The compatible training subset covers six groups. Other training groups used different sources or layouts and are omitted only from this diagnostic.

## Did the graph model beat the MLP?

**Yes for ranking. The file-level evidence remains inconclusive.** The fresh benchmark contained 240 new photos, arranged into 24 independent groups. Each group appeared in ten layouts, including mixed interleaving and an unseen variable-fragment layout. Of 2,400 target instances, 1,779 were intact and 621 had lost bytes. All four readers had zero wrong complete claims.

| Scorer | Top 1 | Top 5 | Exact / 1,779 | Intact recall | Decoder calls |
|---|---:|---:|---:|---:|---:|
| Original GNN | 66.39% | 87.87% | 1,757 | 98.76% | 448,136 |
| Fixed decoder rule | 87.20% | 90.88% | 1,741 | 97.86% | 1,411,845 |
| Matched MLP | 78.50% | 87.96% | 1,762 | 99.04% | 1,411,222 |
| Prefix GNN | 91.89% | 95.91% | 1,763 | 99.10% | 1,414,759 |

- Against the matched MLP, the ranking gain was **13.39 points** (95% interval 12.33 to 14.36). Against the original GNN, it was **25.50 points** (23.66 to 27.47). Both comparisons favored the prefix GNN in all 24 groups. It also beat the non-trained decoder rule by 4.70 points (3.37 to 6.08).
- Exact recall improved by **0.06 points** versus the MLP (−0.17 to 0.28). Three groups improved, 19 tied and two worsened. Versus the original GNN the difference was +0.34 points (−0.06 to 0.78). Both intervals include zero. File recall met the prespecified one-point noninferiority margin against the original.
- Looking at [join positions](by_position.json), the original GNN got 641 of 1,720 interior joins right. The revised model got 1,526 right. The MLP got 830 right. In an exploratory check after scoring, the revised model placed **every required join** first on 1,530 of 1,716 intact fragmented targets. The MLP did so on 888. This counts raw ranks before file export. Beam search can rescue lower-ranked links, which helps explain why the exact counts are so close.

All rank percentages in the table use the 5,921 available true joins. Of 5,951 eligible joins, 28 sector-overwrite joins and two scatter joins were absent. Counting all 30 as failures puts the revised model at **91.43% top 1** and **95.43% top 5**. Across the entire workload, including damaged files, 1,763/2,400 (73.46%) were exact.

## Remaining limitations

- **Variable fragmentation** accounted for 11 of the 16 intact misses. Scatter accounted for four and NTFS reuse for one. All 16 yielded correct prefixes. First-choice accuracy on the variable layout was 79.36%. Across all layouts it was 94.88% on Pets and 88.77% on Imagenette.
- **Missing fragments** still caused ranking mistakes. With a missing successor, the new model preferred a continuation 73/506 times, compared with 249 for the original. Premature first-ranked stops on surviving links increased from 204 to 263. The search applies a separate 0.98 stop threshold and decoder checks. Of 621 damaged files, 501 yielded verified prefixes and 120 had lost their headers. None were declared complete.
- **Cost** rose from 47.24 to 141.64 reader seconds per GiB versus the original. The matched MLP took 141.27 seconds per GiB. Most of the extra work is decoder lookahead, shared by the three new methods. These are summed reader times on concurrent small-volume jobs. They do not predict throughput on large drives.
- **Source transfer** was checked on 40 Caltech photos used in Phase 3.5 and excluded from both model fits. The [replay](transfer.csv) gave 90.85% top 1 for the new model, 87.74% for the MLP and 77.72% for the original GNN. All recovered 178/178 intact targets. This was a previously evaluated dataset. Neither result rules out overfitting to the simulator or familiar photographic content.

## What changed after reviewing Phases 2 through 4

Phase 2 supplied the private cluster maps. We checked that **all 279 development volumes kept the same candidate arrays and labels**, including actions for valid endings, missing successors and retrieval failures. The original Phase 4 model could call the Phase 3 decoder on a pair starting with a header. It had much less evidence at later joins. On the eight shared workloads in the previous test, the released model chose 544/571 header links correctly but only 168/400 interior links. We treated this earlier result as a diagnosis, with no claim of independence.

For Phase 4.1 the reader tries several possible JPEG prefixes before ranking. It uses the Phase 3 decoder and Phase 3.5 checks on each extension. A later extension can inform an earlier link only when both occurred on the same legal sequence of runs. The reader never selects a winning reconstruction to form a feature. It has no access to filenames, reference hashes, original lengths or cluster maps. Some of the ranking work now includes bounded lookahead through the decoder. The resulting gain measures the whole method.

The two learned models use identical training photos, local features, successor loss, three seeds, validation rules and downstream search. The MLP scores each link independently from its local evidence. The directed GNN also learns which downstream observations support a link. Adding the message layer and its inputs raises the parameter count from 481 to 713 per seed. The fixed rule has access to downstream completion evidence without training. It deliberately leaves the decision to stop primarily to the decoder.

### Development checks

The first 30,000-probe limit cut off every eight-piece pilot volume. Raising the limit to 80,000 for all volumes allowed the 17 affected graphs to finish with 36,658–46,667 checks. Both models were trained again. This choice used development results only.

| Validation method | First choice / 1,189 | Intact files / 379 | Wrong complete claims |
|---|---:|---:|---:|
| Original GNN | 953 | 374 | 0 |
| Fixed rule | 1,091 | 368 | 0 |
| Matched MLP | 1,014 | 375 | 0 |
| Prefix GNN | 1,136 | 379 | 0 |

These 65 validation photos were used for checkpoint selection. The [validation tables](dev.csv) and [training histories](training.json) document the development results. Models, thresholds, image manifests and the comparison rules were [frozen before testing](https://github.com/sudip-005/Q-Recover/commit/bf9e12195107ad3cc991e64d33b4df3bc2401b60).

## Scope

The experiment covers small, controlled NTFS volumes and a restricted JPEG subset. The test photos are new, but both source collections are familiar. Exact and perceptual duplicate checks can miss related captures. Ten layouts of the same photo are correlated. The intervals resample entire photo groups within each source. The separate 20-photo reserve and 45-photo Phase 7 split remain unused.

[Reproduction guide](REPRODUCE.md) · [Study protocol](PROTOCOL.md) · [Model and graph hashes](lock.json) · [Sealed cohort](seal.json) · [Original Phase 4 results](../phase4/README.md)
