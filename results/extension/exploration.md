# Exploration of the public datasets

Written by `python experiments/explore_public_data.py`; do not edit by hand.
No grading is run here. The rules referred to are those of `docs/analysis/15` section 3.

## Number of data rows

| file | rows | rows expected | same |
|---|---|---|---|
| student-mat.csv | 395 |  |  |
| student-por.csv | 649 | 649 | yes |
| courses.csv | 22 | 22 | yes |
| assessments.csv | 206 | 206 | yes |
| studentInfo.csv | 32593 | 32593 | yes |
| studentAssessment.csv | 173912 | 173912 | yes |

`courses.csv` has one row per module presentation.

## Open University Learning Analytics: one row per module presentation

Totals are the sum of weight × score / 100 over the assessments that are not exams, for the
students whose final result is not Withdrawn; a missing record or an empty score counts as 0.
Totals are computed in exact decimal arithmetic and rounded half up.

| module | presentation | students | students not withdrawn | weights by type | sum of weights that are not exams | sum is 100 | assessments that are not exams | of these with a weight above 0 | students missing at least one assessment that is not an exam | students missing at least one weighted assessment | students with a total of 0 | distinct totals rounded to whole numbers | to 1 decimal | to 2 decimals | lowest total | highest total | exam records of these students |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AAA | 2013J | 383 | 323 | Exam: 100; TMA: 10 20 20 20 30 | 100 | yes | 5 | 5 | 34 | 34 | 4 | 65 | 232 | 232 | 0 | 91 | 0 |
| AAA | 2014J | 365 | 299 | Exam: 100; TMA: 10 20 20 20 30 | 100 | yes | 5 | 5 | 33 | 33 | 7 | 68 | 221 | 221 | 0 | 91.6 | 0 |
| BBB | 2013B | 1767 | 1262 | CMA: 1 1 1 1 1; Exam: 100; TMA: 5 18 18 18 18 18 | 100 | yes | 11 | 11 | 730 | 730 | 108 | 96 | 573 | 1046 | 0 | 98.13 | 0 |
| BBB | 2013J | 2237 | 1593 | CMA: 1 1 1 1 1; Exam: 100; TMA: 5 18 18 18 18 18 | 100 | yes | 11 | 11 | 814 | 814 | 93 | 96 | 631 | 1308 | 0 | 96.46 | 0 |
| BBB | 2014B | 1613 | 1123 | CMA: 1 1 1 1 1; Exam: 100; TMA: 5 18 18 18 18 18 | 100 | yes | 11 | 11 | 652 | 652 | 71 | 93 | 556 | 962 | 0 | 95.09 | 0 |
| BBB | 2014J | 2292 | 1543 | Exam: 100; TMA: 0 10 20 35 35 | 100 | yes | 5 | 4 | 312 | 306 | 124 | 94 | 561 | 779 | 0 | 97.3 | 0 |
| CCC | 2014B | 1936 | 1038 | CMA: 2 7 8 8; Exam: 100 100; TMA: 9 22 22 22 | 100 | yes | 8 | 8 | 597 | 597 | 78 | 100 | 563 | 864 | 0 | 100 | 747 |
| CCC | 2014J | 2498 | 1421 | CMA: 2 7 8 8; Exam: 100 100; TMA: 9 22 22 22 | 100 | yes | 8 | 8 | 696 | 696 | 41 | 101 | 710 | 1223 | 0 | 99.68 | 1168 |
| DDD | 2013B | 1303 | 871 | CMA: 2 3 3 4 4 3 6; Exam: 100; TMA: 7.5 10 12.5 15 15 15 | 100 | yes | 13 | 13 | 501 | 501 | 57 | 97 | 513 | 773 | 0 | 96.795 | 602 |
| DDD | 2013J | 1938 | 1257 | Exam: 100; TMA: 10 12.5 17.5 20 20 20 | 100 | yes | 6 | 6 | 497 | 497 | 78 | 95 | 591 | 922 | 0 | 96.9 | 967 |
| DDD | 2014B | 1228 | 738 | Exam: 100; TMA: 10 12.5 17.5 20 20 20 | 100 | yes | 6 | 6 | 337 | 337 | 48 | 98 | 485 | 616 | 0 | 99.7 | 524 |
| DDD | 2014J | 1803 | 1156 | Exam: 100; TMA: 5 10 10 25 25 25 | 100 | yes | 6 | 6 | 293 | 293 | 36 | 96 | 422 | 520 | 0 | 97.75 | 950 |
| EEE | 2013J | 1052 | 809 | Exam: 100; TMA: 16 28 28 28 | 100 | yes | 4 | 4 | 199 | 199 | 58 | 92 | 422 | 568 | 0 | 99.72 | 0 |
| EEE | 2014B | 694 | 521 | Exam: 100; TMA: 16 28 28 28 | 100 | yes | 4 | 4 | 165 | 165 | 45 | 88 | 321 | 393 | 0 | 97.2 | 0 |
| EEE | 2014J | 1188 | 882 | Exam: 100; TMA: 16 28 28 28 | 100 | yes | 4 | 4 | 205 | 205 | 52 | 88 | 410 | 597 | 0 | 99.56 | 0 |
| FFF | 2013B | 1614 | 1203 | CMA: 0 0 0 0 0 0 0; Exam: 100; TMA: 12.5 12.5 25 25 25 | 100 | yes | 12 | 5 | 408 | 366 | 56 | 96 | 324 | 324 | 0 | 99.25 | 0 |
| FFF | 2013J | 2283 | 1608 | CMA: 0 0 0 0 0 0 0; Exam: 100; TMA: 12.5 12.5 25 25 25 | 100 | yes | 12 | 5 | 545 | 496 | 76 | 99 | 343 | 343 | 0 | 98 | 0 |
| FFF | 2014B | 1500 | 1038 | CMA: 0 0 0 0 0 0 0; Exam: 100; TMA: 12.5 12.5 25 25 25 | 100 | yes | 12 | 5 | 380 | 355 | 74 | 95 | 309 | 309 | 0 | 97.25 | 0 |
| FFF | 2014J | 2365 | 1510 | CMA: 0 0 0 0 0 0 0; Exam: 100; TMA: 12.5 12.5 25 25 25 | 100 | yes | 12 | 5 | 454 | 402 | 44 | 95 | 334 | 334 | 0 | 97.5 | 0 |
| GGG | 2013J | 952 | 886 | CMA: 0 0 0 0 0 0; Exam: 100; TMA: 0 0 0 | 0 | no | 9 | 0 | 457 | 0 | 886 | 1 | 1 | 1 | 0 | 0 | 0 |
| GGG | 2014B | 833 | 733 | CMA: 0 0 0 0 0 0; Exam: 100; TMA: 0 0 0 | 0 | no | 9 | 0 | 372 | 0 | 733 | 1 | 1 | 1 | 0 | 0 | 0 |
| GGG | 2014J | 749 | 623 | CMA: 0 0 0 0 0 0; Exam: 100; TMA: 0 0 0 | 0 | no | 9 | 0 | 314 | 0 | 623 | 1 | 1 | 1 | 0 | 0 | 0 |

