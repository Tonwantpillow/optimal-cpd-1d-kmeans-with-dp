/**
 * The sample file dialog. One list feeds both the preview table and the
 * downloaded file, so what the dialog shows is exactly what the user gets.
 * 20 rows clear the default 8-grade budget with room to spare.
 */
import { saveBlob } from './ui'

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

export function setupSampleDialog() {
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
    saveBlob(blob, SAMPLE_FILENAME)
  })
}
