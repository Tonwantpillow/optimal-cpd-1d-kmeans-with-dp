import './style.css'
import { createStepsFigure, type StepsInfo } from './steps'

type LogLevel = 'info' | 'running' | 'success' | 'warning' | 'formula' | 'complete' | 'error'
type RunStatus = 'idle' | 'running' | 'complete' | 'error'

interface CalculationLogEvent {
  type: 'log'
  step: number
  level: LogLevel
  title: string
  detail: string
  elapsed_ms: number
  /** Method that produced this entry, for jumping from a results row. */
  trace?: string
  /** The one entry per method a results row should scroll to. */
  anchor?: boolean
}

interface CalculationErrorEvent {
  type: 'error'
  status_code: number
  message: string
  elapsed_ms: number
}

interface ClusterResult {
  grade: string
  min: number
  max: number
  amount: number
}

/** One row per grade in label order; a skipped grade carries its gap instead. */
type GradeRow =
  | { grade: string; skipped: false; min: number; max: number; amount: number }
  | {
      grade: string
      skipped: true
      gap_high: number
      gap_low: number
      gap_name: string
      amount: 0
    }

/** One grading with the same best Ω′ as the one used. */
interface TiedGrading {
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
interface GradingView {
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

interface TiedGradings {
  n_partitions: number
  /** null when there are more than the page is sent. */
  n_gradings: number | null
  complete: boolean
  gradings: TiedGrading[]
}

interface LabeledRecord {
  score: number
  label: string
}

interface RunNotice {
  level: 'warning' | 'info'
  text: string
}

/** The brute-force check of DP-CPD's Ω′ — not a method of its own. */
interface ExhaustiveInfo {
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

interface CalculationResult {
  omega_prime: number
  omega1: number
  omega2: number
  omega3: number
  sigma: number
  clusters: ClusterResult[]
  grade_rows: GradeRow[]
  skipped_labels: string[]
  /** null when Ω′ = 0, where every allowed partition ties. */
  tied: TiedGradings | null
  label_rule: string
  labeled_records: LabeledRecord[]
  n: number
  method_name: string
  /** Log entries of DP-CPD carry this tag. */
  trace: string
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
  /** Each N's partition for the step-by-step figure; absent from an older server. */
  steps?: StepsInfo
  exhaustive: ExhaustiveInfo
}

interface PreflightResponse {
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

interface CalculationResultEvent {
  type: 'result'
  data: CalculationResult
}

type CalculationStreamEvent = CalculationLogEvent | CalculationErrorEvent | CalculationResultEvent

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

document.addEventListener('DOMContentLoaded', () => {
  const form = document.getElementById('cpdForm') as HTMLFormElement
  const fileInput = document.getElementById('fileUpload') as HTMLInputElement
  const fileDropArea = document.getElementById('fileDropArea') as HTMLElement
  const fileMsg = document.querySelector('.file-msg') as HTMLElement
  const submitBtn = document.getElementById('submitBtn') as HTMLButtonElement
  const btnText = document.querySelector('.btn-text') as HTMLElement
  const loader = document.querySelector('.loader') as HTMLElement
  const errorMsg = document.getElementById('errorMsg') as HTMLElement
  const inputSection = document.getElementById('inputSection') as HTMLElement
  const resultSection = document.getElementById('resultSection') as HTMLElement
  const resetBtn = document.getElementById('resetBtn') as HTMLButtonElement
  const labelsInput = document.getElementById('labelsInput') as HTMLInputElement
  const labelBudget = document.getElementById('labelBudget') as HTMLElement
  const labelsNote = document.getElementById('labelsNote') as HTMLElement
  const labelsError = document.getElementById('labelsError') as HTMLElement
  const errorText = document.getElementById('errorText') as HTMLElement
  const retryBtn = document.getElementById('retryBtn') as HTMLButtonElement
  const cancelBtn = document.getElementById('cancelBtn') as HTMLButtonElement
  const runSetup = document.getElementById('runSetup') as HTMLElement
  const fileAction = document.querySelector('.file-action') as HTMLElement

  const preflight = document.getElementById('preflight') as HTMLElement
  const preflightState = document.getElementById('preflightState') as HTMLElement
  const preflightFacts = document.getElementById('preflightFacts') as HTMLElement
  const preflightCost = document.getElementById('preflightCost') as HTMLElement
  const preflightConfirm = document.getElementById('preflightConfirm') as HTMLElement
  const forceExhaustive = document.getElementById('forceExhaustive') as HTMLInputElement
  const forceExhaustiveText = document.getElementById('forceExhaustiveText') as HTMLElement
  const preflightNotices = document.getElementById('preflightNotices') as HTMLUListElement

  const resultHeading = document.getElementById('resultHeading') as HTMLElement
  const runContext = document.getElementById('runContext') as HTMLElement
  const resultNotices = document.getElementById('resultNotices') as HTMLUListElement
  const scoreMeta = document.getElementById('scoreMeta') as HTMLElement
  const verifyNote = document.getElementById('verifyNote') as HTMLElement
  const traceLink = document.getElementById('traceLink') as HTMLButtonElement
  const tiePager = document.getElementById('tiePager') as HTMLElement
  const tiePagerNote = document.getElementById('tiePagerNote') as HTMLElement
  const tiePages = document.getElementById('tiePages') as HTMLOListElement
  const tiePrev = document.getElementById('tiePrev') as HTMLButtonElement
  const tieNext = document.getElementById('tieNext') as HTMLButtonElement
  const exportStatus = document.getElementById('exportStatus') as HTMLElement
  const exportXlsxBtn = document.getElementById('exportXlsxBtn') as HTMLButtonElement
  const exportCsvBtn = document.getElementById('exportCsvBtn') as HTMLButtonElement
  const copyBtn = document.getElementById('copyBtn') as HTMLButtonElement
  const stepsFigure = createStepsFigure(document.getElementById('stepsViz') as HTMLElement)

  const logPanel = document.getElementById('executionLogPanel') as HTMLElement
  const logPanelToggle = document.getElementById('logPanelToggle') as HTMLButtonElement
  const logPanelClose = document.getElementById('logPanelClose') as HTMLButtonElement
  const logClearButton = document.getElementById('logClearButton') as HTMLButtonElement
  const logPanelBody = document.getElementById('logPanelBody') as HTMLElement
  const logTimeline = document.getElementById('logTimeline') as HTMLOListElement
  const logRunStatus = document.getElementById('logRunStatus') as HTMLElement
  const logStatusText = document.getElementById('logStatusText') as HTMLElement
  const logCount = document.getElementById('logCount') as HTMLElement
  const logElapsed = document.getElementById('logElapsed') as HTMLElement

  let logEntryCount = 0
  let latestElapsedMs = 0
  let calculationRunning = false
  let runController: AbortController | null = null
  let cancelledByUser = false
  let preflightData: PreflightResponse | null = null
  let preflightToken = 0
  let latestResult: CalculationResult | null = null
  let currentView: GradingView | null = null

  const DEFAULT_FILE_ACTION = 'เลือกไฟล์'
  const DEFAULT_FILE_MSG = 'หรือลากไฟล์มาวางที่นี่'
  const ACCEPTED_EXTENSIONS = ['.csv', '.xlsx', '.xls']

  function syncSubmitAvailability() {
    submitBtn.disabled = calculationRunning || preflightData === null
  }

  syncSubmitAvailability()

  function iconMarkup(id: string) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
    svg.setAttribute('class', 'icon')
    svg.setAttribute('aria-hidden', 'true')
    const use = document.createElementNS('http://www.w3.org/2000/svg', 'use')
    use.setAttribute('href', `#${id}`)
    svg.appendChild(use)
    return svg
  }

  function renderNotices(target: HTMLUListElement, notices: RunNotice[]) {
    target.replaceChildren()
    target.classList.toggle('hidden', notices.length === 0)
    notices.forEach((notice) => {
      const item = document.createElement('li')
      item.className = 'notice'
      item.dataset.level = notice.level
      item.append(
        iconMarkup(notice.level === 'warning' ? 'i-alert' : 'i-info'),
      )
      const text = document.createElement('span')
      text.textContent = notice.text
      item.appendChild(text)
      target.appendChild(item)
    })
  }

  function renderFacts(target: HTMLElement, facts: [string, string][]) {
    target.replaceChildren()
    facts.forEach(([term, value]) => {
      const dt = document.createElement('dt')
      dt.textContent = term
      const dd = document.createElement('dd')
      dd.textContent = value
      target.append(dt, dd)
    })
  }

  // --- |L| validation -------------------------------------------------------
  // |L| is a fixed input, so the field has to be countable without ambiguity
  // before anything is sent. Duplicates and singletons are refused here and
  // again on the server.
  function readLabels() {
    const symbols = labelsInput.value
      .split(',')
      .map((symbol) => symbol.trim())
      .filter(Boolean)
    const seen = new Set<string>()
    const duplicates: string[] = []
    symbols.forEach((symbol) => {
      if (seen.has(symbol) && !duplicates.includes(symbol)) duplicates.push(symbol)
      seen.add(symbol)
    })

    let error = ''
    if (symbols.length === 0) {
      error = 'ยังไม่ได้ระบุระดับเกรด กรอกอย่างน้อย 2 ระดับ คั่นด้วยจุลภาค เช่น A, B, C'
    } else if (duplicates.length) {
      error = `ระดับเกรดซ้ำกัน: ${duplicates.join(', ')} — ลบตัวที่ซ้ำออก เพราะ |L| ต้องนับได้ชัดเจน`
    } else if (symbols.length < 2) {
      error = 'ต้องมีระดับเกรดอย่างน้อย 2 ระดับ ถ้าเหลือกลุ่มเดียว Ω′ จะเท่ากับ 1 เสมอ'
    }
    return { symbols, error }
  }

  function validateLabels() {
    const { symbols, error } = readLabels()
    labelBudget.textContent = String(symbols.length)
    labelsError.textContent = error
    labelsError.classList.toggle('hidden', !error)
    labelsInput.setAttribute('aria-invalid', String(Boolean(error)))
    labelsNote.textContent = symbols.length < 3
      ? 'N < 3 ทำให้ Ω2 = 1 โดยนิยาม — ค่า Ω′ จะสูงเกินจริง'
      : 'ใช้ได้ไม่เกิน |L| เกรด · เว้นได้เมื่อ θ ≤ Θ'
    labelsNote.dataset.tone = symbols.length < 3 ? 'warning' : 'muted'
    return !error
  }

  // --- Preflight ------------------------------------------------------------
  // Quote n and the chosen column before the user commits, and, in small
  // print, what the optional Exhaustive check of DP-CPD would cost.
  async function runPreflight() {
    const token = ++preflightToken
    const selectedFile = fileInput.files?.[0]
    const labelsValid = validateLabels()
    if (!selectedFile) {
      preflightData = null
      syncSubmitAvailability()
      preflight.classList.add('hidden')
      return
    }

    preflightData = null
    syncSubmitAvailability()
    preflight.classList.remove('hidden')
    preflight.dataset.state = 'loading'
    preflightState.textContent = 'กำลังอ่านไฟล์…'
    preflightCost.classList.add('hidden')
    preflightConfirm.classList.add('hidden')
    forceExhaustive.checked = false
    renderNotices(preflightNotices, [])
    renderFacts(preflightFacts, [])

    if (!labelsValid) {
      preflight.dataset.state = 'error'
      preflightState.textContent = 'แก้ระดับเกรดก่อน'
      return
    }

    const formData = new FormData()
    formData.append('file', selectedFile)
    formData.append('labels', labelsInput.value)

    try {
      const response = await fetch(`${API_BASE_URL}/api/preflight`, {
        method: 'POST',
        body: formData,
      })
      if (token !== preflightToken) return

      if (!response.ok) {
        const detail = await readErrorDetail(response)
        preflight.dataset.state = 'error'
        preflightState.textContent = 'ไฟล์นี้ยังคำนวณไม่ได้'
        renderNotices(preflightNotices, [{ level: 'warning', text: detail }])
        return
      }

      const data = await response.json() as PreflightResponse
      if (token !== preflightToken) return
      preflightData = data
      syncSubmitAvailability()
      preflight.dataset.state = 'ready'
      preflightState.textContent = 'พร้อมคำนวณ'

      renderFacts(preflightFacts, [
        ['ข้อมูล', `${data.n.toLocaleString()} คะแนน (จาก ${data.rows.toLocaleString()} แถว)`],
        ['คอลัมน์คะแนน', `${data.score_column} · ${data.column_strategy}`],
        ['ช่วงคะแนน', `${data.score_min} – ${data.score_max}`],
        ['label budget', `|L| = ${data.label_budget}`],
      ])

      const { candidate_count, estimated_text, mode } = data.exhaustive
      const count = `${candidate_count.toLocaleString()} การแบ่ง`
      if (mode === 'confirm') {
        preflightConfirm.classList.remove('hidden')
        forceExhaustiveText.textContent =
          `ตรวจซ้ำด้วย Exhaustive ด้วย (${count} ≈ ${estimated_text})`
      } else {
        preflightCost.classList.remove('hidden')
        preflightCost.textContent = mode === 'refused'
          ? `ข้อมูลใหญ่เกินกว่าจะตรวจซ้ำด้วย Exhaustive (${count})`
          : `ตรวจซ้ำด้วย Exhaustive อัตโนมัติ (${count} ≈ ${estimated_text})`
      }

      renderNotices(preflightNotices, data.warnings)
    } catch (error) {
      if (token !== preflightToken) return
      preflight.dataset.state = 'error'
      preflightState.textContent = 'ตรวจสอบไฟล์ไม่สำเร็จ'
      renderNotices(preflightNotices, [{
        level: 'warning',
        text: error instanceof Error
          ? `เชื่อมต่อ CPD service ไม่ได้: ${error.message}`
          : 'เชื่อมต่อ CPD service ไม่ได้',
      }])
    }
  }

  async function readErrorDetail(response: Response) {
    try {
      const body = await response.json() as { detail?: string }
      if (body.detail) return body.detail
    } catch {
      // Fall through to the status-code message below.
    }
    return `เซิร์ฟเวอร์ตอบกลับด้วย HTTP ${response.status}`
  }

  function setLogPanelOpen(open: boolean) {
    document.body.classList.toggle('log-panel-open', open)
    logPanel.setAttribute('aria-hidden', String(!open))
    logPanelToggle.setAttribute('aria-expanded', String(open))
  }

  function setRunStatus(status: RunStatus, text: string) {
    logRunStatus.dataset.status = status
    logStatusText.textContent = text
  }

  function formatElapsed(milliseconds: number) {
    if (milliseconds >= 1000) {
      return `${(milliseconds / 1000).toFixed(2)} s`
    }
    return `${milliseconds.toFixed(1)} ms`
  }

  function appendLog(entry: Omit<CalculationLogEvent, 'type'>) {
    logEntryCount += 1
    latestElapsedMs = Math.max(latestElapsedMs, entry.elapsed_ms)
    logPanelBody.classList.add('has-logs')
    logCount.textContent = String(logEntryCount)
    logElapsed.textContent = formatElapsed(latestElapsedMs)

    const item = document.createElement('li')
    item.className = 'log-entry'
    item.dataset.level = entry.level
    item.id = `log-step-${entry.step}`
    // Anchors for the results table's "ดูสูตร" links.
    if (entry.trace) item.dataset.trace = entry.trace
    if (entry.anchor) item.dataset.anchor = 'true'

    const marker = document.createElement('span')
    marker.className = 'log-step-marker'
    marker.setAttribute('aria-hidden', 'true')
    if (entry.level === 'complete' || entry.level === 'success') {
      marker.textContent = '✓'
    } else if (entry.level === 'error') {
      marker.textContent = '!'
    } else {
      marker.textContent = String(entry.step).padStart(2, '0')
    }

    const content = document.createElement('div')
    content.className = 'log-entry-content'

    const heading = document.createElement('div')
    heading.className = 'log-entry-heading'

    const title = document.createElement('span')
    title.className = 'log-entry-title'
    title.textContent = entry.title

    const time = document.createElement('span')
    time.className = 'log-entry-time'
    time.textContent = `+${formatElapsed(entry.elapsed_ms)}`

    const detail = document.createElement('p')
    detail.className = 'log-entry-detail'
    detail.textContent = entry.detail

    heading.append(title, time)
    content.append(heading, detail)
    item.append(marker, content)
    logTimeline.appendChild(item)

    requestAnimationFrame(() => {
      logPanelBody.scrollTo({ top: logPanelBody.scrollHeight, behavior: 'smooth' })
    })
  }

  function appendErrorLog(message: string, elapsedMs: number) {
    appendLog({
      step: logEntryCount + 1,
      level: 'error',
      title: 'การประมวลผลล้มเหลว',
      detail: message,
      elapsed_ms: elapsedMs,
    })
  }

  function clearExecutionLog(resetStatus = true) {
    logTimeline.replaceChildren()
    logEntryCount = 0
    latestElapsedMs = 0
    logCount.textContent = '0'
    logElapsed.textContent = '0.0 ms'
    logPanelBody.classList.remove('has-logs')
    if (resetStatus) {
      setRunStatus('idle', 'พร้อมเริ่มทำงาน')
    }
  }

  logPanelToggle.addEventListener('click', () =>
    setLogPanelOpen(!document.body.classList.contains('log-panel-open')),
  )
  logPanelClose.addEventListener('click', () => setLogPanelOpen(false))
  logClearButton.addEventListener('click', () => clearExecutionLog(!calculationRunning))
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && document.body.classList.contains('log-panel-open')) {
      setLogPanelOpen(false)
      logPanelToggle.focus({ preventScroll: true })
    }
  })

