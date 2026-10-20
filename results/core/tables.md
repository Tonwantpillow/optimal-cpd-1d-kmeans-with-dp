# Core tables

Written by `python experiments/core_tables.py`; do not edit by hand.
Ω′ is written `omega`, θ `theta` and Θ `Theta` in the column names.
Cuts are positions in the scores sorted from the highest: the number of scores above the cut.
All measured times are in `timing.csv`; this file has none, so that it is identical on every run.

## Table 1 — correctness

The search against trying every partition, on random small data (2–12 scores, 1–9 labels).

| check | datasets | comparisons | mismatches | note |
|---|---|---|---|---|
| inner layer, random small data | 3000 | 29842 | 0 |  |
| complete rule, random small data | 1000 | 1000 | 0 | cannot grade: 112 |

The complete rule against trying every partition, on the datasets small enough for it.

| data | partitions tried | N (every partition) | cuts (every partition) | omega (every partition) | tied (every partition) | N (grade) | cuts (grade) | omega (grade) | tied (grade) | same |
|---|---|---|---|---|---|---|---|---|---|---|
| EMP1 | 2557 | 2 | 70 | 0.965852 | 1 | 2 | 70 | 0.965852 | 1 | yes |
| EMP2 | 176 | 3 | 7 28 | 0.475481 | 1 | 3 | 7 28 | 0.475481 | 1 | yes |
| STD2 | 12951 | 4 | 9 18 27 | 0.212121 | 1 | 4 | 9 18 27 | 0.212121 | 1 | yes |
| table3 | 7547 | 3 | 5 15 | 0.362271 | 1 | 3 | 5 15 | 0.362271 | 1 | yes |

STD1, from a run with `--with-std1` (kept in `table1_std1_exhaustive.csv`).

| data | partitions tried | N (every partition) | cuts (every partition) | omega (every partition) | tied (every partition) | N (grade) | cuts (grade) | omega (grade) | tied (grade) | same |
|---|---|---|---|---|---|---|---|---|---|---|
| STD1 | 27840518 | 8 | 19 25 41 43 44 46 47 | 0.822322 | 1 | 8 | 19 25 41 43 44 46 47 | 0.822322 | 1 | yes |

## Table 2 — the paper's methods re-written, at the number of groups the paper prints

The re-written methods are stand-ins without randomness, not the paper's tool.
For the real data the comparison is with WGF-CPD done by hand in a spreadsheet, two rounds.

| data | method | N | cuts printed or done by hand | cuts re-written | identical |
|---|---|---|---|---|---|
| EMP1 | WGF-CPD | 2 | 1 | 1 | yes |
| EMP1 | K-CPD | 2 | 73 | 73 | yes |
| EMP1 | PAM-CPD | 2 | 99 | 73 | no |
| EMP2 | WGF-CPD | 3 | 28 47 | 2 28 | no |
| EMP2 | K-CPD | 3 | 11 28 | 11 28 | yes |
| EMP2 | PAM-CPD | 3 | 28 47 | 28 47 | yes |
| STD1 | WGF-CPD | 7 | 19 41 43 44 46 47 | 19 41 43 44 46 47 | yes |
| STD1 | K-CPD | 7 | 18 26 32 41 44 47 | 18 26 32 41 44 47 | yes |
| STD1 | PAM-CPD | 8 | 35 39 41 43 44 46 47 | 7 19 26 32 41 44 47 | no |
| STD2 | WGF-CPD | 4 | 4 15 30 | 4 15 30 | yes |
| STD2 | K-CPD | 4 | 4 15 26 | 4 15 30 | no |
| STD2 | PAM-CPD | 4 | 15 23 30 | 15 23 30 | yes |
| real | WGF-CPD | 8 | 1 19 101 113 126 134 135 | 1 19 101 113 126 134 135 | yes |
| real | WGF-CPD | 7 | 1 19 101 113 126 134 | 1 19 101 113 126 134 | yes |

## Table 3 — the paper's loop run to its end, and the main method

`M-CPD (X)`: M-CPD takes method X. `ours`: `omega_ckmeans.grade`.

