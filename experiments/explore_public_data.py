"""A first look at the public datasets (docs/analysis/15 step E1). No grading is run.

Run from the repository root:

    python experiments/explore_public_data.py

Reads data/public/ and writes, as UTF-8, to results/extension/:

    exploration.md                       every table, readable
    exploration_open_university.csv      one row per module presentation
    exploration_open_university_weights.csv   one row per assessment
    exploration_uci.csv                  one row per subject and school

Open University scores follow the rule of docs/analysis/15 section 3.2:
the sum of weight x score / 100 over the assessments that are not exams, an
assessment with no record or with an empty score counting as 0, for every
student of the presentation whose final result is not Withdrawn. The sum is
computed in exact decimal arithmetic and rounded half up afterwards.

The output is the same, byte for byte, on every run.
"""

import csv
import os
import re
import sys
from collections import Counter, defaultdict
from decimal import ROUND_HALF_UP, Decimal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
UCI = os.path.join(ROOT, "data", "public", "uci_student_performance")
OU = os.path.join(ROOT, "data", "public", "open_university_learning_analytics")
OUT = os.path.join(ROOT, "results", "extension")

EXPECTED_ROWS = {"student-por.csv": 649, "studentInfo.csv": 32593, "assessments.csv": 206,
                 "studentAssessment.csv": 173912, "courses.csv": 22}


def read(folder, name, delimiter=","):
    with open(os.path.join(folder, name), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delimiter))


def write_csv(name, header, rows):
    with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def markdown_table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(x) for x in row) + " |" for row in rows]
    return "\n".join(lines)


def plain(number):
    """A Decimal without trailing zeros or an exponent."""
    text = format(number, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def rounded(value, decimals):
    return value.quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)


# --------------------------------------------------------------------------
# Open University Learning Analytics
# --------------------------------------------------------------------------

