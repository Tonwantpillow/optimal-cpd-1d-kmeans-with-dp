/**
 * Before a run: the list of grades is checked as it is typed, and the file and
 * the grades go to /api/preflight, which quotes n and the chosen column before
 * the user commits and, in small print, what the optional Exhaustive check of
 * DP-CPD would cost.
 */
import { API_BASE_URL, readErrorDetail } from './api'
import type { PreflightResponse } from './types'
import { renderFacts, renderNotices } from './ui'

/** `onChange` runs whenever whether a run can start may have changed. */
export function createPreflight(
  fileInput: HTMLInputElement,
  labelsInput: HTMLInputElement,
  onChange: () => void,
) {
  const labelBudget = document.getElementById('labelBudget') as HTMLElement
  const labelsError = document.getElementById('labelsError') as HTMLElement
  const preflight = document.getElementById('preflight') as HTMLElement
  const preflightState = document.getElementById('preflightState') as HTMLElement
  const preflightFacts = document.getElementById('preflightFacts') as HTMLElement
  const preflightCost = document.getElementById('preflightCost') as HTMLElement
  const preflightConfirm = document.getElementById('preflightConfirm') as HTMLElement
  const forceExhaustive = document.getElementById('forceExhaustive') as HTMLInputElement
  const forceExhaustiveText = document.getElementById('forceExhaustiveText') as HTMLElement
  const preflightNotices = document.getElementById('preflightNotices') as HTMLUListElement

  let preflightData: PreflightResponse | null = null
  // A newer request makes the answer of an older one stale.
  let preflightToken = 0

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

  /** Show what is wrong with the grades typed; '' when nothing is. */
  function validateLabels() {
    const { symbols, error } = readLabels()
    labelBudget.textContent = String(symbols.length)
    labelsError.textContent = error
    labelsError.classList.toggle('hidden', !error)
    labelsInput.setAttribute('aria-invalid', String(Boolean(error)))
    // What a short list means for Ω′ comes from the server with the preflight.
    return error
  }

  // --- Preflight ------------------------------------------------------------
  async function run() {
    const token = ++preflightToken
    const selectedFile = fileInput.files?.[0]
    const labelsValid = !validateLabels()
    if (!selectedFile) {
      preflightData = null
      onChange()
      preflight.classList.add('hidden')
      return
    }

    preflightData = null
    onChange()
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
      onChange()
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

  // Typing makes the last answer stale at once; a new one is asked for once
  // the typing stops.
  let labelsDebounce = 0
  labelsInput.addEventListener('input', () => {
    preflightToken += 1
    preflightData = null
    onChange()
    validateLabels()
    window.clearTimeout(labelsDebounce)
    labelsDebounce = window.setTimeout(() => void run(), 400)
  })

  validateLabels()

  return {
    run,
    validateLabels,
    /** The answer for the file and grades as they are now, or null. */
    data: () => preflightData,
    /** Whether the user asked for an Exhaustive check that needs confirming. */
    forceExhaustive: () => forceExhaustive.checked,
  }
}
