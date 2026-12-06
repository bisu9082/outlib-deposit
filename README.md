# outlib — deposit

Code, specifications and partition indices for the study *What does a
library-match score mean when the analyte is not in the library?*

> **State: pre-measurement, 2026-12-06.**
> The 41-fold run has **not** been executed. This archive contains the design,
> the pipeline and everything that was fixed **before** any out-of-library
> material was scored. No coverage or rejection results are present. A later
> release will carry the measured results under the same concept DOI.

## Why this release exists before the results

The study pre-commits its decision rule, its score constants, its target error
rates and its reporting rules before measurement, and claims that none of them
were revisited afterwards (`results/precommit_constants.md`). A dated archive
made before the run is what makes that claim checkable.

## What is here

| path | contents |
|---|---|
| `code/` | partition builder, classifier, six rejection scores, conformal layer, fold runner, scheduler, figure scripts, 17 consistency checks (`check_all.py`) |
| `results/precommit_constants.md` | **pre-committed** primary score, score constants, target misassignment rates, reference-band rules, with a change log |
| `results/run_storage_spec.md` | what each fold must leave behind, fixed before measurement |
| `results/numbers.json` | every number used in the manuscript, each attributed to the script that produced it |
| `results/figures.json` | per-figure panel composition and data dependencies |
| `partitions/` | explicit partition indices (§2.2 releases index files, not a procedure) |
| `figure/` | figures generated from the data above |

## Partitions

Isolate-level, family-disjoint leave-one-group-out. `partitions/isolates.json`
defines the isolate order (identical for all three floors); each
`floor<N>/fold_NN.json` carries one character per isolate:
`0` train · `1` calibration · `2` in-library test · `3` held out · `4` unused.

| isolate floor | folds | held-out spectra | held-out isolates | species |
|---|---|---|---|---|
| 3 | 50 | 15,563 | 13,771 | 220 |
| 5 (primary) | 41 | 15,516 | 13,740 | 205 |
| 10 | 32 | 15,355 | 13,681 | 182 |

Analysis corpus: 462,605 spectra from 406,660
isolates, 1,542 species.

## Source spectra are not redistributed here

They belong to the original public deposits and are redistributed under those
deposits' own licence terms. This archive contains only identifiers derived from
the harmonised release, together with code and specifications.

## Reproducing

```
python3 -I code/partition.py --meta <spectra_metadata.parquet> --out partitions
python3 -I code/check_all.py            # 17 checks
python3 -I code/schedule.py --synthetic --out runs/wiring --limit 2
```

The synthetic path exercises the whole pipeline without the corpus. It is a
wiring test and produces no result.

## Licence

Code in `code/`: MIT. Everything else (specifications, numbers, partition
indices, figures): CC BY 4.0.