| data | method | N | omega | theta <= Theta | groups tried in each round | people per grade | omega printed in the paper |
|---|---|---|---|---|---|---|---|
| EMP1 | WGF-CPD | 2 | 0.413004 | no | 3 2 | 1 99 | 0.4100 |
| EMP1 | K-CPD | 2 | 0.815478 | yes | 3 2 | 73 27 | 0.8200 |
| EMP1 | PAM-CPD | 2 | 0.815478 | yes | 3 2 | 73 27 | 0.4000 |
| EMP1 | M-CPD (K-CPD) | 2 | 0.815478 | yes |  | 73 27 |  |
| EMP1 | ours | 2 | 0.965852 | yes |  | 70 30 |  |
| EMP1 | Z-score (printed only) | 3 |  |  |  |  | 0.0000 |
| EMP2 | WGF-CPD | 3 | 0.274292 | yes | 4 3 | 2 26 32 | 0.2170 |
| EMP2 | K-CPD | 3 | 0.348076 | yes | 4 3 | 11 17 32 | 0.3480 |
| EMP2 | PAM-CPD | 3 | 0.217129 | no | 4 3 | 28 19 13 | 0.2170 |
| EMP2 | M-CPD (K-CPD) | 3 | 0.348076 | yes |  | 11 17 32 |  |
| EMP2 | ours | 3 | 0.475481 | yes |  | 7 21 32 |  |
| EMP2 | Z-score (printed only) | 4 |  |  |  |  | 0.0000 |
| STD1 | WGF-CPD | 7 | 0.756670 | no | 8 7 | 19 22 2 1 2 1 3 | 0.7600 |
| STD1 | K-CPD | 6 | 0.790814 | yes | 8 7 6 | 19 8 14 3 3 3 | 0.6800 |
| STD1 | PAM-CPD | 7 | 0.563874 | no | 8 7 | 7 12 7 6 11 4 3 | 0.6000 |
| STD1 | M-CPD (K-CPD) | 6 | 0.790814 | yes |  | 19 8 14 3 3 3 |  |
| STD1 | ours | 8 | 0.822322 | yes |  | 19 6 16 2 1 2 1 3 |  |
| STD1 | Z-score (printed only) | 8 |  |  |  |  | 0.0000 |
| STD2 | WGF-CPD | 4 | 0.103107 | yes | 5 4 | 4 11 15 10 | 0.1000 |
| STD2 | K-CPD | 4 | 0.103107 | yes | 5 4 | 4 11 15 10 | 0.0800 |
| STD2 | PAM-CPD | 4 | 0.109868 | yes | 5 4 | 15 8 7 10 | 0.1100 |
| STD2 | M-CPD (PAM-CPD) | 4 | 0.109868 | yes |  | 15 8 7 10 |  |
| STD2 | ours | 4 | 0.212121 | yes |  | 9 9 9 13 |  |
| STD2 | Z-score (printed only) | 5 |  |  |  |  | 0.0000 |
| real | WGF-CPD | 7 | 0.116806 | yes | 8 7 | 1 18 82 12 13 8 5 |  |
| real | K-CPD | 7 | 0.149378 | yes | 8 7 | 14 19 30 28 22 13 13 |  |
| real | PAM-CPD | 7 | 0.114008 | yes | 8 7 | 19 19 31 26 18 13 13 |  |
| real | M-CPD (K-CPD) | 7 | 0.149378 | yes |  | 14 19 30 28 22 13 13 |  |
| real | ours | 7 | 0.270696 | yes |  | 6 14 30 28 35 17 9 |  |
| table3 | WGF-CPD | 3 | 0.153667 | yes | 5 4 3 | 2 11 17 |  |
| table3 | K-CPD | 3 | 0.238095 | yes | 5 4 3 | 4 11 15 |  |
| table3 | PAM-CPD | 3 | 0.169562 | yes | 5 4 3 | 5 9 16 |  |
| table3 | M-CPD (K-CPD) | 3 | 0.238095 | yes |  | 4 11 15 |  |
| table3 | ours | 3 | 0.362271 | yes |  | 5 10 15 |  |

## Table 4 — distance from the ceiling at the same number of grades

Printed partitions of the paper, WGF-CPD done by hand on the real data, and A1, A2 of the
paper's Table 3. The ceiling is the highest Ω′ of any partition into the same number of groups.

