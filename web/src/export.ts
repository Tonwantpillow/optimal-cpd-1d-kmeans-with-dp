/**
 * Export and copy. The job ends at a file, not at the screen. Both formats are
 * built by one server-side builder, so the CSV and the XLSX can never carry a
 * different manifest for the same run.
 */
import { API_BASE_URL, readErrorDetail } from './api'
import type { CalculationResult, GradingView } from './types'
import { saveBlob } from './ui'

type Shown = { data: CalculationResult; view: GradingView }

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
      warnings: data.warnings.map((notice) => notice.text),
    },
    clusters: view.clusters,
    records: view.records,
    ties: data.gradings.map((grading) => ({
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

/** `shown` gives the run and the grading on the page, or null before a run. */
export function createExport(shown: () => Shown | null) {
  const exportStatus = document.getElementById('exportStatus') as HTMLElement
  const exportXlsxBtn = document.getElementById('exportXlsxBtn') as HTMLButtonElement
  const exportCsvBtn = document.getElementById('exportCsvBtn') as HTMLButtonElement
  const copyBtn = document.getElementById('copyBtn') as HTMLButtonElement

  function setStatus(message: string, tone: 'info' | 'error' | 'success') {
    exportStatus.textContent = message
    exportStatus.dataset.tone = tone
    exportStatus.classList.remove('hidden')
  }

  function hideStatus() {
    exportStatus.classList.add('hidden')
  }

  async function downloadExport(format: 'csv' | 'xlsx', trigger: HTMLButtonElement) {
    const current = shown()
    if (!current) return
    trigger.disabled = true
    setStatus('กำลังสร้างไฟล์…', 'info')
    try {
      const response = await fetch(`${API_BASE_URL}/api/export`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(buildExportPayload(format, current.data, current.view)),
      })
      if (!response.ok) throw new Error(await readErrorDetail(response))

      const blob = await response.blob()
      const disposition = response.headers.get('Content-Disposition') || ''
      const encoded = /filename\*=UTF-8''([^;]+)/i.exec(disposition)?.[1]
      const plain = /filename="([^"]+)"/i.exec(disposition)?.[1]
      const filename = encoded
        ? decodeURIComponent(encoded)
        : plain || `cpd-result.${format}`

      saveBlob(blob, filename)
      setStatus(`บันทึกไฟล์ ${filename} แล้ว`, 'success')
    } catch (error) {
      setStatus(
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
    const current = shown()
    if (!current) return
    const header = 'rank\tscore\tgrade'
    const rows = current.view.records.map(
      (record, index) => `${index + 1}\t${record.score}\t${record.label}`,
    )
    const text = [header, ...rows].join('\n')
    try {
      await navigator.clipboard.writeText(text)
      setStatus(
        `คัดลอก ${rows.length.toLocaleString()} แถวแล้ว วางลงสเปรดชีตได้ทันที`,
        'success',
      )
    } catch {
      setStatus(
        'เบราว์เซอร์ไม่อนุญาตให้เข้าถึงคลิปบอร์ด ใช้ปุ่มดาวน์โหลดแทน',
        'error',
      )
    }
  })

  return { hideStatus }
}
