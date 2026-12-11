/**
 * The results page: DP-CPD's Ω′ and its three terms, the Exhaustive check in
 * small print, the grade table, every record, the step-by-step figure, and a
 * pager over the gradings that reach the same Ω′.
 *
 * DP-CPD is the only method. The Exhaustive check is one line of small print
 * under its Ω′, so it never reads as an alternative.
 */
import { createStepsFigure, formatOmega } from './steps'
import type { CalculationResult, ExhaustiveInfo, GradingView } from './types'
import { formatElapsed, formatScore, renderFacts, renderNotices } from './ui'

export interface ResultsOptions {
  /** The results page's link to the log was followed. */
  onTrace: () => void
  /** The grading on the page changed: what was said about the previous one is stale. */
  onViewChange: () => void
}

export function createResults({ onTrace, onViewChange }: ResultsOptions) {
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
  const stepsFigure = createStepsFigure(document.getElementById('stepsViz') as HTMLElement)

  let latestResult: CalculationResult | null = null
  let currentView: GradingView | null = null
  // The grade cell of each record: the pager changes only these.
  let recordGradeCells: HTMLTableCellElement[] = []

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

  traceLink.addEventListener('click', () => {
    if (latestResult) onTrace()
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
  function viewOf(data: CalculationResult, index: number): GradingView {
    const grading = data.gradings[index]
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
      count: data.gradings.length,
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

  function renderPager(view: GradingView) {
    tiePager.classList.toggle('hidden', view.count <= 1)
    tiePages.replaceChildren()
    if (view.count <= 1) return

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
    const view = viewOf(data, Math.max(0, Math.min(index, data.gradings.length - 1)))
    currentView = view

    // Ω′ = Ω1 × Ω2 × Ω3, so one zero factor annihilates the product. Mark which.
    ;([['omega1Val', 'factor1', view.omega1],
       ['omega2Val', 'factor2', view.omega2],
       ['omega3Val', 'factor3', view.omega3]] as const).forEach(
      ([valueId, factorId, value]) => {
        document.getElementById(valueId)!.textContent = formatOmega(value)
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

    const score = (value: number) => formatScore(value, data.steps.decimals)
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
          + `${score(gradeRow.gap_low)}–${score(gradeRow.gap_high)}`
        row.appendChild(gapCell)
      } else {
        ;[score(gradeRow.min), score(gradeRow.max)].forEach((value) => {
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

    // Every grading grades the same scores in the same order: only the
    // grades of the records change from one page to the next.
    view.records.forEach((record, index) => {
      const cell = recordGradeCells[index]
      if (cell.textContent !== record.label) cell.textContent = record.label
    })

    renderPager(view)
    stepsFigure.setFinal(finalOf(view))
    onViewChange()
  }

  function finalOf(view: GradingView) {
    return { N: view.N, rows: view.rows, option: view.option, count: view.count }
  }

  /** The records table, built once per run; `showGrading` fills in the grades. */
  function renderRecords(data: CalculationResult) {
    const fragment = document.createDocumentFragment()
    recordGradeCells = data.labeled_records.map((record, index) => {
      const row = document.createElement('tr')
      ;[String(index + 1), formatScore(record.score, data.steps.decimals)].forEach((value) => {
        const cell = document.createElement('td')
        cell.textContent = value
        row.appendChild(cell)
      })
      const gradeCell = document.createElement('td')
      row.appendChild(gradeCell)
      fragment.appendChild(row)
      return gradeCell
    })
    document.getElementById('allRecordsBody')!.replaceChildren(fragment)
  }

  function render(data: CalculationResult) {
    latestResult = data
    onViewChange()
    document.getElementById('omegaPrimeVal')!.textContent = formatOmega(data.omega_prime)
    document.getElementById('totalRecords')!.textContent = data.n.toString()
    renderNotices(resultNotices, data.warnings)
    renderVerifyNote(data.exhaustive)
    renderRecords(data)
    showGrading(0)
    stepsFigure.load(
      {
        scores: data.labeled_records.map((record) => record.score),
        labelBudget: data.label_budget,
        chosenN: data.gradings[0].N,
        steps: data.steps,
      },
      finalOf(currentView!),
    )
  }

  function clear() {
    latestResult = null
    currentView = null
    recordGradeCells = []
    stepsFigure.clear()
  }

  return {
    render,
    clear,
    /** The run on the page and the grading shown, or null before a run. */
    current: () => (latestResult && currentView ? { data: latestResult, view: currentView } : null),
  }
}