  const tabButtons = document.querySelectorAll<HTMLButtonElement>('.tab-btn')
  const tabContents = document.querySelectorAll<HTMLElement>('.tab-content')
  tabButtons.forEach((button) => {
    button.addEventListener('click', () => {
      const target = button.dataset.target
      tabButtons.forEach((tabButton) => tabButton.classList.remove('active'))
      tabContents.forEach((content) => content.classList.remove('active'))
      button.classList.add('active')
      if (target) {
        document.getElementById(target)?.classList.add('active')
      }
    })
  })

  fileInput.addEventListener('change', () => {
    const selectedFile = fileInput.files?.[0]
    fileDropArea.dataset.state = selectedFile ? 'selected' : 'empty'
    fileAction.textContent = selectedFile?.name || DEFAULT_FILE_ACTION
    fileMsg.textContent = selectedFile
      ? 'ไฟล์พร้อมตรวจสอบ · คลิกเพื่อเลือกไฟล์อื่น'
      : DEFAULT_FILE_MSG
    runSetup.classList.toggle('hidden', !selectedFile)
    hideError()
    void runPreflight()
  })

  let labelsDebounce = 0
  labelsInput.addEventListener('input', () => {
    preflightToken += 1
    preflightData = null
    syncSubmitAvailability()
    validateLabels()
    window.clearTimeout(labelsDebounce)
    labelsDebounce = window.setTimeout(() => void runPreflight(), 400)
  })

