export type LogLevel =
  | 'info'
  | 'running'
  | 'success'
  | 'warning'
  | 'formula'
  | 'complete'
  | 'error'

export type RunStatus = 'idle' | 'running' | 'complete' | 'error'

export interface CalculationLogEvent {
  type: 'log'
  step: number
  level: LogLevel
  title: string
  detail: string
  elapsed_ms: number
  trace?: string
  anchor?: boolean
}

export interface CalculationErrorEvent {
  type: 'error'
  status_code: number
  message: string
  elapsed_ms: number
}

export interface MethodScore {
  name: string
  trace: string
  rank: number
  omega_prime: number
  omega1: number
  omega2: number
  omega3: number
  sigma: number
  cluster_count: number
  cuts: number[]
  delta: number
  share: number | null
}

export interface ClusterResult {
  grade: string
  min: number
  max: number
  amount: number
}

export interface LabeledRecord {
  score: number
  label: string
}

export interface RunNotice {
  level: 'warning' | 'info'
  text: string
}

export interface ExhaustiveInfo {
  ran: boolean
  cancelled: boolean
  candidate_count: number
  candidate_formula: string
  mode: 'auto' | 'confirm' | 'refused'
}

export interface CalculationResult {
  omega_prime: number
  omega1: number
  omega2: number
  omega3: number
  sigma: number
  clusters: ClusterResult[]
  labeled_records: LabeledRecord[]
  n: number
  method_name: string
  method_scores: MethodScore[]
  warnings: RunNotice[]
  source_filename: string
  score_column: string
  column_strategy: string
  labels: string
  label_budget: number
  cluster_count: number
  cuts: number[]
  removed_rows: number
  elapsed_ms: number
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

export type CalculationStreamEvent =
  | CalculationLogEvent
  | CalculationErrorEvent
  | CalculationResultEvent
