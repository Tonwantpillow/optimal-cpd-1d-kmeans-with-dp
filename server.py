from __future__ import annotations

import asyncio
import io
import json
import re
import threading
import time
import traceback
from collections.abc import AsyncIterator
from contextlib import aclosing
from itertools import islice
from datetime import datetime, timezone
from typing import Any, Literal
from urllib.parse import quote

import numpy as np
import pandas as pd
import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

import exhaustive
from omega_ckmeans import InputCheck, check_input, evaluate_partition
from omega_ckmeans import grade as omega_grade

# DP-CPD is the only method: it grades the scores. Exhaustive search is not a
# method next to it, only a brute-force check of its Ω′ when it is affordable.
RULE_METHOD_NAME = "DP-CPD"
# Gradings with the same best Ω′ sent to the page. They are counted in full;
# past this many only the count is shown.
MAX_TIED_SHOWN = 500
# Of those, the execution log lists this many.
MAX_TIED_LOGGED = 20


app = FastAPI(title="CPD Calculator API")

# --- Exhaustive-check cost budget ------------------------------------------
# Measured for exhaustive.best_allowed in the backend container: 919,311
# candidates in 12.4 s and 342,541 in 4.5 s ≈ 75,000/s, and about 100,000/s
# on 1,000–3,000 scores; rounded down for slower machines. The limits below
# are expressed in candidates so the UI can quote a cost before the user
# commits, instead of discovering it by waiting.
EXHAUSTIVE_RATE_PER_SEC = 60_000
EXHAUSTIVE_AUTO_LIMIT = 500_000          # ≈8 s — runs without asking
EXHAUSTIVE_CONFIRM_LIMIT = 20_000_000    # ≈6 min — needs an explicit opt-in
HEARTBEAT_SECONDS = 2.0                  # progress cadence during a long search

SCORE_COLUMN_NAMES = {
    "score",
    "scores",
    "performance",
    "value",
    "total",
    "คะแนน",
}

UPPER_BOUND, LOWER_BOUND = 100.0, 0.0

# Allow CORS for local development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    # Content-Disposition is not CORS-safelisted, so without this the browser
    # hides it and every export downloads under a generic fallback name.
    expose_headers=["Content-Disposition"],
)


class CalculationFlowError(Exception):
    """An error that can be shown safely in the execution log."""

    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def bilingual(thai: str, english: str) -> str:
    """One message the Thai UI can show and an English log can still grep."""
    return f"{thai} · {english}"


async def read_table(contents: bytes, filename: str) -> tuple[pd.DataFrame, str]:
    """Parse an uploaded CSV/XLSX into a DataFrame, or explain why we cannot."""
    filename_lower = filename.lower()
    source = io.BytesIO(contents)
    try:
        if filename_lower.endswith(".csv"):
            return await asyncio.to_thread(pd.read_csv, source), "CSV"
        if filename_lower.endswith((".xls", ".xlsx")):
            return await asyncio.to_thread(pd.read_excel, source), "Excel"
    except Exception as exc:  # malformed file, wrong encoding, corrupt workbook
        raise CalculationFlowError(
            400,
            bilingual(
                f"เปิดไฟล์ “{filename}” ไม่สำเร็จ ไฟล์อาจเสียหายหรือไม่ใช่ตารางข้อมูล "
                f"({type(exc).__name__})",
                f"Could not parse {filename}: {exc}",
            ),
        ) from exc
    raise CalculationFlowError(
        400,
        bilingual(
            f"ไฟล์ “{filename}” ไม่ใช่ .csv หรือ .xlsx กรุณาแปลงไฟล์ก่อนอัปโหลด",
            "Unsupported file format. Please upload CSV or XLSX.",
        ),
    )


def select_score_column(df: pd.DataFrame) -> tuple[Any, str]:
    """Pick the score column by name, else fall back to the last numeric one."""
    named = next(
        (column for column in df.columns if str(column).strip().lower() in SCORE_COLUMN_NAMES),
        None,
    )
    if named is not None:
        return named, "ชื่อคอลัมน์มาตรฐาน"

    numeric_columns = df.select_dtypes(include=[np.number])
    if numeric_columns.empty:
        raise CalculationFlowError(
            400,
            bilingual(
                "ไม่พบคอลัมน์ตัวเลขในไฟล์ ต้องมีคอลัมน์คะแนนอย่างน้อยหนึ่งคอลัมน์ "
                "(ตั้งชื่อว่า score, total หรือ คะแนน จะแม่นยำที่สุด)",
                "No numeric columns found in data.",
            ),
        )
    # Documented behaviour is the LAST numeric column; the help text, the log,
    # and this line have to agree or the trace stops being auditable.
    return numeric_columns.columns[-1], "คอลัมน์ตัวเลขคอลัมน์สุดท้าย"


def extract_scores(df: pd.DataFrame, score_column: Any) -> tuple[np.ndarray, int]:
    """Return scores sorted descending, plus how many rows were unusable."""
    numeric_scores = pd.to_numeric(df[score_column], errors="coerce").to_numpy(dtype=float)
    finite_scores = numeric_scores[np.isfinite(numeric_scores)]
    removed_count = len(numeric_scores) - len(finite_scores)
    if len(finite_scores) == 0:
        raise CalculationFlowError(
            400,
            bilingual(
                f"คอลัมน์ “{score_column}” ไม่มีคะแนนที่เป็นตัวเลขเลย "
                "ตรวจสอบว่าเลือกคอลัมน์ถูกต้องและค่าไม่ได้ถูกบันทึกเป็นข้อความ",
                f"No valid numeric scores found in column {score_column}.",
            ),
        )
    return np.sort(finite_scores)[::-1], removed_count


def parse_labels(labels: str) -> list[str]:
    """Parse |L| from the comma-separated field, refusing anything ambiguous.

    |L| is a fixed input by mathematical necessity, so a label list that cannot
    be counted unambiguously is an error, not something to silently repair.
    """
    symbols = [symbol.strip() for symbol in labels.split(",") if symbol.strip()]
    if not symbols:
        raise CalculationFlowError(
            400,
            bilingual(
                "ยังไม่ได้ระบุระดับเกรด กรอกอย่างน้อย 2 ระดับ คั่นด้วยจุลภาค เช่น A, B, C",
                "Labels cannot be empty.",
            ),
        )

    seen: set[str] = set()
    duplicates: list[str] = []
    for symbol in symbols:
        if symbol in seen and symbol not in duplicates:
            duplicates.append(symbol)
        seen.add(symbol)
    if duplicates:
        raise CalculationFlowError(
            400,
            bilingual(
                f"ระดับเกรดซ้ำกัน: {', '.join(duplicates)} — |L| ต้องนับได้ชัดเจน "
                "ลบตัวที่ซ้ำออกก่อนคำนวณ",
                f"Duplicate grade labels: {', '.join(duplicates)}.",
            ),
        )

    if len(symbols) < 2:
        raise CalculationFlowError(
            400,
            bilingual(
                "ต้องมีระดับเกรดอย่างน้อย 2 ระดับ การแบ่งกลุ่มเดียวทำให้ Ω′ = 1 เสมอ "
                "ซึ่งไม่มีความหมายในการเปรียบเทียบ",
                "At least 2 grade labels are required.",
            ),
        )
    return symbols