  ;['dragenter', 'dragover', 'dragleave', 'drop'].forEach((eventName) => {
    fileDropArea.addEventListener(eventName, preventDefaults, false)
  })

  function preventDefaults(event: Event) {
    event.preventDefault()
    event.stopPropagation()
  }

  ;['dragenter', 'dragover'].forEach((eventName) => {
    fileDropArea.addEventListener(eventName, () => fileDropArea.classList.add('dragover'))
  })

  ;['dragleave', 'drop'].forEach((eventName) => {
    fileDropArea.addEventListener(eventName, () => fileDropArea.classList.remove('dragover'))
  })

  fileDropArea.addEventListener('drop', (event: DragEvent) => {
    const droppedFiles = event.dataTransfer?.files
    const dropped = droppedFiles?.[0]
    if (!dropped) return

    // The `accept` attribute only filters the picker dialog; a drop bypasses it
    // entirely, so the same rule has to be applied by hand here.
    const name = dropped.name.toLowerCase()
    if (!ACCEPTED_EXTENSIONS.some((extension) => name.endsWith(extension))) {
      showError(
        `ไฟล์ “${dropped.name}” ไม่ใช่ .csv หรือ .xlsx — ระบบรองรับเฉพาะไฟล์ตารางสองรูปแบบนี้`,
        { retry: false },
      )
      return
    }

    fileInput.files = droppedFiles
    fileInput.dispatchEvent(new Event('change'))
  })