| data | method | N | theta <= Theta | omega | ceiling: best omega at this N without the outer rule | percent of the ceiling | best omega at this N with theta <= Theta |
|---|---|---|---|---|---|---|---|
| EMP1 | WGF-CPD | 2 | no | 0.413004 | 0.965852 | 43 | 0.965852 |
| EMP1 | K-CPD | 2 | yes | 0.815478 | 0.965852 | 84 | 0.965852 |
| EMP1 | PAM-CPD | 2 | no | 0.403575 | 0.965852 | 42 | 0.965852 |
| EMP2 | WGF-CPD | 3 | no | 0.217129 | 0.475481 | 46 | 0.475481 |
| EMP2 | K-CPD | 3 | yes | 0.348076 | 0.475481 | 73 | 0.475481 |
| EMP2 | PAM-CPD | 3 | no | 0.217129 | 0.475481 | 46 | 0.475481 |
| STD1 | WGF-CPD | 7 | no | 0.756670 | 0.816550 | 93 | 0.749176 |
| STD1 | K-CPD | 7 | yes | 0.342358 | 0.816550 | 42 | 0.749176 |
| STD1 | PAM-CPD | 8 | yes | 0.599595 | 0.822322 | 73 | 0.822322 |
| STD2 | WGF-CPD | 4 | yes | 0.103107 | 0.212121 | 49 | 0.212121 |
| STD2 | K-CPD | 4 | yes | 0.082599 | 0.212121 | 39 | 0.212121 |
| STD2 | PAM-CPD | 4 | yes | 0.109868 | 0.212121 | 52 | 0.212121 |
| real | WGF-CPD by hand | 7 | yes | 0.116806 | 0.270696 | 43 | 0.270696 |
| table3 | A1 | 4 | yes | 0.082424 | 0.178806 | 46 | 0.178806 |
| table3 | A2 | 3 | yes | 0.220529 | 0.362271 | 61 | 0.362271 |

## Table 5 — partitions a search that tries everything would evaluate

Sum of C(n′ − 1, N − 1) for N = 1 … |L|, n′ being the number of distinct scores.
Times of the main method and of M-CPD re-written, and the estimated time of trying every
partition, are in `timing.csv`.

| data | scores | distinct scores | labels | partitions to try |
|---|---|---|---|---|
| EMP1 | 100 | 72 | 3 | 2557 |
| EMP2 | 60 | 11 | 4 | 176 |
| STD1 | 50 | 42 | 8 | 27840518 |
| STD2 | 40 | 25 | 5 | 12951 |
| real | 139 | 119 | 8 | 56200371944 |
| table3 | 30 | 22 | 5 | 7547 |

## Table 6 — generated class-like data of growing size

`random.Random(seed).gauss(65, 12)`, rounded, clipped to 0–100; U = 100, L = 0.
Times are in `timing.csv`.

| students | decimals | labels | seed | distinct scores | N | omega |
|---|---|---|---|---|---|---|
| 50 | 0 | 5 | 1 | 31 | 4 | 0.200000 |
| 50 | 0 | 5 | 2 | 33 | 4 | 0.130723 |
| 50 | 0 | 5 | 3 | 33 | 4 | 0.170446 |
| 50 | 0 | 8 | 1 | 31 | 6 | 0.367544 |
| 50 | 0 | 8 | 2 | 33 | 6 | 0.197347 |
| 50 | 0 | 8 | 3 | 33 | 6 | 0.219978 |
| 100 | 0 | 5 | 1 | 40 | 4 | 0.140351 |
| 100 | 0 | 5 | 2 | 44 | 4 | 0.100000 |
| 100 | 0 | 5 | 3 | 46 | 4 | 0.150000 |
| 100 | 0 | 8 | 1 | 40 | 7 | 0.287824 |
| 100 | 0 | 8 | 2 | 44 | 7 | 0.238400 |
| 100 | 0 | 8 | 3 | 46 | 6 | 0.173563 |
| 200 | 0 | 5 | 1 | 51 | 4 | 0.181818 |
| 200 | 0 | 5 | 2 | 56 | 4 | 0.140351 |
| 200 | 0 | 5 | 3 | 54 | 4 | 0.111111 |
| 200 | 0 | 8 | 1 | 51 | 7 | 0.257834 |
| 200 | 0 | 8 | 2 | 56 | 7 | 0.254921 |
| 200 | 0 | 8 | 3 | 54 | 6 | 0.166585 |
| 400 | 0 | 5 | 1 | 58 | 4 | 0.300000 |
| 400 | 0 | 5 | 2 | 62 | 4 | 0.187500 |
| 400 | 0 | 5 | 3 | 59 | 4 | 0.117647 |
| 400 | 0 | 8 | 1 | 58 | 7 | 0.279831 |
| 400 | 0 | 8 | 2 | 62 | 7 | 0.308030 |
| 400 | 0 | 8 | 3 | 59 | 7 | 0.187131 |
| 50 | 1 | 5 | 1 | 44 | 4 | 0.250366 |
| 50 | 1 | 5 | 2 | 50 | 4 | 0.143341 |
| 50 | 1 | 5 | 3 | 46 | 4 | 0.195384 |
| 50 | 1 | 8 | 1 | 44 | 7 | 0.357394 |
| 50 | 1 | 8 | 2 | 50 | 6 | 0.169859 |
| 50 | 1 | 8 | 3 | 46 | 6 | 0.215114 |
| 100 | 1 | 5 | 1 | 85 | 4 | 0.105209 |
| 100 | 1 | 5 | 2 | 93 | 4 | 0.094018 |
| 100 | 1 | 5 | 3 | 90 | 4 | 0.152736 |
| 100 | 1 | 8 | 1 | 85 | 7 | 0.294982 |
| 100 | 1 | 8 | 2 | 93 | 7 | 0.216821 |
| 100 | 1 | 8 | 3 | 90 | 6 | 0.157623 |
| 200 | 1 | 5 | 1 | 157 | 4 | 0.100831 |
| 200 | 1 | 5 | 2 | 160 | 4 | 0.132132 |
| 200 | 1 | 5 | 3 | 158 | 5 | 0.099540 |
| 200 | 1 | 8 | 1 | 157 | 7 | 0.194779 |
| 200 | 1 | 8 | 2 | 160 | 7 | 0.284076 |
| 200 | 1 | 8 | 3 | 158 | 7 | 0.161973 |
| 400 | 1 | 5 | 1 | 254 | 4 | 0.111220 |
| 400 | 1 | 5 | 2 | 262 | 5 | 0.093354 |
| 400 | 1 | 5 | 3 | 263 | 5 | 0.096944 |
| 400 | 1 | 8 | 1 | 254 | 7 | 0.177419 |
| 400 | 1 | 8 | 2 | 262 | 7 | 0.286108 |
| 400 | 1 | 8 | 3 | 263 | 7 | 0.165818 |