def check_gradable(values_desc: np.ndarray, grade_symbols: list[str]) -> InputCheck:
    """Refuse input DP-CPD cannot take, before anything runs.

    The package checks it the way `grade()` will: scores within [L, U] and
    exact with at most 4 decimals, and an allowed partition at all. N groups
    leave θ = |L| − N grades unused and have at most N + 1 qualifying gaps, so
    one exists exactly when |L| ≤ 2n′ + 1, n′ being the distinct scores on
    the package's integer grid.
    """
    try:
        checked = check_input(values_desc.tolist(), grade_symbols, UPPER_BOUND, LOWER_BOUND)
    except ValueError as exc:
        raise CalculationFlowError(
            400,
            bilingual(f"DP-CPD ใช้กับข้อมูลนี้ไม่ได้: {exc}", f"DP-CPD cannot grade: {exc}"),
        ) from exc
    if not checked.gradable:
        num_labels, max_labels = checked.num_labels, checked.max_labels_supported
        raise CalculationFlowError(
            400,
            bilingual(
                f"แบ่งกลุ่มไม่ได้: |L| = {num_labels} มากกว่า 2n′ + 1 = {max_labels} "
                f"(n′ = {checked.n_distinct} คะแนนที่ไม่ซ้ำ) ไม่มีการแบ่งใดที่เว้นเกรดได้ครบตามกติกา θ ≤ Θ "
                f"— ลดระดับเกรดเหลือไม่เกิน {max_labels} ระดับ",
                f"Not gradable: |L|={num_labels} > 2n'+1={max_labels}.",
            ),
        )
    return checked


def exhaustive_budget(checked: InputCheck) -> dict[str, Any]:
    """Quote the cost of the exhaustive check before anyone commits to it.

    It covers what DP-CPD covers: every K = 1..min(|L|, n′), equal scores kept
    together, so Σ C(n′−1, K−1) candidates.
    """
    n_distinct = checked.n_distinct
    max_groups = min(checked.num_labels, n_distinct)
    candidate_count = exhaustive.count_partitions(n_distinct, checked.num_labels)
    estimated_seconds = round(candidate_count / EXHAUSTIVE_RATE_PER_SEC, 1)
    if candidate_count <= EXHAUSTIVE_AUTO_LIMIT:
        mode = "auto"
    elif candidate_count <= EXHAUSTIVE_CONFIRM_LIMIT:
        mode = "confirm"
    else:
        mode = "refused"
    return {
        "candidate_count": candidate_count,
        "candidate_formula": f"Σ C({n_distinct - 1}, K−1), K = 1…{max_groups}",
        "estimated_seconds": estimated_seconds,
        "mode": mode,
        "auto_limit": EXHAUSTIVE_AUTO_LIMIT,
        "confirm_limit": EXHAUSTIVE_CONFIRM_LIMIT,
        "estimated_text": format_duration(estimated_seconds),
    }


def format_duration(seconds: float) -> str:
    if seconds < 1:
        return "ไม่ถึง 1 วินาที"
    if seconds < 90:
        return f"~{seconds:.0f} วินาที"
    if seconds < 5400:
        return f"~{seconds / 60:.0f} นาที"
    return f"~{seconds / 3600:.1f} ชั่วโมง"


def package_warnings(
    codes: Any,
    checked: InputCheck,
    n_groups: int | None = None,
) -> list[dict[str, str]]:
    """The package's warning codes in the words of the page.

    `n_groups` is N of the result, for the codes of `grade()`.
    """
    warnings: list[dict[str, str]] = []
    for code in codes:
        if code == "few_labels":
            level, text = "warning", (
                f"|L| = {checked.num_labels} ทำให้ N < 3 → Ω2 ถูกบังคับเป็น 1 ตามนิยาม "
                "ค่า Ω′ ที่ได้จึงสูงเกินจริงและเทียบกับ |L| อื่นไม่ได้"
            )
        elif code == "few_distinct_scores":
            level, text = "info", (
                f"มีคะแนนที่ไม่ซ้ำกัน {checked.n_distinct} ค่า น้อยกว่า |L| = {checked.num_labels} "
                f"จึงแบ่งได้ไม่เกิน {checked.n_distinct} กลุ่ม "
                f"และต้องเว้นอย่างน้อย {checked.num_labels - checked.n_distinct} เกรด"
            )
        elif code == "few_groups":
            level, text = "warning", (
                f"ผลลัพธ์มี N = {n_groups} กลุ่ม (< 3) → Ω2 = 1 โดยนิยาม "
                "ค่า Ω′ นี้จึงไม่สะท้อนระยะห่างระหว่างกลุ่มจริง"
            )
        elif code == "omega_zero":
            level, text = "warning", (
                "ทุกการแบ่งที่ผ่าน θ ≤ Θ ได้ Ω′ = 0 เท่ากันหมด "
                "การแบ่งที่เลือกจึงไม่ได้ดีกว่าการแบ่งอื่น"
            )
        else:
            # A code this page has no words for yet: say it as it is.
            level, text = "info", code
        warnings.append({"level": level, "text": text})
    return warnings


def data_warnings(
    sample_size: int,
    checked: InputCheck,
    removed_count: int,
) -> list[dict[str, str]]:
    """Say out loud everything that makes a result less trustworthy."""
    num_labels = checked.num_labels
    warnings = package_warnings(checked.warnings, checked)
    if sample_size < 3 * num_labels:
        warnings.append({
            "level": "warning",
            "text": (
                f"ข้อมูลมีเพียง {sample_size:,} คะแนนต่อ {num_labels} เกรด "
                f"(เฉลี่ย {sample_size / num_labels:.1f} คนต่อเกรด) "
                "ผลที่ได้ไวต่อคะแนนเดี่ยวมาก ใช้อ้างอิงอย่างระวัง"
            ),
        })
    if removed_count:
        warnings.append({
            "level": "info",
            "text": f"ตัดแถวที่ว่างหรือไม่ใช่ตัวเลขออก {removed_count:,} รายการก่อนคำนวณ",
        })
    return warnings


def grading_rows(
    values_desc: np.ndarray,
    grading: Any,
    upper_bound: float,
    lower_bound: float,
) -> tuple[list[dict[str, Any]], Any]:
    """One row per grade in label order for one grading of the package: a
    `GradeResult` or a `TiedGrading`.

    A skipped grade becomes a row for the gap the package placed it at.
    Returns the rows and the function that names a gap position.
    """
    bounds = [0, *(int(cut) for cut in grading.cuts), len(values_desc)]
    segments = [values_desc[a:b] for a, b in zip(bounds[:-1], bounds[1:])]
    group_labels = list(grading.group_labels)
    n_groups = len(group_labels)
    skipped_at = dict(zip(grading.skipped_gaps, grading.skipped_labels))

    def gap_name(position: int) -> str:
        if position == 0:
            return "ขอบบน (γu)"
        if position == n_groups:
            return "ขอบล่าง (γl)"
        return f"ระหว่าง {group_labels[position - 1]} กับ {group_labels[position]} (δ{position})"

    # Gap p is above group p: position 0 is the top edge, position N the
    # bottom edge. Walking them in order gives the grades in label order.
    rows: list[dict[str, Any]] = []
    for position in range(n_groups + 1):
        if position in skipped_at:
            rows.append({
                "grade": skipped_at[position],
                "skipped": True,
                "gap_position": position,
                "gap_high": float(segments[position - 1][-1]) if position > 0 else upper_bound,
                "gap_low": float(segments[position][0]) if position < n_groups else lower_bound,
                "gap_name": gap_name(position),
                "amount": 0,
            })
        if position < n_groups:
            segment = segments[position]
            rows.append({
                "grade": group_labels[position],
                "skipped": False,
                "min": float(segment.min()),
                "max": float(segment.max()),
                "amount": int(len(segment)),
            })
    return rows, gap_name