Module presentations whose weights that are not exams sum to exactly 100: 19 of 22.
Not 100: GGG 2013J (sum 0), GGG 2014B (sum 0), GGG 2014J (sum 0).

### Observations

- studentAssessment.csv: 173 records have an empty score (counted as 0 by the rule), 1909 records are marked as banked (carried over from an earlier presentation), 0 repeat an (assessment, student) pair, 0 refer to an assessment that is not in assessments.csv, 0 have a score outside 0-100.
- studentInfo.csv: 28785 distinct students in 32593 rows; 3538 students appear in more than one module presentation; 0 rows repeat a student within one module presentation.
- final_result: Distinction 3024, Fail 7052, Pass 12361, Withdrawn 10156.
- 0 (assessment, student) records belong to a student who is not in studentInfo.csv for that module presentation.

## UCI Student Performance: one row per subject and school

U = 20, L = 0. G1, G2 and G3 are whole numbers.

| subject | school | students | G3 = 0 | G1 = 0 | G2 = 0 | distinct G1 | distinct G2 | distinct G3 | distinct G3 without the zeros | lowest G3 | highest G3 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| mathematics | GP | 349 | 34 | 0 | 13 | 17 | 17 | 18 | 17 | 0 | 20 |
| mathematics | MS | 46 | 4 | 0 | 0 | 13 | 13 | 14 | 13 | 0 | 19 |
| portuguese | GP | 423 | 1 | 1 | 0 | 13 | 14 | 17 | 16 | 0 | 19 |
| portuguese | MS | 226 | 14 | 0 | 7 | 16 | 15 | 15 | 14 | 0 | 19 |

### Observations

- 1044 of the 1044 data rows write G1 and G2 as quoted text and G3 as a number; all three are whole numbers once read.
- The dataset's own description says that 382 students appear in both files (mathematics and Portuguese); the files carry no student identifier.