  // One list feeds both the preview table and the downloaded file, so what
  // the dialog shows is exactly what the user gets. 20 rows clears the
  // default 8-grade budget with room to spare.
  const SAMPLE_FILENAME = 'cpd-sample-scores.csv'
  const SAMPLE_ROWS: [string, string, number][] = [
    ['6610001', 'กมล ศรีสุข', 91.5],
    ['6610002', 'ขวัญใจ ทองดี', 88.0],
    ['6610003', 'จิราพร แก้วมณี', 86.25],
    ['6610004', 'ชยพล วงศ์ใหญ่', 82.0],
    ['6610005', 'ณัฐวุฒิ บุญมา', 79.5],
    ['6610006', 'ดวงใจ รักเรียน', 77.0],
    ['6610007', 'ธนกร สายสุวรรณ', 74.75],
    ['6610008', 'นภัสสร มีสุข', 73.0],
    ['6610009', 'ปกรณ์ จันทร์เพ็ญ', 69.5],
    ['6610010', 'พิมพ์ชนก ใจงาม', 68.0],
    ['6610011', 'ภาณุ เพชรรัตน์', 65.25],
    ['6610012', 'มณีรัตน์ สมบูรณ์', 62.0],
    ['6610013', 'ยศพล ศักดิ์ดี', 60.5],
    ['6610014', 'รัชนี พรหมมา', 57.0],
    ['6610015', 'วรเมธ อินทร์แก้ว', 55.75],
    ['6610016', 'ศิริพร ทองคำ', 52.0],
    ['6610017', 'สุรเชษฐ์ นาคสวัสดิ์', 48.5],
    ['6610018', 'อรอุมา ชัยมงคล', 45.0],
    ['6610019', 'อนุชา ปัญญาดี', 39.25],
    ['6610020', 'เอื้อมพร สุขเจริญ', 31.0],
  ]