def omega_fields(evaluation: Any) -> dict[str, float]:
    """Ω′, its three terms and σ of one partition, rounded as the page shows them."""
    return {
        name: round(float(getattr(evaluation, name)), 4)
        for name in ("omega_prime", "omega1", "omega2", "omega3", "sigma")
    }


def grading_entry(
    option: int,
    grading: Any,
    chosen: bool,
    values_desc: np.ndarray,
    upper_bound: float,
    lower_bound: float,
) -> dict[str, Any]:
    """One grading as the page shows it: a `GradeResult` or a `TiedGrading`."""
    rows, _ = grading_rows(values_desc, grading, upper_bound, lower_bound)
    return {
        "option": option,
        "chosen": chosen,
        "N": int(grading.evaluation.N),
        **omega_fields(grading.evaluation),
        "cuts": [int(cut) for cut in grading.cuts],
        "skipped_labels": list(grading.skipped_labels),
        "rows": rows,
    }


def gradings_payload(
    rule: Any,
    values_desc: np.ndarray,
    upper_bound: float,
    lower_bound: float,
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """The gradings the page can show, DP-CPD's first, and how many tie.

    Every grading with the same best Ω′ as DP-CPD's, as far as the page shows
    them. When the best Ω′ is 0 every allowed partition ties and listing them
    says nothing: then only DP-CPD's grading, and no tie summary.
    """
    if rule.tied is None:
        return [grading_entry(1, rule, True, values_desc, upper_bound, lower_bound)], None
    taken = list(islice(rule.tied.gradings, MAX_TIED_SHOWN + 1))
    # The rest is never listed; closing the generator frees the search tables
    # it holds instead of keeping them until the request ends.
    rule.tied.gradings.close()
    complete = len(taken) <= MAX_TIED_SHOWN
    gradings = [
        grading_entry(option, tied, bool(tied.chosen), values_desc, upper_bound, lower_bound)
        for option, tied in enumerate(taken[:MAX_TIED_SHOWN], start=1)
    ]
    summary = {
        "n_partitions": int(rule.tied.n_partitions),
        "n_gradings": len(taken) if complete else None,
        "complete": complete,
    }
    return gradings, summary


def step_partitions(
    values_desc: np.ndarray,
    rule: Any,
    num_labels: int,
    upper_bound: float,
    lower_bound: float,
) -> list[dict[str, Any]]:
    """Each N's partition for the step-by-step figure of the results page.

    An N that passes θ ≤ Θ shows its best allowed partition, the one DP-CPD
    compared. An N that fails shows its best partition without the rule, the
    one the rule turns down, which `grade()` found in the same search
    (best_without_rule). Cuts are positions in `values_desc`, which `grade()`
    was called with.
    """
    values = values_desc.tolist()
    rows = []
    for item in rule.per_n:
        n_groups = int(item["N"])
        row = {
            "N": n_groups,
            "allowed": bool(item["allowed"]),
            # More groups than distinct scores: no partition at all.
            "possible": n_groups <= rule.n_distinct,
            "theta": num_labels - n_groups,
            "Theta": None,
            "omega_prime": None,
            "cuts": None,
        }
        cuts = item["cuts"] if item["allowed"] else item["cuts_without_rule"]
        if cuts is not None:
            evaluation = evaluate_partition(values, cuts, num_labels, upper_bound, lower_bound)
            row.update(
                Theta=int(evaluation.Theta),
                omega_prime=round(float(evaluation.omega_prime), 4),
                cuts=[int(cut) for cut in evaluation.cuts],
            )
        rows.append(row)
    return rows


def rule_partition(
    values_desc: np.ndarray,
    rule: Any,
    num_labels: int,
    upper_bound: float,
    lower_bound: float,
) -> tuple[list[tuple[float, float]], list[dict[str, Any]], list[str]]:
    """The groups of a `grade()` result as the page and the execution log show them.

    `grade()` was called with `values_desc` itself, so its cuts are positions
    in `values_desc`.

    Returns the highest and lowest score of each group, one row per grade in
    label order (a skipped grade becomes a row for the gap it was placed at),
    and the placement lines for the execution log.
    """
    bounds = [0, *rule.cuts, len(values_desc)]
    cluster_bounds = [
        (float(values_desc[a]), float(values_desc[b - 1]))
        for a, b in zip(bounds[:-1], bounds[1:])
    ]
    evaluation = rule.evaluation

    group_labels = list(rule.group_labels)
    n_groups = len(group_labels)
    rows, gap_name = grading_rows(values_desc, rule, upper_bound, lower_bound)

    widest = max(evaluation.widths)
    gaps = [evaluation.gamma_u, *evaluation.gaps, evaluation.gamma_l]
    gap_lines = [
        f"{gap_name(position)} = {gap:g} {'≥' if gap >= widest else '<'} W = {widest:g}"
        + (" → เข้าเกณฑ์" if gap >= widest else "")
        for position, gap in enumerate(gaps)
    ]
    skipped_lines = [
        f"{row['grade']} → {row['gap_name']}: ช่วงคะแนน {row['gap_low']:g}–{row['gap_high']:g}"
        for row in rows if row["skipped"]
    ]
    placement = [
        f"θ = |L| − N = {num_labels} − {n_groups} = {evaluation.theta} เกรดต้องเว้น, "
        f"Θ = {evaluation.Theta} ช่องว่างเข้าเกณฑ์ (กว้าง ≥ กลุ่มที่กว้างที่สุด W = {widest:g})",
        *gap_lines,
        "ลำดับการวาง: ช่องว่างขอบก่อน (กว้างกว่าก่อน) แล้วช่องว่างระหว่างกลุ่ม (กว้างกว่าก่อน); "
        "กว้างเท่ากันเลือกตำแหน่งล่างกว่า; หนึ่งช่องเว้นได้หนึ่งเกรด",
        *(skipped_lines or ["ไม่มีเกรดที่เว้น"]),
        f"กลุ่มได้เกรด (บนลงล่าง): {', '.join(group_labels)}",
    ]
    return cluster_bounds, rows, placement


class EventLog:
    """The execution log of one run: numbers every entry and stamps it with the
    time since the run started."""

    def __init__(self) -> None:
        self.started_at = time.perf_counter()
        self.step = 0

    def elapsed_ms(self) -> float:
        return (time.perf_counter() - self.started_at) * 1000

    def event(
        self,
        title: str,
        detail: str,
        level: str = "info",
        anchor: bool = False,
    ) -> dict[str, Any]:
        """One log entry. `anchor` marks the one entry the results page's
        link to the log should jump to."""
        self.step += 1
        elapsed_ms = round(self.elapsed_ms(), 1)
        print(f"[CPD step {self.step:02d}] {title}: {detail}", flush=True)
        return {
            "type": "log",
            "step": self.step,
            "level": level,
            "title": title,
            "detail": detail,
            "elapsed_ms": elapsed_ms,
            "anchor": anchor,
        }

    def error(self, status_code: int, message: str) -> dict[str, Any]:
        """The event that ends a run that failed."""
        return {
            "type": "error",
            "status_code": status_code,
            "message": message,
            "elapsed_ms": round(self.elapsed_ms(), 1),
        }


def number_list(values: list[float] | np.ndarray, limit: int = 40) -> str:
    """Format calculation inputs without flooding the trace for huge datasets."""
    shown = ", ".join(f"{float(value):g}" for value in values[:limit])
    hidden_count = len(values) - limit
    if hidden_count <= 0:
        return f"[{shown}]"
    return f"[{shown}, … +{hidden_count} values]"


def omega_trace_events(
    log: "EventLog",
    evaluation: Any,
    cluster_bounds: list[tuple[float, float]],
    values_desc: np.ndarray,
    num_labels: int,
):
    """Log entries that explain how every Ω component of DP-CPD's partition was
    derived. The values come from the package's evaluation; this only writes
    them out, with the scores they were taken from."""
    pvis = evaluation.widths
    widest_pvi = max(pvis)
    deltas = evaluation.gaps
    boundary_gaps = [evaluation.gamma_u, *deltas, evaluation.gamma_l]
    cluster_lines = [
        f"C{index + 1}: [{high:g}, {low:g}] → PVI{index + 1} = {high:g} - {low:g} = {width:g}"
        for index, ((high, low), width) in enumerate(zip(cluster_bounds, pvis))
    ]
    yield log.event(
        f"{RULE_METHOD_NAME} · Partition/PVI",
        "\n".join(
            [
                f"cuts = {evaluation.cuts}; N = {evaluation.N}",
                *cluster_lines,
                f"PVI = {number_list(pvis)}",
                f"widest PVI = max(PVI) = {widest_pvi:g}",
            ]
        ),
        "formula",
    )

    named_gaps = [f"γu={evaluation.gamma_u:g}"]
    named_gaps.extend(f"δ{index + 1}={value:g}" for index, value in enumerate(deltas))
    named_gaps.append(f"γl={evaluation.gamma_l:g}")
    if evaluation.Theta >= 1:
        raw_omega1 = 1 - abs(evaluation.Theta - evaluation.theta) / evaluation.Theta
        omega1_formula = (
            f"Ω1 = clamp(1 − |Θ − θ| / Θ, 0, 1) "
            f"= clamp(1 − |{evaluation.Theta} − {evaluation.theta}| / {evaluation.Theta}, 0, 1) "
            f"= {evaluation.omega1:.6f} (raw={raw_omega1:.6f})"
        )
    else:
        omega1_formula = "Ω1 = 1 because Θ (Theta, ตัวใหญ่) = 0"
    yield log.event(
        f"{RULE_METHOD_NAME} · Ω1 การจัดสรร label",
        "\n".join(
            [
                "สัญลักษณ์: θ (theta, ตัวเล็ก) ≠ Θ (Theta, ตัวใหญ่)",
                "θ = จำนวน labels ที่ไม่ได้ถูก assign",
                "Θ = จำนวน gaps ที่กว้างอย่างน้อยเท่ากับ widest PVI",
                f"θ (theta, ตัวเล็ก) = |L| - N = {num_labels} - {evaluation.N} = {evaluation.theta}",
                f"boundary gaps = [{', '.join(named_gaps)}]",
                f"condition: gap ≥ widest PVI = {widest_pvi:g}",
                (
                    f"Θ (Theta, ตัวใหญ่) = count({number_list(boundary_gaps)} "
                    f"≥ {widest_pvi:g}) = {evaluation.Theta}"
                ),
                omega1_formula,
            ]
        ),
        "formula",
    )

    if evaluation.N >= 3:
        # The gaps D_min and D_max add up, for the reader to check the sums.
        adjacent_gaps = np.abs(np.diff(values_desc))
        sorted_gaps = np.sort(adjacent_gaps)
        gap_count = evaluation.N - 1
        d_min, d_max = evaluation.d_min, evaluation.d_max
        delta_sum = sum(deltas)
        if d_max == d_min:
            omega2_formula = "Ω2 = 1 because D_max - D_min = 0"
        else:
            raw_omega2 = (delta_sum - d_min) / (d_max - d_min)
            omega2_formula = (
                f"Ω2 = clamp((Σδ - D_min) / (D_max - D_min), 0, 1)\n"
                f"   = clamp(({delta_sum:g} - {d_min:g}) / ({d_max:g} - {d_min:g}), 0, 1)\n"
                f"   = {evaluation.omega2:.6f} (raw={raw_omega2:.6f})"
            )
        omega2_lines = [
            f"m = N - 1 = {evaluation.N} - 1 = {gap_count}",
            f"all adjacent score gaps = {number_list(adjacent_gaps)}",
            f"D_min gaps = {number_list(sorted_gaps[:gap_count])} → D_min = {d_min:g}",
            f"D_max gaps = {number_list(sorted_gaps[::-1][:gap_count])} → D_max = {d_max:g}",
            f"selected δ = {number_list(deltas)} → Σδ = {delta_sum:g}",
            omega2_formula,
        ]
    else:
        omega2_lines = [
            f"N = {evaluation.N} < 3",
            "Ω2 = 1 by definition for fewer than 3 clusters",
        ]
    yield log.event(
        f"{RULE_METHOD_NAME} · Ω2 ระยะห่างระหว่างกลุ่ม",
        "\n".join(omega2_lines),
        "formula",
    )

    if evaluation.N >= 2:
        omega3_lines = [
            f"PVI = {number_list(pvis)}",
            f"σ = sample_std(PVI, ddof=1) = {evaluation.sigma:.6f}",
            f"Ω3 = 1 / (1 + σ) = 1 / (1 + {evaluation.sigma:.6f}) = {evaluation.omega3:.6f}",
        ]
    else:
        omega3_lines = ["N < 2 → σ = 0 and Ω3 = 1"]
    yield log.event(
        f"{RULE_METHOD_NAME} · Ω3 ความสม่ำเสมอของ PVI",
        "\n".join(omega3_lines),
        "formula",
    )

    yield log.event(
        f"{RULE_METHOD_NAME} · Ω′ ผลลัพธ์สุดท้าย",
        (
            "Ω′ = Ω1 × Ω2 × Ω3\n"
            f"   = {evaluation.omega1:.6f} × {evaluation.omega2:.6f} × {evaluation.omega3:.6f}\n"
            f"   = {evaluation.omega_prime:.6f}"
        ),
        "formula",
        anchor=True,
    )


def per_n_text(rule: Any, num_labels: int) -> str:
    """How DP-CPD chose N: the best Ω′ of every N, and how a tie was settled."""
    per_n_lines = [
        (
            f"N = {row['N']}: θ = {num_labels - row['N']}, "
            + (
                f"Ω′ สูงสุด = {row['omega_prime']:.6f}"
                if row["allowed"]
                else (
                    "ไม่มีการแบ่งที่ผ่าน θ ≤ Θ"
                    if row["N"] <= rule.n_distinct
                    else f"เกินจำนวนคะแนนที่ไม่ซ้ำ (n′ = {rule.n_distinct})"
                )
            )
        )
        for row in rule.per_n
    ]
    tie_text = {
        "unique": "มีการแบ่งเดียวที่ได้ค่าสูงสุด",
        "withinss": "เสมอกันหลายแบบ ตัดสินด้วย withinss ต่ำสุด",
        "cut_position": "เสมอกันหลายแบบ ตัดสินด้วยจุดตัดที่อยู่ต่ำกว่า",
    }.get(rule.decided_by, rule.decided_by)
    return "\n".join([
        *per_n_lines,
        f"เลือก N = {rule.N} (Ω′ สูงสุดในบรรดา N ที่ผ่าน θ ≤ Θ); {tie_text} "
        f"(การแบ่งที่เสมอ = {rule.n_tied})",
    ])


def steps_text(step_rows: list[dict[str, Any]], n_distinct: int, elapsed_ms: float) -> str:
    """The partition of every N that the step-by-step figure draws, one line each."""
    step_lines = []
    for row in step_rows:
        if not row["possible"]:
            step_lines.append(
                f"N = {row['N']}: เกินจำนวนค่าที่ไม่ซ้ำ (n′ = {n_distinct})"
            )
        else:
            relation = "≤" if row["allowed"] else ">"
            step_lines.append(
                f"N = {row['N']}: cuts={tuple(row['cuts'])}, "
                f"θ = {row['theta']} {relation} Θ = {row['Theta']}, "
                f"Ω′ = {row['omega_prime']:.4f}"
                + ("" if row["allowed"] else " (สูงสุดเมื่อไม่ใช้กติกา → ไม่ผ่าน)")
            )
    return "\n".join([
        "การแบ่งที่ภาพขั้นตอนในหน้าผลลัพธ์วาด: N ที่ผ่าน θ ≤ Θ ใช้การแบ่งที่ Ω′ สูงสุดในบรรดา"
        "การแบ่งที่ผ่าน; N ที่ไม่ผ่านใช้การแบ่งที่ Ω′ สูงสุดเมื่อไม่ใช้กติกา (ซึ่งไม่ผ่าน)",
        *step_lines,
        f"ใช้เวลา {elapsed_ms:,.1f} ms",
    ])


def ties_text(gradings: list[dict[str, Any]], tied: dict[str, Any] | None) -> str:
    """The gradings with the same best Ω′, as far as the log lists them."""
    if tied is None:
        return "Ω′ = 0: ทุกการแบ่งที่ผ่าน θ ≤ Θ ได้ Ω′ = 0 เท่ากันหมด จึงไม่แสดงรายการ"
    count_text = (
        f"{tied['n_gradings']:,} แบบ" if tied["complete"]
        else f"มากกว่า {MAX_TIED_SHOWN:,} แบบ (แสดง {MAX_TIED_SHOWN:,} แบบแรก)"
    )
    option_lines = [
        f"#{grading['option']}{' (แบบที่เลือกใช้)' if grading['chosen'] else ''}: "
        f"N = {grading['N']}, cuts={tuple(grading['cuts'])}, "
        f"เว้น {', '.join(grading['skipped_labels']) or 'ไม่มี'}, Ω3 = {grading['omega3']:.4f}"
        for grading in gradings[:MAX_TIED_LOGGED]
    ]
    if len(gradings) > MAX_TIED_LOGGED:
        option_lines.append(f"… อีก {len(gradings) - MAX_TIED_LOGGED:,} แบบ ดูในหน้าผลลัพธ์")
    return "\n".join([
        f"การแบ่งที่ได้ Ω′ เท่ากับค่าสูงสุด: {tied['n_partitions']:,} แบบ; "
        f"รวมตำแหน่งที่เว้นเกรดได้: {count_text}",
        "ทุกแบบมี Ω′ เท่ากัน ต่างกันที่จุดตัด หรือช่องว่างที่ใช้เว้นเกรด",
        *option_lines,
    ])


class ExhaustiveCheck:
    """The brute-force check of DP-CPD's Ω′.

    Not a second method: it searches the same space as DP-CPD by brute force
    and only says whether DP-CPD's Ω′ is confirmed. It runs on its own when it
    is cheap, after an explicit opt-in when it is affordable, and never past that.
    """

    def __init__(self, budget: dict[str, Any], force: bool) -> None:
        self.budget = budget
        self.wanted = budget["mode"] == "auto" or (budget["mode"] == "confirm" and force)
        self.completed = False
        self.cancelled = False
        # exhaustive.best_allowed's answer: N, cuts, Ω′ exactly as (a, v), ….
        self.result: dict[str, Any] | None = None
        self.matches: bool | None = None
        self.elapsed_ms = 0.0

    async def run(
        self,
        log: "EventLog",
        values_desc: np.ndarray,
        num_labels: int,
        upper_bound: float,
        lower_bound: float,
        dp_evaluation: Any,
    ) -> AsyncIterator[dict[str, Any]]:
        """Run the check when it is wanted, yielding its log entries.

        The check is `exhaustive.best_allowed`, written apart from the package
        and compared with it exactly, on the same integer grid.

        Iterate it inside `contextlib.aclosing`: a client that goes away closes
        the stream at a yield, and only closing this generator too stops the
        worker thread.
        """
        budget = self.budget
        candidate_count = budget["candidate_count"]
        candidate_text = f"{candidate_count:,} การแบ่ง = {budget['candidate_formula']}"
        if not self.wanted:
            reason = (
                "เกินเพดานที่ระบบยอมให้รัน"
                if budget["mode"] == "refused"
                else "ผู้ใช้ไม่ได้เลือกให้ตรวจซ้ำ"
            )
            yield log.event(
                "ไม่ได้ตรวจซ้ำด้วย Exhaustive",
                f"{candidate_text} ≈ {budget['estimated_text']} — {reason}",
            )
            return

        yield log.event(
            "ตรวจซ้ำด้วย Exhaustive",
            (
                f"ไล่ทุกการแบ่งที่ DP-CPD พิจารณา {candidate_text}\n"
                "คะแนนที่เท่ากันอยู่กลุ่มเดียวกัน · นับเฉพาะการแบ่งที่ θ ≤ Θ · "
                f"ประมาณการเวลา {budget['estimated_text']}"
            ),
            "running",
        )
        algorithm_started = time.perf_counter()

        # The search runs in a worker thread that asyncio cannot cancel, so
        # give it a flag it checks itself. Without this a disconnected
        # client leaves a CPU-bound thread grinding for nobody.
        cancel_flag = threading.Event()
        progress = {"examined": 0}

        def monitor(examined: int) -> bool:
            progress["examined"] = examined
            return not cancel_flag.is_set()

        search_task = asyncio.create_task(
            asyncio.to_thread(
                exhaustive.best_allowed,
                values_desc.tolist(),
                num_labels,
                upper_bound,
                lower_bound,
                dp_evaluation.decimals,
                monitor=monitor,
            )
        )

        # When the client goes away Starlette cancels this generator, which
        # surfaces here as CancelledError/GeneratorExit at the next await or
        # yield. That is the only reliable disconnect signal during a
        # StreamingResponse — request.is_disconnected() competes for the same
        # receive channel Starlette's own listener already owns. Whatever
        # ends this block, the flag gets set so the worker thread stops
        # instead of grinding on for a client that no longer exists.
        try:
            while True:
                finished, _ = await asyncio.wait({search_task}, timeout=HEARTBEAT_SECONDS)
                if finished:
                    break
                examined = progress["examined"]
                search_elapsed = time.perf_counter() - algorithm_started
                observed_rate = examined / search_elapsed if examined and search_elapsed else 0
                remaining_text = (
                    format_duration((candidate_count - examined) / observed_rate)
                    if observed_rate
                    else "กำลังประเมิน"
                )
                yield log.event(
                    "Exhaustive กำลังตรวจ",
                    (
                        f"ตรวจแล้ว {examined:,} / {candidate_count:,} การแบ่ง "
                        f"({examined / candidate_count * 100:.1f}%) · "
                        f"เหลืออีก {remaining_text}"
                    ),
                    "running",
                )
            self.result = await search_task
            self.completed = True
        except exhaustive.SearchCancelled:
            self.cancelled = True
        finally:
            self.elapsed_ms = (time.perf_counter() - algorithm_started) * 1000
            if not search_task.done():
                cancel_flag.set()
                # Nobody will await this task now; consume its result so the
                # loop does not report a never-retrieved exception.
                search_task.add_done_callback(
                    lambda task: task.cancelled() or task.exception()
                )
                print(
                    f"[CPD] run abandoned; exhaustive check aborted after "
                    f"{progress['examined']:,} candidates",
                    flush=True,
                )

        if self.cancelled:
            yield log.event(
                "Exhaustive ถูกยกเลิก",
                f"หยุดหลังตรวจไปบางส่วนใน {self.elapsed_ms:,.1f} ms",
                "warning",
            )

        if self.completed:
            found = self.result
            if found is None:
                self.matches = False
                check_detail = "Exhaustive ไม่พบการแบ่งที่ผ่าน θ ≤ Θ เลย แต่ DP-CPD พบ — ผลไม่สอดคล้องกัน"
            else:
                # Exact: equal Ω′ compare equal, whatever rounding would say.
                self.matches = exhaustive.cmp_exact(
                    found["a"], found["v"], dp_evaluation.exact_a, dp_evaluation.exact_v,
                ) == 0
                same_cuts = found["cuts"] == tuple(dp_evaluation.cuts)
                if self.matches:
                    check_detail = (
                        f"Ω′ ตรงกับ DP-CPD ({found['omega']:.6f}) "
                        + (
                            "และได้การแบ่งเดียวกัน"
                            if same_cuts
                            else f"แต่เป็นการแบ่งอื่นที่ Ω′ เท่ากัน: N = {found['N']}, "
                            f"cuts={found['cuts']}"
                        )
                    )
                else:
                    difference = found["omega"] - dp_evaluation.omega_prime
                    check_detail = (
                        f"Ω′ ไม่ตรงกัน: Exhaustive = {found['omega']:.6f} "
                        f"(N = {found['N']}, cuts={found['cuts']}), "
                        f"DP-CPD = {dp_evaluation.omega_prime:.6f}, ต่างกัน {difference:+.2e}"
                    )
            check_detail += (
                f"\nตรวจ {candidate_count:,} การแบ่งใน {self.elapsed_ms:,.1f} ms"
            )
            yield log.event(
                "ผลการตรวจซ้ำด้วย Exhaustive",
                check_detail,
                "success" if self.matches else "warning",
            )

    def payload(self) -> dict[str, Any]:
        """The check as the result page shows it."""
        return {
            "ran": self.completed,
            "cancelled": self.cancelled,
            "matches": self.matches,
            "omega_prime": (
                round(self.result["omega"], 4) if self.result else None
            ),
            "candidate_count": self.budget["candidate_count"],
            "candidate_formula": self.budget["candidate_formula"],
            "estimated_text": self.budget["estimated_text"],
            "elapsed_ms": round(self.elapsed_ms, 1),
            "mode": self.budget["mode"],
        }


async def calculation_events(
    contents: bytes,
    filename: str,
    labels: str,
    force_exhaustive: bool = False,
) -> AsyncIterator[dict[str, Any]]:
    """Run CPD and emit structured events for the live execution drawer."""
    log = EventLog()

    try:
        yield log.event(
            "รับคำขอคำนวณ",
            f"ไฟล์ {filename} ขนาด {len(contents):,} bytes ถูกอัปโหลดเข้าสู่ระบบ",
        )

        df, file_type = await read_table(contents, filename)

        yield log.event(
            "อ่านไฟล์สำเร็จ",
            f"ตรวจพบไฟล์ {file_type}: {len(df):,} แถว, {len(df.columns):,} คอลัมน์",
            "success",
        )

        score_column, column_strategy = select_score_column(df)
        yield log.event(
            "เลือกคอลัมน์คะแนน",
            f"ใช้คอลัมน์ “{score_column}” ({column_strategy})",
        )

        values_desc, removed_count = extract_scores(df, score_column)
        cleanup_detail = (
            f"คงเหลือ {len(values_desc):,} คะแนน ช่วง {values_desc[-1]:g}–{values_desc[0]:g}"
        )
        if removed_count:
            cleanup_detail += f"; ตัดค่าที่ว่าง/ไม่ใช่ตัวเลขออก {removed_count:,} รายการ"
        yield log.event("ตรวจสอบและเรียงคะแนน", cleanup_detail, "success")

        grade_symbols = parse_labels(labels)
        num_labels = len(grade_symbols)
        checked = check_gradable(values_desc, grade_symbols)

        upper_bound, lower_bound = UPPER_BOUND, LOWER_BOUND
        yield log.event(
            "กำหนดค่าการแบ่งกลุ่ม",
            (
                f"labels=[{', '.join(grade_symbols)}], |L|={num_labels}, "
                f"ขอบเขตคะแนน L={lower_bound:g}, U={upper_bound:g}\n"
                "DP-CPD เลือกจำนวนกลุ่ม N ≤ |L| เอง และเว้นเกรดได้เฉพาะเมื่อ θ ≤ Θ"
            ),
        )

        budget = exhaustive_budget(checked)
        run_warnings = data_warnings(len(values_desc), checked, removed_count)
        for warning in run_warnings:
            yield log.event(
                "ข้อควรระวังของชุดข้อมูลนี้",
                warning["text"],
                warning["level"],
            )

        # DP-CPD decides the grades: the best Ω′ over every N that passes
        # θ ≤ Θ, with skipped grades placed at qualifying gaps.
        yield log.event(
            "เริ่ม DP-CPD",
            (
                "ลองทุกจำนวนกลุ่ม N = 1 … min(|L|, n′) (n′ = จำนวนคะแนนที่ไม่ซ้ำ) "
                "หาการแบ่งที่ Ω′ สูงสุดในบรรดาการแบ่งที่ θ ≤ Θ: เกรดจะถูกเว้นได้ก็ต่อเมื่อ"
                "มีช่องว่างที่กว้างอย่างน้อยเท่ากลุ่มที่กว้างที่สุดรองรับ\n"
                "dynamic programming ไม่ไล่ทุกการแบ่ง: การแบ่งที่ state (ρ, D, c) เดียวกัน "
                "มี Ω1, Ω2 เท่ากัน จึงเก็บไว้เฉพาะตัวที่ Sp2 น้อยที่สุด (Ω3 สูงสุด)\n"
                "คะแนนที่เท่ากันอยู่กลุ่มเดียวกันเสมอ"
            ),
            "running",
        )
        # check_gradable ran the package's own checks, so grade() neither
        # raises nor answers "cannot_grade" here.
        algorithm_started = time.perf_counter()
        # best_without_rule: the step-by-step figure draws, for each N that
        # fails θ ≤ Θ, its best partition without the rule; the same search
        # finds it.
        rule_result = await asyncio.to_thread(
            omega_grade, values_desc.tolist(), grade_symbols, upper_bound, lower_bound,
            list_ties=True, best_without_rule=True,
        )
        rule_elapsed_ms = (time.perf_counter() - algorithm_started) * 1000

        evaluation = rule_result.evaluation
        cluster_bounds, grade_rows, placement_lines = rule_partition(
            values_desc, rule_result, num_labels, upper_bound, lower_bound,
        )
        skipped_labels = list(rule_result.skipped_labels)
        yield log.event(
            "DP-CPD เสร็จสิ้น",
            (
                f"N = {evaluation.N} กลุ่ม, เกรดที่เว้น: {', '.join(skipped_labels) or 'ไม่มี'}, "
                f"Ω′={evaluation.omega_prime:.4f}, ใช้เวลา {rule_elapsed_ms:,.1f} ms"
            ),
            "success",
        )
        yield log.event(
            "DP-CPD · เลือกจำนวนกลุ่ม",
            per_n_text(rule_result, num_labels),
            "formula",
        )
        # The figure of the results page: every N's partition, so each box
        # it draws can be traced back to a line here.
        steps_started = time.perf_counter()
        step_rows = await asyncio.to_thread(
            step_partitions,
            values_desc, rule_result, num_labels, upper_bound, lower_bound,
        )
        steps_elapsed_ms = (time.perf_counter() - steps_started) * 1000
        yield log.event(
            "DP-CPD · การแบ่งของแต่ละ N (ภาพขั้นตอน)",
            steps_text(step_rows, rule_result.n_distinct, steps_elapsed_ms),
            "formula",
        )
        yield log.event(
            "DP-CPD · วางตัวอักษรเกรด",
            "\n".join(placement_lines),
            "formula",
        )
        for trace_event in omega_trace_events(
            log, evaluation, cluster_bounds, values_desc, num_labels,
        ):
            yield trace_event

        # Ω′ ties: other partitions, and other gaps for the skipped grades,
        # reach the same Ω′. DP-CPD's tie order picks one; the rest are shown.
        gradings, tied = await asyncio.to_thread(
            gradings_payload, rule_result, values_desc, upper_bound, lower_bound,
        )
        yield log.event("DP-CPD · ทางเลือกที่ Ω′ เท่ากัน", ties_text(gradings, tied), "formula")

        # Not a second method: the brute-force check of DP-CPD's Ω′.
        check = ExhaustiveCheck(budget, force_exhaustive)
        check_events = check.run(log, values_desc, num_labels, upper_bound, lower_bound, evaluation)
        async with aclosing(check_events):
            async for event in check_events:
                yield event
        if check.matches is False:
            run_warnings.append({
                "level": "warning",
                "text": "Exhaustive ให้ผลไม่ตรงกับ DP-CPD ดูรายละเอียดใน execution log",
            })

        labeled_records = [
            {"score": float(score), "label": grade}
            for score, grade in zip(values_desc.tolist(), rule_result.score_labels)
        ]
        cluster_summary = ", ".join(
            f"{row['grade']}={row['amount']} คน ({row['min']:g}–{row['max']:g})"
            for row in grade_rows if not row["skipped"]
        )
        if skipped_labels:
            cluster_summary += f"; เกรดที่เว้น: {', '.join(skipped_labels)}"
        yield log.event("กำหนด label ให้แต่ละกลุ่ม", cluster_summary, "success")

        total_elapsed_ms = log.elapsed_ms()
        # What the package says of the result; what it said of the input
        # before the run is in run_warnings already.
        run_warnings += package_warnings(
            [code for code in rule_result.warnings if code not in checked.warnings],
            checked,
            evaluation.N,
        )

        response_data = {
            "omega_prime": round(float(evaluation.omega_prime), 4),
            # The gradings the page can show, DP-CPD's first: every one with
            # the same best Ω′, or only DP-CPD's when that Ω′ is 0. Each has
            # one row per grade in label order; a skipped grade carries the gap
            # it was placed at instead of a score range.
            "gradings": gradings,
            # How many gradings tie on the best Ω′; None when Ω′ = 0.
            "tied": tied,
            "label_rule": "omega_ckmeans",
            # Scores in descending order, the order cuts index into, with the
            # grade DP-CPD gives each.
            "labeled_records": labeled_records,
            "n": len(values_desc),
            "method_name": RULE_METHOD_NAME,
            "warnings": run_warnings,
            # Run context: what produced these numbers, so the results screen
            # and the exported file can both answer "which run was this?".
            "source_filename": filename,
            "score_column": str(score_column),
            "column_strategy": column_strategy,
            "labels": ", ".join(grade_symbols),
            "label_budget": num_labels,
            "removed_rows": int(removed_count),
            "elapsed_ms": round(total_elapsed_ms, 1),
            # The step-by-step figure: steps 1–3 prepare the scores, step 4
            # tries every N, step 5 gives the letters.
            "steps": {
                "decimals": int(rule_result.evaluation.decimals),
                "n_distinct": int(rule_result.n_distinct),
                "max_labels": int(rule_result.max_labels_supported),
                "upper_bound": upper_bound,
                "lower_bound": lower_bound,
                "per_n": step_rows,
            },
            # The brute-force check of DP-CPD's Ω′, not a competing method.
            "exhaustive": check.payload(),
        }

        yield log.event(
            "การคำนวณเสร็จสมบูรณ์",
            f"เตรียมผลลัพธ์ {len(labeled_records):,} รายการใน {total_elapsed_ms:,.1f} ms",
            "complete",
        )
        yield {"type": "result", "data": response_data}
    except CalculationFlowError as exc:
        print(f"[CPD error] {exc.detail}", flush=True)
        yield log.error(exc.status_code, exc.detail)
    except Exception as exc:
        print(traceback.format_exc(), flush=True)
        yield log.error(500, str(exc))


@app.post("/api/preflight")
async def preflight(
    file: UploadFile = File(...),
    labels: str = Form(...),
):
    """Quote the cost and the caveats of a run before anyone commits to it."""
    contents = await file.read()
    filename = file.filename or "uploaded-file"
    try:
        df, file_type = await read_table(contents, filename)
        score_column, column_strategy = select_score_column(df)
        values_desc, removed_count = extract_scores(df, score_column)
        grade_symbols = parse_labels(labels)
        checked = check_gradable(values_desc, grade_symbols)
    except CalculationFlowError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    num_labels = len(grade_symbols)
    return {
        "ok": True,
        "file_type": file_type,
        "source_filename": filename,
        "rows": int(len(df)),
        "n": int(len(values_desc)),
        "removed_rows": int(removed_count),
        "score_column": str(score_column),
        "column_strategy": column_strategy,
        "score_min": float(values_desc[-1]),
        "score_max": float(values_desc[0]),
        "labels": grade_symbols,
        "label_budget": num_labels,
        "exhaustive": exhaustive_budget(checked),
        "warnings": data_warnings(len(values_desc), checked, removed_count),
    }


@app.post("/api/calculate")
async def calculate_cpd(
    file: UploadFile = File(...),
    labels: str = Form(...),
    force_exhaustive: bool = Form(False),
):
    """Compatibility endpoint that returns the final calculation as JSON."""
    contents = await file.read()
    filename = file.filename or "uploaded-file"
    async for event in calculation_events(contents, filename, labels, force_exhaustive):
        if event["type"] == "result":
            return event["data"]
        if event["type"] == "error":
            raise HTTPException(
                status_code=event.get("status_code", 500),
                detail=event["message"],
            )
    raise HTTPException(status_code=500, detail="Calculation ended without a result.")


@app.post("/api/calculate/stream")
async def calculate_cpd_stream(
    file: UploadFile = File(...),
    labels: str = Form(...),
    force_exhaustive: bool = Form(False),
):
    """Stream calculation logs and the final result as newline-delimited JSON."""
    contents = await file.read()
    filename = file.filename or "uploaded-file"

    async def stream() -> AsyncIterator[str]:
        async for event in calculation_events(contents, filename, labels, force_exhaustive):
            yield json.dumps(event, ensure_ascii=False) + "\n"

    return StreamingResponse(
        stream(),
        media_type="application/x-ndjson",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
        },
    )


