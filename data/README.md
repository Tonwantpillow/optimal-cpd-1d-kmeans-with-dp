# Data

Every file is UTF-8 CSV with a header row. In `cpd_paper/` and `wgp_manual.csv` the scores are
listed from the highest to the lowest; the `tc*.csv` files are not sorted.

## `cpd_paper/` — the four datasets of the CPD paper

Transcribed from Tables 4–7 of

> Banditwattanawong & Masdisornchote (2025), "Unbiased machine learning-assisted approach for
> conditional discretization of human performances", PeerJ Computer Science, article 2804,
> DOI 10.7717/peerj-cs.2804 — published under CC BY 4.0.

| File | Table | Scores | Grades available | U | L |
|---|---|---|---|---|---|
| `EMP1.csv` | 4 | 100 | A, B, C | 5 | 0 |
| `EMP2.csv` | 5 | 60 | 1, 2, 3, 4 | 25 | 5 |
| `STD1.csv` | 6 | 50 | AA, AB, BB, BC, CC, CD, DD, Fail | 4 | 0 |
| `STD2.csv` | 7 | 40 | A, B, C, D, F | 100 | 0 |

- Column `score`, then one column per method with the grade the paper prints for that score:
  `WGF-CPD`, `K-CPD`, `PAM-CPD`, `Z-score`.
- `meta.json` holds, for each dataset, U, L, the grades available, and the Ω′ the paper reports
  for each method.
- A few entries of the paper's "gap" column do not agree with the differences of the listed
  scores; the scores are taken as printed (`docs/analysis/05` section 7).

A copy of these files is kept in `docs/analysis/proto/paper_data/` for the prototype scripts.

## `wgp_manual.csv` — real class scores

- 139 real scores (at most two decimals), U = 100, L = 0, eight grades available:
  A, B+, B, C+, C, D+, D, F.
- `grade_iter1` and `grade_iter2` are the two rounds of WGF-CPD (Algorithm 1 of the CPD paper)
  carried out by hand in a spreadsheet: round one uses eight grades, round two uses seven and
  leaves F unused. They are not an instructor's independent judgement
  (`docs/analysis/12` section 3.1).
- The CSV export of that spreadsheet is in `file/paper/` (the file whose name ends in `WGP.csv`);
  `file/input/221.xlsx` holds the same 139 scores.
- Five scores carried float-conversion noise in an earlier version of this file
  (for example 76.28999999999999) and were restored to the values written in the spreadsheet:
  76.29, 74.79, 70.29, 69.79, 66.29.
- **Permission to publish these scores: awaiting confirmation.** Who made the spreadsheet, and
  which round was the grading actually announced, are not known from the repository.

## `tc1_uniform.csv` … `tc10_gaps.csv` — test data of the original repository

Ten small synthetic score lists (uniform, bimodal, high outlier, low outlier, skewed, normal,
narrow, small n, five groups, gaps) with a single `score` column. They were in the repository
before the `omega_ckmeans` package; `test_cpd_cases.py` writes them, and the analysis in
`docs/analysis/04` uses them.