def open_university():
    courses = read(OU, "courses.csv")
    assessments = read(OU, "assessments.csv")
    info = read(OU, "studentInfo.csv")
    records = read(OU, "studentAssessment.csv")
    counts = {"courses.csv": len(courses), "assessments.csv": len(assessments),
              "studentInfo.csv": len(info), "studentAssessment.csv": len(records)}

    notes = []
    by_class = defaultdict(list)                    # (module, presentation) -> assessments
    class_of = {}
    for a in assessments:
        key = (a["code_module"], a["code_presentation"])
        by_class[key].append(a)
        class_of[a["id_assessment"]] = key
    empty_weight = sum(1 for a in assessments if a["weight"].strip() == "")
    if empty_weight:
        notes.append(f"{empty_weight} assessments have an empty weight (counted as 0).")

    # (assessment, student) -> score text; duplicates and unknown assessments are reported
    score_of = {}
    duplicates = unknown = empty_scores = banked = out_of_range = 0
    for r in records:
        key = (r["id_assessment"], r["id_student"])
        if r["id_assessment"] not in class_of:
            unknown += 1
        if key in score_of:
            duplicates += 1
        score_of[key] = r["score"].strip()
        empty_scores += r["score"].strip() == ""
        banked += r["is_banked"].strip() == "1"
        if r["score"].strip() != "" and not 0 <= Decimal(r["score"]) <= 100:
            out_of_range += 1
    notes.append(f"studentAssessment.csv: {empty_scores} records have an empty score "
                 f"(counted as 0 by the rule), {banked} records are marked as banked "
                 f"(carried over from an earlier presentation), {duplicates} repeat an "
                 f"(assessment, student) pair, {unknown} refer to an assessment that is not in "
                 f"assessments.csv, {out_of_range} have a score outside 0-100.")

    students = defaultdict(list)                    # class -> rows of studentInfo
    for s in info:
        students[(s["code_module"], s["code_presentation"])].append(s)
    repeated_in_class = sum(
        sum(c - 1 for c in Counter(s["id_student"] for s in rows).values() if c > 1)
        for rows in students.values())
    per_student = Counter(s["id_student"] for s in info)
    notes.append(f"studentInfo.csv: {len(per_student)} distinct students in {len(info)} rows; "
                 f"{sum(1 for c in per_student.values() if c > 1)} students appear in more than "
                 f"one module presentation; {repeated_in_class} rows repeat a student within "
                 f"one module presentation.")
    results = Counter(s["final_result"] for s in info)
    notes.append("final_result: " + ", ".join(f"{k} {results[k]}" for k in sorted(results)) + ".")

    # Records of students who are not in studentInfo for the class of the assessment.
    members = {key: {s["id_student"] for s in rows} for key, rows in students.items()}
    strangers = sum(1 for (a, student) in score_of
                    if a in class_of and student not in members.get(class_of[a], ()))
    notes.append(f"{strangers} (assessment, student) records belong to a student who is not in "
                 f"studentInfo.csv for that module presentation.")

    class_rows, weight_rows = [], []
    usable = []
    for c in sorted(courses, key=lambda c: (c["code_module"], c["code_presentation"])):
        key = (c["code_module"], c["code_presentation"])
        items = sorted(by_class.get(key, []), key=lambda a: int(a["id_assessment"]))
        weights = {a["id_assessment"]: Decimal(a["weight"].strip() or "0") for a in items}
        by_type = defaultdict(list)
        for a in items:
            by_type[a["assessment_type"]].append(weights[a["id_assessment"]])
            weight_rows.append([key[0], key[1], a["id_assessment"], a["assessment_type"],
                                a["date"], plain(weights[a["id_assessment"]])])
        not_exam = [a["id_assessment"] for a in items if a["assessment_type"] != "Exam"]
        weighted = [a for a in not_exam if weights[a] != 0]
        total_weight = sum((weights[a] for a in not_exam), Decimal(0))

        everyone = students.get(key, [])
        kept = [s for s in everyone if s["final_result"] != "Withdrawn"]
        missing_any = missing_weighted = zero = 0
        totals = []
        for s in kept:
            sid = s["id_student"]
            have = [a for a in not_exam if (a, sid) in score_of]
            missing_any += len(have) < len(not_exam)
            missing_weighted += any((a, sid) not in score_of for a in weighted)
            total = sum((weights[a] * Decimal(score_of[(a, sid)] or "0") for a in have),
                        Decimal(0)) / 100
            totals.append(total)
            zero += total == 0
        distinct = [len({rounded(t, d) for t in totals}) for d in (0, 1, 2)]
        exam_records = sum(1 for a in items if a["assessment_type"] == "Exam"
                           for s in kept if (a["id_assessment"], s["id_student"]) in score_of)
        fits = total_weight == 100
        if fits:
            usable.append(key)
        class_rows.append([
            key[0], key[1], len(everyone), len(kept),
            "; ".join(f"{t}: " + " ".join(plain(w) for w in by_type[t]) for t in sorted(by_type)),
            plain(total_weight), "yes" if fits else "no",
            len(not_exam), len(weighted), missing_any, missing_weighted, zero,
            distinct[0], distinct[1], distinct[2],
            plain(min(totals)) if totals else "", plain(max(totals)) if totals else "",
            exam_records])

    header = ["module", "presentation", "students", "students not withdrawn",
              "weights by type", "sum of weights that are not exams", "sum is 100",
              "assessments that are not exams", "of these with a weight above 0",
              "students missing at least one assessment that is not an exam",
              "students missing at least one weighted assessment",
              "students with a total of 0",
              "distinct totals rounded to whole numbers", "to 1 decimal", "to 2 decimals",
              "lowest total", "highest total", "exam records of these students"]
    write_csv("exploration_open_university.csv", header, class_rows)
    write_csv("exploration_open_university_weights.csv",
              ["module", "presentation", "assessment", "type", "date", "weight"], weight_rows)
    return counts, header, class_rows, usable, notes


# --------------------------------------------------------------------------
# UCI Student Performance
# --------------------------------------------------------------------------

# A data row that ends with G1 and G2 as quoted text and G3 as a number: ;"11";"12";13
QUOTED_GRADES = re.compile(r';"\d+";"\d+";\d+\s*$')