# ---------------------------------------------------------------------------
# Export — the run has to leave the screen as a file
# ---------------------------------------------------------------------------

class ExportCluster(BaseModel):
    grade: str
    min: float
    max: float
    amount: int


class ExportRecord(BaseModel):
    score: float
    label: str


class ExportTieRow(BaseModel):
    grade: str
    skipped: bool
    min: float | None = None
    max: float | None = None
    amount: int = 0


class ExportTie(BaseModel):
    option: int
    chosen: bool
    N: int
    omega_prime: float
    omega3: float
    rows: list[ExportTieRow] = Field(default_factory=list)


class ExportManifest(BaseModel):
    source_filename: str = ""
    score_column: str = ""
    column_strategy: str = ""
    labels: str = ""
    label_budget: int = 0
    n: int = 0
    removed_rows: int = 0
    cluster_count: int = 0
    skipped_labels: list[str] = Field(default_factory=list)
    label_rule: str = ""
    method_name: str = ""
    omega_prime: float = 0.0
    omega1: float = 0.0
    omega2: float = 0.0
    omega3: float = 0.0
    sigma: float = 0.0
    cuts: list[int] = Field(default_factory=list)
    elapsed_ms: float = 0.0
    exhaustive_ran: bool = False
    exhaustive_candidates: int = 0
    exhaustive_matches: bool | None = None
    exhaustive_omega_prime: float | None = None
    # Which of the gradings with the same best Ω′ this file holds (1 = DP-CPD's
    # tie order), and how many there are.
    tie_option: int = 1
    tie_options: int = 1
    warnings: list[str] = Field(default_factory=list)