## Table 7 — the main method against M-CPD re-written on 810 generated datasets

U = 100, L = 0. The share is M-CPD's Ω′ divided by ours, over the datasets where ours is
above 0; the median of an even number of values is the upper of the two middle ones.

| group | datasets | M-CPD takes WGF-CPD | M-CPD takes K-CPD | M-CPD takes PAM-CPD | M-CPD result passes theta <= Theta | our omega higher | equal | lower | lower while M-CPD passes theta <= Theta | we cannot grade | most tied partitions of ours | M-CPD omega as a share of ours: median | lowest | highest |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| suite int | 600 | 224 | 341 | 35 | 574 | 509 | 88 | 3 | 0 | 0 | 35 | 0.746 | 0.141 | 1.232 |
| suite int12 | 90 | 15 | 61 | 14 | 89 | 78 | 12 | 0 | 0 | 0 | 138 | 0.856 | 0.503 | 1.000 |
| suite dec1 | 120 | 28 | 80 | 12 | 115 | 106 | 14 | 0 | 0 | 0 | 2 | 0.751 | 0.303 | 1.000 |
| all | 810 | 267 | 482 | 61 | 778 | 693 | 114 | 3 | 0 | 0 | 138 | 0.766 | 0.141 | 1.232 |
| distribution normal | 162 | 59 | 93 | 10 | 157 | 150 | 12 | 0 | 0 | 0 | 60 | 0.653 | 0.174 | 1.000 |
| distribution skew | 162 | 45 | 100 | 17 | 160 | 142 | 20 | 0 | 0 | 0 | 15 | 0.774 | 0.141 | 1.000 |
| distribution bimodal | 162 | 26 | 117 | 19 | 162 | 146 | 16 | 0 | 0 | 0 | 26 | 0.724 | 0.274 | 1.000 |
| distribution outlier | 162 | 97 | 63 | 2 | 137 | 137 | 22 | 3 | 0 | 0 | 15 | 0.796 | 0.231 | 1.232 |
| distribution uniform | 162 | 40 | 109 | 13 | 162 | 118 | 44 | 0 | 0 | 0 | 138 | 0.832 | 0.252 | 1.000 |
| 5 labels | 360 | 152 | 187 | 21 | 341 | 302 | 55 | 3 | 0 | 0 | 6 | 0.697 | 0.141 | 1.232 |
| 8 labels | 360 | 100 | 234 | 26 | 348 | 313 | 47 | 0 | 0 | 0 | 35 | 0.785 | 0.185 | 1.000 |
| 12 labels | 90 | 15 | 61 | 14 | 89 | 78 | 12 | 0 | 0 | 0 | 138 | 0.856 | 0.503 | 1.000 |
