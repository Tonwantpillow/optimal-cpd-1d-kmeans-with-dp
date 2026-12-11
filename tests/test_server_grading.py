"""The web server grades with DP-CPD (omega_ckmeans.grade) and nothing else.

Checks that a grade can be skipped between groups, that the result, the
execution log and the export agree, that exhaustive search only checks
DP-CPD, and that data no CPD can grade is refused. Needs the server's packages
(fastapi, pandas), which the backend image has.
"""

import asyncio
import io
import os

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("pandas")

import server  # noqa: E402
from fastapi import HTTPException, UploadFile  # noqa: E402
from omega_ckmeans import check_input, grade  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(__file__))


def run(contents, filename, labels):
    async def collect():
        logs, result, error = [], None, None
        async for event in server.calculation_events(contents, filename, labels):
            if event["type"] == "log":
                logs.append(event)
            elif event["type"] == "result":
                result = event["data"]
            else:
                error = event
        return logs, result, error

    return asyncio.run(collect())


def read_data(name):
    with open(os.path.join(ROOT, "data", name), "rb") as f:
        return f.read()


def clusters_of(grading):
    """The groups of one grading, as the export takes them."""
    return [{k: row[k] for k in ("grade", "min", "max", "amount")}
            for row in grading["rows"] if not row["skipped"]]


def test_interior_gap_skips_a_middle_grade():
    logs, result, error = run(read_data("tc11_interior_skip.csv"), "tc11.csv", "A,B,C,D,F")
    assert error is None
    assert result["label_rule"] == "omega_ckmeans"
    assert result["method_name"] == server.RULE_METHOD_NAME
    used = result["gradings"][0]
    assert used["chosen"] and used["option"] == 1
    assert used["N"] == 4
    assert used["skipped_labels"] == ["C"]

    rows = used["rows"]
    assert [row["grade"] for row in rows] == ["A", "B", "C", "D", "F"]
    skipped = rows[2]
    assert skipped["skipped"] is True
    # The gap above the third group, where the package put it.
    assert skipped["gap_position"] == 2
    assert (skipped["gap_low"], skipped["gap_high"]) == (32.0, 70.0)
    assert [c["grade"] for c in clusters_of(used)] == ["A", "B", "D", "F"]
    assert sum(c["amount"] for c in clusters_of(used)) == result["n"] == 40

    # DP-CPD is the only method; there is no ranking of methods.
    assert result["method_name"] == "DP-CPD"
    assert "method_scores" not in result


def test_exhaustive_only_checks_dp_cpd():
    logs, result, _ = run(read_data("tc11_interior_skip.csv"), "tc11.csv", "A,B,C,D,F")
    check = result["exhaustive"]
    assert check["mode"] == "auto"
    assert check["ran"] is True
    assert check["matches"] is True
    assert check["omega_prime"] == result["omega_prime"]
    # No other method is run or traced.
    assert all(e["title"].startswith("DP-CPD ·") for e in logs if e["level"] == "formula")
    assert not any("k-means" in e["title"] or "Dynamic Programming" in e["title"] for e in logs)


def test_exhaustive_check_is_exact():
    # Equal gaps of 0.3 are not equal in floating point: the float check this
    # replaced found Ω′ = 1.0 here and reported a mismatch that was its own.
    _, result, error = run(b"score\n13.9\n13.6\n13.3\n13.0\n", "tenths.csv", "A,B,C,D")
    assert error is None
    check = result["exhaustive"]
    assert check["ran"] and check["matches"] is True
    assert check["omega_prime"] == result["omega_prime"] == 0.7021
    assert result["steps"]["decimals"] == 1


def test_exhaustive_covers_every_number_of_groups():
    # Same space as DP-CPD: K = 1..min(|L|, n′), equal scores kept together.
    from math import comb

    checked = check_input([90.0, 90.0, 80.0, 70.0, 70.0, 60.0], ["A", "B", "C"], 100, 0)
    budget = server.exhaustive_budget(checked)
    assert budget["candidate_count"] == sum(comb(3, k - 1) for k in range(1, 4))


def test_records_match_grade():
    import pandas as pd

    scores = pd.read_csv(os.path.join(ROOT, "data", "tc11_interior_skip.csv"))["score"]
    _, result, _ = run(read_data("tc11_interior_skip.csv"), "tc11.csv", "A,B,C,D,F")
    expected = grade(sorted(scores.tolist(), reverse=True), list("ABCDF"), 100, 0)
    assert [r["label"] for r in result["labeled_records"]] == list(expected.score_labels)
    assert result["omega_prime"] == round(float(expected.evaluation.omega_prime), 4)


def test_log_matches_result():
    logs, result, _ = run(read_data("tc11_interior_skip.csv"), "tc11.csv", "A,B,C,D,F")
    rule_logs = [e for e in logs if e["title"].startswith("DP-CPD ·")]
    omega1 = next(e for e in rule_logs if "Ω1" in e["title"])
    assert "1 − |Θ − θ| / Θ" in omega1["detail"]
    assert f"= {result['gradings'][0]['omega1']:.6f}" in omega1["detail"]
    final = next(e for e in rule_logs if e["anchor"])
    logged_omega_prime = float(final["detail"].rsplit("=", 1)[1])
    assert round(logged_omega_prime, 4) == result["omega_prime"]
    placement = next(e for e in rule_logs if "วางตัวอักษรเกรด" in e["title"])
    assert "C → ระหว่าง B กับ D" in placement["detail"]


def test_no_log_uses_the_old_omega1_formula():
    logs, _, _ = run(read_data("tc11_interior_skip.csv"), "tc11.csv", "A,B,C,D,F")
    assert not any("θ[ตัวเล็ก] /" in e["detail"] for e in logs)