def uci():
    notes, rows, counts = [], [], {}
    quoted = 0
    for subject, name in (("mathematics", "student-mat.csv"), ("portuguese", "student-por.csv")):
        data = read(UCI, name, delimiter=";")
        counts[name] = len(data)
        with open(os.path.join(UCI, name), encoding="utf-8-sig", newline="") as f:
            quoted += sum(bool(QUOTED_GRADES.search(line)) for line in list(f)[1:])
        bad = [g for r in data for g in (r["G1"], r["G2"], r["G3"])
               if not g.strip().isdigit() or not 0 <= int(g) <= 20]
        if bad:
            notes.append(f"{name}: {len(bad)} grade values are not whole numbers in 0-20.")
        for school in sorted({r["school"] for r in data}):
            group = [r for r in data if r["school"] == school]
            g = {k: [int(r[k]) for r in group] for k in ("G1", "G2", "G3")}
            rows.append([subject, school, len(group), sum(x == 0 for x in g["G3"]),
                         sum(x == 0 for x in g["G1"]), sum(x == 0 for x in g["G2"]),
                         len(set(g["G1"])), len(set(g["G2"])), len(set(g["G3"])),
                         len({x for x in g["G3"] if x != 0}),
                         min(g["G3"]), max(g["G3"])])
    if quoted:
        notes.append(f"{quoted} of the {sum(counts.values())} data rows write G1 and G2 as quoted "
                     "text and G3 as a number; all three are whole numbers once read.")
    notes.append("The dataset's own description says that 382 students appear in both files "
                 "(mathematics and Portuguese); the files carry no student identifier.")
    header = ["subject", "school", "students", "G3 = 0", "G1 = 0", "G2 = 0", "distinct G1",
              "distinct G2", "distinct G3", "distinct G3 without the zeros", "lowest G3",
              "highest G3"]
    write_csv("exploration_uci.csv", header, rows)
    return counts, header, rows, notes


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    os.makedirs(OUT, exist_ok=True)

    ou_counts, ou_header, ou_rows, usable, ou_notes = open_university()
    uci_counts, uci_header, uci_rows, uci_notes = uci()

    counts = {**uci_counts, **ou_counts}
    count_rows = [[name, counts[name], EXPECTED_ROWS.get(name, ""),
                   "" if name not in EXPECTED_ROWS
                   else ("yes" if counts[name] == EXPECTED_ROWS[name] else "NO")]
                  for name in ("student-mat.csv", "student-por.csv", "courses.csv",
                               "assessments.csv", "studentInfo.csv", "studentAssessment.csv")]
    all_match = all(counts[name] == rows for name, rows in EXPECTED_ROWS.items())

    not_usable = [r for r in ou_rows if r[6] == "no"]
    parts = [
        "# Exploration of the public datasets",
        "",
        "Written by `python experiments/explore_public_data.py`; do not edit by hand.",
        "No grading is run here. The rules referred to are those of `docs/analysis/15` section 3.",
        "",
        "## Number of data rows",
        "",
        markdown_table(["file", "rows", "rows expected", "same"], count_rows),
        "",
        "`courses.csv` has one row per module presentation.",
        "",
        "## Open University Learning Analytics: one row per module presentation",
        "",
        "Totals are the sum of weight × score / 100 over the assessments that are not exams, for the",
        "students whose final result is not Withdrawn; a missing record or an empty score counts as 0.",
        "Totals are computed in exact decimal arithmetic and rounded half up.",
        "",
        markdown_table(ou_header, ou_rows),
        "",
        f"Module presentations whose weights that are not exams sum to exactly 100: {len(usable)} "
        f"of {len(ou_rows)}.",
        "Not 100: " + (", ".join(f"{r[0]} {r[1]} (sum {r[5]})" for r in not_usable) or "none") + ".",
        "",
        "### Observations",
        "",
        *[f"- {n}" for n in ou_notes],
        "",
        "## UCI Student Performance: one row per subject and school",
        "",
        "U = 20, L = 0. G1, G2 and G3 are whole numbers.",
        "",
        markdown_table(uci_header, uci_rows),
        "",
        "### Observations",
        "",
        *[f"- {n}" for n in uci_notes],
        "",
    ]
    with open(os.path.join(OUT, "exploration.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(parts))
    print("row counts as expected: " + ("yes" if all_match else "NO"))
    print("written: results/extension/exploration.md")
    return 0 if all_match else 1


if __name__ == "__main__":
    sys.exit(main())
