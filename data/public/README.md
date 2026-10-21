# Public datasets

Two public datasets, downloaded from their original sources. Both are CC BY 4.0.
No file here has been edited: the files are exactly as they came out of the
archives listed below, and the SHA-256 of each is given so that can be checked.

The rules used to turn them into classes and scores are written out in the
docstrings of `experiments/read_uci.py` and
`experiments/read_open_university.py`; the first look at them is produced by
`python experiments/explore_public_data.py`.

The download folder `_download/` is not part of the repository
(`.git/info/exclude`): it keeps the archives the files were taken from.

## UCI Student Performance

- Downloaded from: `https://archive.ics.uci.edu/static/public/320/student+performance.zip`
  (the download link of `https://archive.ics.uci.edu/dataset/320/student+performance`)
- Downloaded on: 2026-10-05
- Licence: CC BY 4.0
- DOI: 10.24432/C5TG7T
- Citation: Cortez, P. (2008). Student Performance [Dataset]. UCI Machine
  Learning Repository. https://doi.org/10.24432/C5TG7T

Kept here (`uci_student_performance/`), taken from `student.zip` inside that archive:

| file | bytes | SHA-256 |
|---|---|---|
| student-mat.csv | 56,993 | e47f9ee225e1ee6e69b7564e6dac7123e80b8486677fe111f351964cef5dec80 |
| student-por.csv | 93,220 | a7594a11d7771c0efe1a740824e0e833da9c4cad07c39a9766a874575563fb3f |

The archive itself is `_download/uci320.zip` (40,735 bytes, SHA-256
82ae9d66437b9808df42e8c89d2bb179c46e9cfbcf06f38abc1d20b3b747e177).

Rows: 395 (mathematics) and 649 (Portuguese), as the dataset's own description
states. Scores are whole numbers 0-20.

## Open University Learning Analytics (OULAD)

- Downloaded from: `https://ndownloader.figshare.com/files/8606371`
  — the file `anonymisedData.zip` of the authors' figshare record
  `https://doi.org/10.6084/m9.figshare.5081998.v1`, which is the record the
  dataset's own article cites under Data Citations. Three sources were to be
  tried in this order: this figshare record, then
  `https://analyse.kmi.open.ac.uk/open-dataset` and `.../open_dataset`, then
  the copy at UCI id 349. The first succeeded on the first attempt, so the
  other two were not used.
- Downloaded on: 2026-10-20
- Licence: CC BY 4.0
- Citation: Kuzilek, J., Hlosta, M., & Zdrahal, Z. (2017). Open University
  Learning Analytics dataset. Scientific Data, 4, 170171.
  https://doi.org/10.1038/sdata.2017.171

The archive is `_download/oulad_figshare.zip`: 46,750,706 bytes, SHA-256
90dda45037939953f979072fa70a809ebe07e90ec783c408762af7698a3825ec, MD5
7412686fd77cf0e0ee1e8c3e9b354308 — the MD5 equals the one published in the
figshare record, and the archive passes a complete integrity test.

Kept here (`open_university_learning_analytics/`). The archive also holds
`studentVle.csv` (453,836,331 bytes), `studentRegistration.csv` and `vle.csv`,
which this work does not use and which are not kept:

| file | bytes | rows | SHA-256 |
|---|---|---|---|
| assessments.csv | 8,200 | 206 | 8cc738fb88ad760571d6f2a23059bfee0ffcae3bcd830514c9cbd5c6d5a046f1 |
| courses.csv | 526 | 22 | 4f16eee7454b15e109b0a21a0e43be820e6846ed6f9301bb7feb5ab5ad737a75 |
| studentAssessment.csv | 5,690,310 | 173,912 | fd5320786328d05af841ee7dd4b5871b9dada3b9fe9d6a3642b2f42635510a6e |
| studentInfo.csv | 3,461,652 | 32,593 | 7e6f3e474a5eee00639d2a414a6c7e928745823c2d2c2563ca1780145f99b0d6 |

Every row count matches the numbers published with the dataset.