class ExportRequest(BaseModel):
    format: Literal["csv", "xlsx"]
    manifest: ExportManifest
    clusters: list[ExportCluster] = Field(default_factory=list)
    records: list[ExportRecord] = Field(default_factory=list)
    ties: list[ExportTie] = Field(default_factory=list)


# A leading =, +, -, or @ turns a spreadsheet cell into a formula. Grade symbols
# are free text, so neutralise them on the way out.
_FORMULA_TRIGGERS = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value: Any) -> Any:
    if isinstance(value, str) and value.startswith(_FORMULA_TRIGGERS):
        return "'" + value
    return value


def export_filename(source: str, extension: str, stamp: str) -> str:
    stem = re.sub(r"\.(csv|xlsx|xls)$", "", source, flags=re.IGNORECASE) or "cpd"
    return f"{stem}-cpd-{stamp}.{extension}"


def content_disposition(filename: str) -> str:
    """ASCII fallback plus RFC 5987 name, so Thai filenames survive intact."""
    ascii_name = re.sub(r"[^A-Za-z0-9._-]+", "-", filename).strip("-._") or "cpd-result"
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}"


def export_frames(payload: ExportRequest, stamp: str) -> dict[str, pd.DataFrame]:
    """One builder for both formats, so CSV and XLSX can never disagree."""
    manifest = payload.manifest
    manifest_rows: list[tuple[str, Any]] = [
        ("generated_at", stamp),
        ("source_filename", manifest.source_filename),
        ("score_column", manifest.score_column),
        ("column_strategy", manifest.column_strategy),
        ("labels", manifest.labels),
        ("label_budget_|L|", manifest.label_budget),
        ("n", manifest.n),
        ("removed_rows", manifest.removed_rows),
        ("clusters_N", manifest.cluster_count),
        ("skipped_labels", ", ".join(manifest.skipped_labels)),
        ("label_rule", manifest.label_rule),
        ("grading_method", manifest.method_name),
        ("omega_prime", manifest.omega_prime),
        ("omega1", manifest.omega1),
        ("omega2", manifest.omega2),
        ("omega3", manifest.omega3),
        ("sigma_ddof1", manifest.sigma),
        ("cuts", ", ".join(str(cut) for cut in manifest.cuts)),
        ("elapsed_ms", manifest.elapsed_ms),
        ("exhaustive_ran", manifest.exhaustive_ran),
        ("exhaustive_candidates", manifest.exhaustive_candidates),
        ("exhaustive_omega_prime", manifest.exhaustive_omega_prime),
        ("exhaustive_matches_dp_cpd", manifest.exhaustive_matches),
        ("tie_option", manifest.tie_option),
        ("tie_options", manifest.tie_options),
    ]
    for index, warning in enumerate(manifest.warnings, start=1):
        manifest_rows.append((f"warning_{index}", warning))

    frames = {
        "Manifest": pd.DataFrame(
            [{"field": key, "value": safe_cell(value)} for key, value in manifest_rows]
        ),
        "Summary": pd.DataFrame(
            [
                {
                    "grade": safe_cell(cluster.grade),
                    "min": cluster.min,
                    "max": cluster.max,
                    "amount": cluster.amount,
                }
                for cluster in payload.clusters
            ]
        ),
        "Records": pd.DataFrame(
            [
                {"rank": index, "score": record.score, "grade": safe_cell(record.label)}
                for index, record in enumerate(payload.records, start=1)
            ]
        ),
    }
    if len(payload.ties) > 1:
        # One row per grading with the same best Ω′, one column per grade.
        frames["Ties"] = pd.DataFrame([
            {
                "option": tie.option,
                "used": tie.chosen,
                "N": tie.N,
                "omega_prime": tie.omega_prime,
                "omega3": tie.omega3,
                **{
                    safe_cell(row.grade): (
                        "skipped" if row.skipped
                        else f"{row.min:g}–{row.max:g} ({row.amount})"
                    )
                    for row in tie.rows
                },
            }
            for tie in payload.ties
        ])
    return frames


