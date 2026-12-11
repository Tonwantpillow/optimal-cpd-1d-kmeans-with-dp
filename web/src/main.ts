/**
 * The page: pick a file and the grades, check them (preflight), run DP-CPD
 * with its execution log streaming in, then show and export the result. Each
 * part lives in its own module; this one wires them together and owns the run.
 */
import './style.css'
import { API_BASE_URL, readCalculationStream, readErrorDetail } from './api'
import { createExport } from './export'
import { createLogPanel } from './log-panel'
import { createPreflight } from './preflight'
import { createResults } from './results'
import { setupSampleDialog } from './sample-dialog'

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
const resultHeading = document.getElementById('resultHeading') as HTMLElement
const resetBtn = document.getElementById('resetBtn') as HTMLButtonElement
const labelsInput = document.getElementById('labelsInput') as HTMLInputElement
const errorText = document.getElementById('errorText') as HTMLElement
const retryBtn = document.getElementById('retryBtn') as HTMLButtonElement
const cancelBtn = document.getElementById('cancelBtn') as HTMLButtonElement
const runSetup = document.getElementById('runSetup') as HTMLElement
const fileAction = document.querySelector('.file-action') as HTMLElement

const DEFAULT_FILE_ACTION = 'เลือกไฟล์'
const DEFAULT_FILE_MSG = 'หรือลากไฟล์มาวางที่นี่'
const ACCEPTED_EXTENSIONS = ['.csv', '.xlsx', '.xls']

let calculationRunning = false
let runController: AbortController | null = null
let cancelledByUser = false

const log = createLogPanel(() => calculationRunning)
const preflight = createPreflight(fileInput, labelsInput, syncSubmitAvailability)
const exporter = createExport(() => results.current())
const results = createResults({ onTrace: log.jumpTo, onViewChange: exporter.hideStatus })
setupSampleDialog()

function syncSubmitAvailability() {
  submitBtn.disabled = calculationRunning || preflight.data() === null
}

syncSubmitAvailability()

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

// --- Choosing a file ----------------------------------------------------------
fileInput.addEventListener('change', () => {
  const selectedFile = fileInput.files?.[0]
  fileDropArea.dataset.state = selectedFile ? 'selected' : 'empty'
  fileAction.textContent = selectedFile?.name || DEFAULT_FILE_ACTION
  fileMsg.textContent = selectedFile
    ? 'ไฟล์พร้อมตรวจสอบ · คลิกเพื่อเลือกไฟล์อื่น'
    : DEFAULT_FILE_MSG
  runSetup.classList.toggle('hidden', !selectedFile)
  hideError()
  void preflight.run()
})

function preventDefaults(event: Event) {
  event.preventDefault()
  event.stopPropagation()
}

;['dragenter', 'dragover', 'dragleave', 'drop'].forEach((eventName) => {
  fileDropArea.addEventListener(eventName, preventDefaults, false)
})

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

// --- The run ----------------------------------------------------------------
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
  log.appendLocal(
    'warning',
    'ผู้ใช้ยกเลิกการคำนวณ',
    'ปิดการเชื่อมต่อ stream — เซิร์ฟเวอร์จะหยุดค้นหาภายในไม่กี่มิลลิวินาที',
  )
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
    log.clear()
    log.setOpen(true)
    log.appendError('ไม่ได้เลือกไฟล์ CSV หรือ Excel สำหรับการคำนวณ', 0)
    log.setStatus('error', 'ข้อมูลไม่ครบถ้วน')
    return
  }

  const labelsError = preflight.validateLabels()
  if (labelsError) {
    showError(labelsError, { retry: false })
    labelsInput.focus()
    return
  }

  if (!preflight.data()) {
    showError('รอให้ระบบตรวจสอบไฟล์และต้นทุนการคำนวณให้สำเร็จก่อน', { retry: false })
    void preflight.run()
    return
  }

  const formData = new FormData()
  formData.append('file', selectedFile)
  formData.append('labels', labelsInput.value)
  // Read by the server only when the check needs confirming.
  formData.append('force_exhaustive', String(preflight.forceExhaustive()))

  log.clear(false)
  log.setOpen(true)
  log.setStatus('running', 'กำลังประมวลผล…')
  cancelledByUser = false
  cancelBtn.disabled = false
  runController = new AbortController()
  setRunningUI(true)
  log.append({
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

    const data = await readCalculationStream(response, log.append, log.appendError)
    results.render(data)
    inputSection.classList.add('hidden')
    resultSection.classList.remove('hidden')
    log.setStatus('complete', 'ประมวลผลสำเร็จ')
    window.scrollTo({ top: 0, behavior: 'smooth' })
    resultHeading.focus({ preventScroll: true })
  } catch (error: unknown) {
    if (cancelledByUser) {
      log.setStatus('idle', 'ยกเลิกแล้ว')
      showError(
        'ยกเลิกการคำนวณแล้ว ข้อมูลและระดับเกรดที่กรอกไว้ยังอยู่ กดคำนวณอีกครั้งได้เลย',
        { retry: true, tone: 'info' },
      )
    } else {
      const message = error instanceof Error ? error.message : 'เกิดข้อผิดพลาดจากเซิร์ฟเวอร์'
      if (!log.endsWithError()) {
        log.appendError(message, log.latestElapsedMs())
      }
      log.setStatus('error', 'ประมวลผลไม่สำเร็จ')
      showError(message, { retry: true })
    }
  } finally {
    runController = null
    setRunningUI(false)
  }
})

resetBtn.addEventListener('click', () => {
  resultSection.classList.add('hidden')
  inputSection.classList.remove('hidden')
  // Deliberately keep the file and the label list: the workflow is the same
  // dataset re-run at a different |L|, and form.reset() would destroy both.
  hideError()
  exporter.hideStatus()
  results.clear()
  log.clear()
  log.setOpen(false)
  void preflight.run()
  fileInput.focus({ preventScroll: true })
})