  const sampleDialog = document.getElementById('sampleDialog') as HTMLDialogElement
  const sampleOpenBtn = document.getElementById('sampleOpenBtn') as HTMLButtonElement
  const sampleTableBody = document.getElementById('sampleTableBody') as HTMLTableSectionElement

  ;(document.getElementById('sampleFilename') as HTMLElement).textContent = SAMPLE_FILENAME
  ;(document.getElementById('sampleRowCount') as HTMLElement).textContent =
    `${SAMPLE_ROWS.length} แถว`
  SAMPLE_ROWS.forEach(([studentId, name, score]) => {
    const row = sampleTableBody.insertRow()
    row.insertCell().textContent = studentId
    row.insertCell().textContent = name
    row.insertCell().textContent = score.toFixed(2)
  })

  sampleOpenBtn.addEventListener('click', () => sampleDialog.showModal())
  ;['sampleCloseBtn', 'sampleCloseFooterBtn'].forEach((id) => {
    document.getElementById(id)?.addEventListener('click', () => sampleDialog.close())
  })
  // A click that lands on the <dialog> itself, not its content, is the backdrop.
  sampleDialog.addEventListener('click', (event) => {
    if (event.target === sampleDialog) sampleDialog.close()
  })

  document.getElementById('sampleDownloadBtn')?.addEventListener('click', () => {
    const lines = [
      'student_id,name,score',
      ...SAMPLE_ROWS.map(([studentId, name, score]) => `${studentId},${name},${score}`),
    ]
    // The BOM makes Excel read the Thai names as UTF-8 instead of mojibake.
    const blob = new Blob(['﻿' + lines.join('\r\n') + '\r\n'], { type: 'text/csv;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = SAMPLE_FILENAME
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  })

  async function readCalculationStream(response: Response): Promise<CalculationResult> {
    if (!response.body) {
      throw new Error('เบราว์เซอร์ไม่รองรับ response streaming')
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let finalResult: CalculationResult | null = null

    const processLine = (line: string) => {
      if (!line.trim()) return

      let event: CalculationStreamEvent
      try {
        event = JSON.parse(line) as CalculationStreamEvent
      } catch {
        throw new Error(`ไม่สามารถอ่าน execution event ได้: ${line.slice(0, 120)}`)
      }

      if (event.type === 'log') {
        appendLog(event)
      } else if (event.type === 'result') {
        finalResult = event.data
      } else if (event.type === 'error') {
        appendErrorLog(event.message, event.elapsed_ms)
        throw new Error(event.message)
      }
    }

    while (true) {
      const { value, done } = await reader.read()
      buffer += decoder.decode(value, { stream: !done })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''
      lines.forEach(processLine)
      if (done) break
    }

    processLine(buffer)
    if (!finalResult) {
      throw new Error('การเชื่อมต่อสิ้นสุดก่อนที่จะได้รับผลการคำนวณ')
    }
    return finalResult
  }

  function setRunningUI(running: boolean) {
    calculationRunning = running
    syncSubmitAvailability()
    submitBtn.dataset.state = running ? 'running' : 'idle'
    submitBtn.setAttribute('aria-busy', String(running))
    btnText.classList.toggle('hidden', running)
    loader.classList.toggle('hidden', !running)
    cancelBtn.classList.toggle('hidden', !running)
    fileInput.disabled = running
    labelsInput.disabled = running
  }

  cancelBtn.addEventListener('click', () => {
    if (!runController) return
    cancelledByUser = true
    cancelBtn.disabled = true
    runController.abort()
    appendLog({
      step: logEntryCount + 1,
      level: 'warning',
      title: 'ผู้ใช้ยกเลิกการคำนวณ',
      detail: 'ปิดการเชื่อมต่อ stream — เซิร์ฟเวอร์จะหยุดค้นหาภายในไม่กี่มิลลิวินาที',
      elapsed_ms: latestElapsedMs,
    })
  })

  retryBtn.addEventListener('click', () => {
    hideError()
    form.requestSubmit()
  })

  form.addEventListener('submit', async (event) => {
    event.preventDefault()
    hideError()

    const selectedFile = fileInput.files?.[0]
    if (!selectedFile) {
      showError('กรุณาเลือกไฟล์ก่อนคำนวณ', { retry: false })
      clearExecutionLog()
      setLogPanelOpen(true)
      appendErrorLog('ไม่ได้เลือกไฟล์ CSV หรือ Excel สำหรับการคำนวณ', 0)
      setRunStatus('error', 'ข้อมูลไม่ครบถ้วน')
      return
    }

    if (!validateLabels()) {
      showError(labelsError.textContent || 'ระดับเกรดไม่ถูกต้อง', { retry: false })
      labelsInput.focus()
      return
    }

    if (!preflightData) {
      showError('รอให้ระบบตรวจสอบไฟล์และต้นทุนการคำนวณให้สำเร็จก่อน', { retry: false })
      void runPreflight()
      return
    }

    const wantsExhaustive = preflightData.exhaustive.mode !== 'confirm' || forceExhaustive.checked
    const formData = new FormData()
    formData.append('file', selectedFile)
    formData.append('labels', labelsInput.value)
    formData.append('force_exhaustive', String(wantsExhaustive))

    clearExecutionLog(false)
    setLogPanelOpen(true)
    setRunStatus('running', 'กำลังประมวลผล…')
    cancelledByUser = false
    cancelBtn.disabled = false
    runController = new AbortController()
    setRunningUI(true)
    appendLog({
      step: 0,
      level: 'running',
      title: 'เตรียมส่งข้อมูลไปยัง CPD service',
      detail: `POST /api/calculate/stream · ${selectedFile.name}`,
      elapsed_ms: 0,
    })

    try {
      const response = await fetch(`${API_BASE_URL}/api/calculate/stream`, {
        method: 'POST',
        body: formData,
        signal: runController.signal,
      })

      if (!response.ok) {
        throw new Error(await readErrorDetail(response))
      }

      const data = await readCalculationStream(response)
      latestResult = data
      renderResults(data)
      inputSection.classList.add('hidden')
      resultSection.classList.remove('hidden')
      setRunStatus('complete', 'ประมวลผลสำเร็จ')
      window.scrollTo({ top: 0, behavior: 'smooth' })
      resultHeading.focus({ preventScroll: true })
    } catch (error: unknown) {
      if (cancelledByUser) {
        setRunStatus('idle', 'ยกเลิกแล้ว')
        showError(
          'ยกเลิกการคำนวณแล้ว ข้อมูลและระดับเกรดที่กรอกไว้ยังอยู่ กดคำนวณอีกครั้งได้เลย',
          { retry: true, tone: 'info' },
        )
      } else {
        const message = error instanceof Error ? error.message : 'เกิดข้อผิดพลาดจากเซิร์ฟเวอร์'
        const alreadyLogged =
          logTimeline.lastElementChild?.getAttribute('data-level') === 'error'
        if (!alreadyLogged) {
          appendErrorLog(message, latestElapsedMs)
        }
        setRunStatus('error', 'ประมวลผลไม่สำเร็จ')
        showError(message, { retry: true })
      }
    } finally {
      runController = null
      setRunningUI(false)
    }
  })

  function showError(
    message: string,
    options: { retry?: boolean; tone?: 'error' | 'info' } = {},
  ) {
    errorText.textContent = message
    errorMsg.dataset.tone = options.tone ?? 'error'
    retryBtn.classList.toggle('hidden', options.retry === false)
    errorMsg.classList.remove('hidden')
  }

  function hideError() {
    errorMsg.classList.add('hidden')
  }

  // --- The verdict ------------------------------------------------------------
  // DP-CPD is the only method. The Exhaustive check is one line of small print
  // under its Ω′, so it never reads as an alternative.
  function jumpToTrace(trace: string) {
    setLogPanelOpen(true)
    const target = logTimeline.querySelector<HTMLElement>(
      `[data-trace="${CSS.escape(trace)}"][data-anchor="true"]`,
    ) ?? logTimeline.querySelector<HTMLElement>(`[data-trace="${CSS.escape(trace)}"]`)
    if (!target) return
    requestAnimationFrame(() => {
      target.scrollIntoView({ block: 'center', behavior: 'smooth' })
      target.classList.remove('log-entry-flash')
      void target.offsetWidth
      target.classList.add('log-entry-flash')
    })
  }

  traceLink.addEventListener('click', () => {
    if (latestResult?.trace) jumpToTrace(latestResult.trace)
  })

  function renderVerifyNote(check: ExhaustiveInfo) {
    const count = `${check.candidate_count.toLocaleString()} การแบ่ง`
    let state: 'match' | 'mismatch' | 'none'
    let text: string
    if (check.ran && check.matches) {
      state = 'match'
      text = `✓ ตรวจซ้ำด้วย Exhaustive แล้ว ได้ Ω′ เท่ากัน (${count} · ${formatElapsed(check.elapsed_ms)})`
    } else if (check.ran) {
      state = 'mismatch'
      text = 'Exhaustive ให้ Ω′ ไม่ตรงกับ DP-CPD — ดูรายละเอียดใน execution log'
    } else if (check.cancelled) {
      state = 'none'
      text = 'ยกเลิกการตรวจซ้ำด้วย Exhaustive กลางคัน'
    } else if (check.mode === 'refused') {
      state = 'none'
      text = `ไม่ได้ตรวจซ้ำด้วย Exhaustive: ข้อมูลใหญ่เกินไป (${count})`
    } else {
      state = 'none'
      text = `ไม่ได้ตรวจซ้ำด้วย Exhaustive (${count} ≈ ${check.estimated_text})`
    }
    verifyNote.dataset.state = state
    verifyNote.textContent = text
  }

  // --- Gradings with the same Ω′ -------------------------------------------
  // When several gradings reach the best Ω′ (other partitions, or other gaps
  // for the skipped grades), a pager under the result table switches between
  // them. Page 1 is DP-CPD's tie order. The tables, the factors and the export
  // all follow the page shown.
  function tieCount(data: CalculationResult) {
    return Math.max(1, data.tied?.gradings.length ?? 1)
  }

  function viewOf(data: CalculationResult, index: number): GradingView {
    const grading = index > 0 ? data.tied?.gradings[index] : undefined
    if (!grading) {
      return {
        option: 1,
        count: tieCount(data),
        omega1: data.omega1,
        omega2: data.omega2,
        omega3: data.omega3,
        sigma: data.sigma,
        N: data.cluster_count,
        cuts: data.cuts,
        skipped: data.skipped_labels,
        rows: data.grade_rows,
        clusters: data.clusters,
        records: data.labeled_records,
      }
    }
    const clusters = grading.rows.flatMap((row) => (row.skipped
      ? []
      : [{ grade: row.grade, min: row.min, max: row.max, amount: row.amount }]))
    // Records are in descending score order and cuts are positions in it, so
    // the group of record i is the number of cuts at or before i.
    let group = 0
    const records = data.labeled_records.map((record, position) => {
      while (group < grading.cuts.length && position >= grading.cuts[group]) group += 1
      return { score: record.score, label: clusters[group].grade }
    })
    return {
      option: grading.option,
      count: tieCount(data),
      omega1: grading.omega1,
      omega2: grading.omega2,
      omega3: grading.omega3,
      sigma: grading.sigma,
      N: grading.N,
      cuts: grading.cuts,
      skipped: grading.skipped_labels,
      rows: grading.rows,
      clusters,
      records,
    }
  }

  /** Page numbers to show: the ends and the neighbours of the current page. */
  function pageWindow(current: number, count: number) {
    const pages = new Set([1, count, current - 1, current, current + 1])
    const sorted = [...pages].filter((page) => page >= 1 && page <= count).sort((x, y) => x - y)
    const out: (number | null)[] = []
    sorted.forEach((page, index) => {
      if (index > 0 && page - sorted[index - 1] > 1) out.push(null)
      out.push(page)
    })
    return out
  }

  function renderPager(data: CalculationResult, view: GradingView) {
    const tied = data.tied
    tiePager.classList.toggle('hidden', view.count <= 1)
    tiePages.replaceChildren()
    if (!tied || view.count <= 1) return

    tiePagerNote.textContent = `แบบที่ ${view.option}`

    pageWindow(view.option, view.count).forEach((page) => {
      const item = document.createElement('li')
      if (page === null) {
        item.className = 'pager-gap'
        item.textContent = '…'
      } else {
        const button = document.createElement('button')
        button.type = 'button'
        button.className = 'pager-page'
        button.textContent = String(page)
        button.setAttribute('aria-label', `แบบที่ ${page}`)
        if (page === view.option) button.setAttribute('aria-current', 'page')
        button.addEventListener('click', () => showGrading(page - 1))
        item.appendChild(button)
      }
      tiePages.appendChild(item)
    })
    tiePrev.disabled = view.option <= 1
    tieNext.disabled = view.option >= view.count
  }

  tiePrev.addEventListener('click', () => {
    if (currentView) showGrading(currentView.option - 2)
  })
  tieNext.addEventListener('click', () => {
    if (currentView) showGrading(currentView.option)
  })

  function showGrading(index: number) {
    const data = latestResult
    if (!data) return
    const view = viewOf(data, Math.max(0, Math.min(index, tieCount(data) - 1)))
    currentView = view

    // Ω′ = Ω1 × Ω2 × Ω3, so one zero factor annihilates the product. Mark which.
    ;([['omega1Val', 'factor1', view.omega1],
       ['omega2Val', 'factor2', view.omega2],
       ['omega3Val', 'factor3', view.omega3]] as const).forEach(
      ([valueId, factorId, value]) => {
        document.getElementById(valueId)!.textContent = value.toFixed(4)
        document.getElementById(factorId)!.dataset.zero = String(value === 0)
      },
    )
    scoreMeta.textContent = `N = ${view.N} กลุ่ม · `
      + (view.skipped.length ? `เว้น ${view.skipped.join(', ')}` : 'ไม่เว้นเกรด')
      + (view.count > 1 ? ` · แบบที่ ${view.option}/${view.count}` : '')

    renderFacts(runContext, [
      ['ไฟล์', data.source_filename],
      ['คอลัมน์คะแนน', `${data.score_column} · ${data.column_strategy}`],
      ['ระดับเกรด', `${data.labels} (|L| = ${data.label_budget})`],
      ['ผลลัพธ์', `N = ${view.N} กลุ่ม · cuts = [${view.cuts.join(', ')}]`],
      ['เกรดที่เว้น', view.skipped.length ? view.skipped.join(', ') : 'ไม่มี'],
      ...(view.count > 1
        ? [['ทางเลือกที่ Ω′ เท่ากัน', `แบบที่ ${view.option} จาก ${view.count}`] as [string, string]]
        : []),
      ['เวลาที่ใช้', formatElapsed(data.elapsed_ms)],
    ])

    const clustersBody = document.getElementById('clustersBody')!
    clustersBody.replaceChildren()
    view.rows.forEach((gradeRow) => {
      const row = document.createElement('tr')
      const gradeCell = document.createElement('td')
      gradeCell.textContent = gradeRow.grade
      row.appendChild(gradeCell)
      if (gradeRow.skipped) {
        // A skipped grade has no scores, only the gap it was placed at.
        row.className = 'grade-row-skipped'
        const gapCell = document.createElement('td')
        gapCell.colSpan = 2
        gapCell.textContent = `เว้น · ${gradeRow.gap_name} `
          + `${gradeRow.gap_low.toFixed(2)}–${gradeRow.gap_high.toFixed(2)}`
        row.appendChild(gapCell)
      } else {
        ;[gradeRow.min.toFixed(2), gradeRow.max.toFixed(2)].forEach((value) => {
          const cell = document.createElement('td')
          cell.textContent = value
          row.appendChild(cell)
        })
      }
      const amountCell = document.createElement('td')
      amountCell.textContent = String(gradeRow.amount)
      row.appendChild(amountCell)
      clustersBody.appendChild(row)
    })

    const allRecordsBody = document.getElementById('allRecordsBody')!
    const recordsFragment = document.createDocumentFragment()
    view.records.forEach((record, index) => {
      const row = document.createElement('tr')
      ;[String(index + 1), record.score.toFixed(2), record.label].forEach((value) => {
        const cell = document.createElement('td')
        cell.textContent = value
        row.appendChild(cell)
      })
      recordsFragment.appendChild(row)
    })
    allRecordsBody.replaceChildren(recordsFragment)

    renderPager(data, view)
    stepsFigure.setFinal(finalOf(view))
    exportStatus.classList.add('hidden')
  }

  function finalOf(view: GradingView) {
    return { N: view.N, rows: view.rows, option: view.option, count: view.count }
  }

  function renderResults(data: CalculationResult) {
    exportStatus.classList.add('hidden')
    document.getElementById('omegaPrimeVal')!.textContent = data.omega_prime.toFixed(4)
    document.getElementById('totalRecords')!.textContent = data.n.toString()
    renderNotices(resultNotices, data.warnings ?? [])
    renderVerifyNote(data.exhaustive)
    showGrading(0)
    stepsFigure.load(
      data.steps
        ? {
            scores: data.labeled_records.map((record) => record.score),
            labelBudget: data.label_budget,
            chosenN: data.cluster_count,
            steps: data.steps,
          }
        : null,
      finalOf(currentView!),
    )
  }

  // --- Export ---------------------------------------------------------------
  // The job ends at a file, not at the screen. Both formats are built from one
  // server-side builder so the CSV and the XLSX can never carry a different
  // manifest for the same run.
  function buildExportPayload(
    format: 'csv' | 'xlsx',
    data: CalculationResult,
    view: GradingView,
  ) {
    return {
      format,
      manifest: {
        source_filename: data.source_filename,
        score_column: data.score_column,
        column_strategy: data.column_strategy,
        labels: data.labels,
        label_budget: data.label_budget,
        n: data.n,
        removed_rows: data.removed_rows,
        cluster_count: view.N,
        skipped_labels: view.skipped,
        label_rule: data.label_rule,
        method_name: data.method_name,
        omega_prime: data.omega_prime,
        omega1: view.omega1,
        omega2: view.omega2,
        omega3: view.omega3,
        sigma: view.sigma,
        cuts: view.cuts,
        elapsed_ms: data.elapsed_ms,
        exhaustive_ran: data.exhaustive.ran,
        exhaustive_candidates: data.exhaustive.candidate_count,
        exhaustive_matches: data.exhaustive.matches,
        exhaustive_omega_prime: data.exhaustive.omega_prime,
        tie_option: view.option,
        tie_options: view.count,
        warnings: (data.warnings ?? []).map((notice) => notice.text),
      },
      clusters: view.clusters,
      records: view.records,
      ties: (data.tied?.gradings ?? []).map((grading) => ({
        option: grading.option,
        chosen: grading.chosen,
        N: grading.N,
        omega_prime: grading.omega_prime,
        omega3: grading.omega3,
        rows: grading.rows.map((row) => (row.skipped
          ? { grade: row.grade, skipped: true, amount: 0 }
          : { grade: row.grade, skipped: false, min: row.min, max: row.max, amount: row.amount })),
      })),
    }
  }

  function setExportStatus(message: string, tone: 'info' | 'error' | 'success') {
    exportStatus.textContent = message
    exportStatus.dataset.tone = tone
    exportStatus.classList.remove('hidden')
  }

  async function downloadExport(format: 'csv' | 'xlsx', trigger: HTMLButtonElement) {
    if (!latestResult || !currentView) return
    trigger.disabled = true
    setExportStatus('กำลังสร้างไฟล์…', 'info')
    try {
      const response = await fetch(`${API_BASE_URL}/api/export`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(buildExportPayload(format, latestResult, currentView)),
      })
      if (!response.ok) throw new Error(await readErrorDetail(response))

      const blob = await response.blob()
      const disposition = response.headers.get('Content-Disposition') || ''
      const encoded = /filename\*=UTF-8''([^;]+)/i.exec(disposition)?.[1]
      const plain = /filename="([^"]+)"/i.exec(disposition)?.[1]
      const filename = encoded
        ? decodeURIComponent(encoded)
        : plain || `cpd-result.${format}`

      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = filename
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
      setExportStatus(`บันทึกไฟล์ ${filename} แล้ว`, 'success')
    } catch (error) {
      setExportStatus(
        error instanceof Error
          ? `ส่งออกไม่สำเร็จ: ${error.message} — ลองใหม่ หรือใช้ปุ่มคัดลอกตารางแทน`
          : 'ส่งออกไม่สำเร็จ ลองใหม่ หรือใช้ปุ่มคัดลอกตารางแทน',
        'error',
      )
    } finally {
      trigger.disabled = false
    }
  }