def test_refuses_data_no_cpd_can_grade():
    # Two distinct scores support at most 2·2 + 1 = 5 grades; ask for 6.
    contents = ("score\n" + "\n".join(["80"] * 5 + ["40"] * 5) + "\n").encode()
    logs, result, error = run(contents, "two_values.csv", "A,B,C,D,E,F")
    assert result is None
    assert error["status_code"] == 400
    assert "2n′ + 1" in error["message"]
    assert not any("DP-CPD" in e["title"] for e in logs)


def test_preflight_refuses_what_the_run_would():
    # A score above U = 100 used to pass the preflight and fail only in the run.
    async def ask():
        upload = UploadFile(io.BytesIO(b"score\n105\n80\n60\n"), filename="over.csv")
        return await server.preflight(file=upload, labels="A,B,C")

    with pytest.raises(HTTPException) as caught:
        asyncio.run(ask())
    assert caught.value.status_code == 400
    assert "above U" in caught.value.detail


def test_fewer_scores_than_grades_is_gradable():
    # n < |L| used to be refused for the comparison methods; DP-CPD only needs
    # |L| <= 2n′ + 1 and leaves the rest of the grades in qualifying gaps.
    contents = b"score\n90\n60\n20\n"
    _, result, error = run(contents, "three.csv", "A,B,C,D,F")
    assert error is None
    used = result["gradings"][0]
    assert used["N"] <= 3
    assert len(used["skipped_labels"]) == 5 - used["N"]
    # The package's warning, said once.
    texts = [w["text"] for w in result["warnings"]]
    assert sum("คะแนนที่ไม่ซ้ำกัน 3 ค่า" in text for text in texts) == 1


def test_few_groups_are_warned_of():
    # |L| = 2: every grading has N < 3, where Ω2 is 1 by definition. Said
    # before the run of |L|, and after it of the N the result has.
    _, result, _ = run(read_data("tc11_interior_skip.csv"), "tc11.csv", "A,B")
    texts = [w["text"] for w in result["warnings"]]
    assert any(text.startswith("|L| = 2 ทำให้ N < 3") for text in texts)
    assert any(text.startswith(f"ผลลัพธ์มี N = {result['gradings'][0]['N']} กลุ่ม (< 3)")
               for text in texts)


def test_export_carries_the_skipped_grades():
    _, result, _ = run(read_data("tc11_interior_skip.csv"), "tc11.csv", "A,B,C,D,F")
    used = result["gradings"][0]
    payload = server.ExportRequest(
        format="csv",
        manifest=server.ExportManifest(
            skipped_labels=used["skipped_labels"],
            label_rule=result["label_rule"],
            method_name=result["method_name"],
            omega_prime=result["omega_prime"],
        ),
        clusters=clusters_of(used),
        records=result["labeled_records"],
    )
    manifest = server.export_frames(payload, "stamp")["Manifest"]
    fields = dict(zip(manifest["field"], manifest["value"]))
    assert fields["skipped_labels"] == "C"
    assert fields["label_rule"] == "omega_ckmeans"
    assert fields["omega_prime"] == result["omega_prime"]


def test_every_grading_with_the_same_omega_is_sent():
    # tc8 at |L| = 5: two partitions tie on Ω′, and their skipped grades can
    # sit in different gaps — 6 gradings in all, the one used first.
    _, result, error = run(read_data("tc8_small_n.csv"), "tc8.csv", "A,B,C,D,F")
    assert error is None
    tied, gradings = result["tied"], result["gradings"]
    assert tied["n_partitions"] == 2
    assert tied["complete"] and tied["n_gradings"] == len(gradings) == 6
    first = gradings[0]
    assert first["chosen"] and first["option"] == 1
    assert [r["grade"] for r in first["rows"]] == list("ABCDF")
    # The grading used is the one the records carry.
    by_label = {}
    for record in result["labeled_records"]:
        by_label[record["label"]] = by_label.get(record["label"], 0) + 1
    assert by_label == {c["grade"]: c["amount"] for c in clusters_of(first)}
    assert sum(g["chosen"] for g in gradings) == 1
    assert {g["omega_prime"] for g in gradings} == {result["omega_prime"]}
    # Different letters, not the same grading twice.
    letters = {tuple(g["skipped_labels"]) + tuple(g["cuts"]) for g in gradings}
    assert len(letters) == 6


def test_only_the_grading_used_when_omega_is_zero():
    # Every allowed partition ties at Ω′ = 0, so none is listed but the one used.
    _, result, error = run(b"score\n77\n5\n", "two.csv", "A,B")
    assert error is None
    assert result["omega_prime"] == 0
    assert result["tied"] is None
    assert len(result["gradings"]) == 1 and result["gradings"][0]["chosen"]
    assert any("Ω′ = 0" in w["text"] for w in result["warnings"])


def test_export_lists_the_tied_gradings():
    _, result, _ = run(read_data("tc8_small_n.csv"), "tc8.csv", "A,B,C,D,F")
    payload = server.ExportRequest(
        format="csv",
        manifest=server.ExportManifest(omega_prime=result["omega_prime"]),
        clusters=clusters_of(result["gradings"][0]),
        records=result["labeled_records"],
        ties=[
            {**g, "rows": [
                {k: r[k] for k in ("grade", "skipped", "min", "max", "amount") if k in r}
                for r in g["rows"]
            ]}
            for g in result["gradings"]
        ],
    )
    ties = server.export_frames(payload, "stamp")["Ties"]
    assert len(ties) == 6
    assert list(ties["used"]) == [True] + [False] * 5
    assert list(ties.columns[-5:]) == list("ABCDF")
