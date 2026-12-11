/** Shapes of what the CPD service sends and receives, and of one grading on the page. */
import type { StepsGradeRow, StepsInfo } from './steps'

export type LogLevel = 'info' | 'running' | 'success' | 'warning' | 'formula' | 'complete' | 'error'
export type RunStatus = 'idle' | 'running' | 'complete' | 'error'

export interface CalculationLogEvent {
  type: 'log'
  step: number
  level: LogLevel
  title: string
  detail: string
  elapsed_ms: number
  /** The one entry the results page's link to the log scrolls to. */
  anchor?: boolean
}

export interface CalculationErrorEvent {
  type: 'error'
  status_code: number
  message: string
  elapsed_ms: number
}

export interface ClusterResult {
  grade: string
  min: number
  max: number
  amount: number
}

/** One row per grade in label order; a skipped grade carries its gap instead. */
export type GradeRow = StepsGradeRow

/** One grading the page can show: the one used, or one with the same Ω′. */
export interface Grading {
  /** 1-based; 1 is DP-CPD's tie order. */
  option: number
  /** The grading DP-CPD's tie order picks, which grades the scores. */
  chosen: boolean
  N: number
  omega_prime: number
  omega1: number
  omega2: number
  omega3: number
  sigma: number
  cuts: number[]
  skipped_labels: string[]
  rows: GradeRow[]
}

/** What the result tables, the factors and the export show: one grading. */
export interface GradingView {
  /** 1-based; 1 is DP-CPD's tie order. */
  option: number
  count: number
  omega1: number
  omega2: number
  omega3: number
  sigma: number
  N: number
  cuts: number[]
  skipped: string[]
  rows: GradeRow[]
  clusters: ClusterResult[]
  records: LabeledRecord[]
}

/** How many gradings reach the best Ω′. */
export interface TieSummary {
  n_partitions: number
  /** null when there are more than the page is sent. */
  n_gradings: number | null
  complete: boolean
}

export interface LabeledRecord {
  score: number
  label: string
}

export interface RunNotice {
  level: 'warning' | 'info'
  text: string
}

/** The brute-force check of DP-CPD's Ω′ — not a method of its own. */
export interface ExhaustiveInfo {
  ran: boolean
  cancelled: boolean
  /** null when the check did not run to the end. */
  matches: boolean | null
  omega_prime: number | null
  candidate_count: number
  candidate_formula: string
  estimated_text: string
  elapsed_ms: number
  mode: 'auto' | 'confirm' | 'refused'
}

export interface CalculationResult {
  omega_prime: number
  /**
   * DP-CPD's grading first, then every other one with the same Ω′ (only the
   * first when Ω′ = 0, where every allowed partition ties).
   */
  gradings: Grading[]
  /** null when Ω′ = 0. */
  tied: TieSummary | null
  label_rule: string
  /** Scores in descending order, the order cuts index into, graded by DP-CPD. */
  labeled_records: LabeledRecord[]
  n: number
  method_name: string
  warnings: RunNotice[]
  source_filename: string
  score_column: string
  column_strategy: string
  labels: string
  label_budget: number
  removed_rows: number
  elapsed_ms: number
  /** Each N's partition for the step-by-step figure. */
  steps: StepsInfo
  exhaustive: ExhaustiveInfo
}

export interface PreflightResponse {
  ok: true
  file_type: string
  source_filename: string
  rows: number
  n: number
  removed_rows: number
  score_column: string
  column_strategy: string
  score_min: number
  score_max: number
  labels: string[]
  label_budget: number
  exhaustive: {
    candidate_count: number
    candidate_formula: string
    estimated_seconds: number
    estimated_text: string
    mode: 'auto' | 'confirm' | 'refused'
    auto_limit: number
    confirm_limit: number
  }
  warnings: RunNotice[]
}

export interface CalculationResultEvent {
  type: 'result'
  data: CalculationResult
}

export type CalculationStreamEvent = CalculationLogEvent | CalculationErrorEvent | CalculationResultEvent