  exportXlsxBtn.addEventListener('click', () => void downloadExport('xlsx', exportXlsxBtn))
  exportCsvBtn.addEventListener('click', () => void downloadExport('csv', exportCsvBtn))

  copyBtn.addEventListener('click', async () => {
    if (!currentView) return
    const header = 'rank\tscore\tgrade'
    const rows = currentView.records.map(
      (record, index) => `${index + 1}\t${record.score}\t${record.label}`,
    )
    const text = [header, ...rows].join('\n')
    try {
      await navigator.clipboard.writeText(text)
      setExportStatus(
        `คัดลอก ${rows.length.toLocaleString()} แถวแล้ว วางลงสเปรดชีตได้ทันที`,
        'success',
      )
    } catch {
      setExportStatus(
        'เบราว์เซอร์ไม่อนุญาตให้เข้าถึงคลิปบอร์ด ใช้ปุ่มดาวน์โหลดแทน',
        'error',
      )
    }
  })

  resetBtn.addEventListener('click', () => {
    resultSection.classList.add('hidden')
    inputSection.classList.remove('hidden')
    // Deliberately keep the file and the label list: the workflow is the same
    // dataset re-run at a different |L|, and form.reset() would destroy both.
    hideError()
    exportStatus.classList.add('hidden')
    latestResult = null
    currentView = null
    stepsFigure.clear()
    clearExecutionLog()
    setLogPanelOpen(false)
    void runPreflight()
    fileInput.focus({ preventScroll: true })
  })

  validateLabels()
})