@app.post("/api/export")
def export_result(payload: ExportRequest):
    """Return the run as a file: manifest, per-grade summary, per-record grades."""
    if not payload.records and not payload.clusters:
        raise HTTPException(
            status_code=400,
            detail=bilingual(
                "ไม่มีผลลัพธ์ให้ส่งออก กรุณาคำนวณก่อน",
                "Nothing to export: run a calculation first.",
            ),
        )

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%SZ")
    frames = export_frames(payload, stamp)
    source = payload.manifest.source_filename or "cpd"

    if payload.format == "csv":
        buffer = io.StringIO()
        for title, frame in frames.items():
            buffer.write(f"# {title}\n")
            frame.to_csv(buffer, index=False)
            buffer.write("\n")
        # BOM so Excel opens the Thai grade symbols as UTF-8 rather than mojibake.
        body = ("﻿" + buffer.getvalue()).encode("utf-8")
        media_type = "text/csv; charset=utf-8"
        filename = export_filename(source, "csv", stamp)
    else:
        buffer_bytes = io.BytesIO()
        with pd.ExcelWriter(buffer_bytes, engine="openpyxl") as writer:
            for title, frame in frames.items():
                frame.to_excel(writer, sheet_name=title, index=False)
        body = buffer_bytes.getvalue()
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        filename = export_filename(source, "xlsx", stamp)

    print(f"[CPD export] {filename} ({len(body):,} bytes)", flush=True)
    return Response(
        content=body,
        media_type=media_type,
        headers={"Content-Disposition": content_disposition(filename)},
    )


if __name__ == "__main__":
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
