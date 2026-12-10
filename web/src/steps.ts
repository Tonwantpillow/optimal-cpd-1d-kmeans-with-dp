/**
 * The step-by-step figure of the results page: this run's scores from steps
 * 1–3 (prepared on the integer grid, sorted, equal scores together) through
 * step 4 (the best partition of every N, θ ≤ Θ or not) to step 5 (the
 * letters), revealed one step after another with transitions.
 *
 * Geometry is measured in CSS pixels from the plot's width, so a dot keeps its
 * size at any width; a resize lays everything out again without animating.
 * Rows keep their place while hidden, so revealing one never moves another.
 */

export interface StepPartition {
  N: number
  allowed: boolean
  /** false when N is more than the number of distinct scores. */
  possible: boolean
  theta: number
  Theta: number | null
  omega_prime: number | null
  /** Positions in the scores sorted descending; null when not searched. */
  cuts: number[] | null
}

export interface StepsInfo {
  decimals: number
  n_distinct: number
  upper_bound: number
  lower_bound: number
  /** false when the search without the rule was skipped for time. */
  unruled_searched: boolean
  per_n: StepPartition[]
}

export type StepsGradeRow =
  | { grade: string; skipped: false; min: number; max: number; amount: number }
  | {
      grade: string
      skipped: true
      gap_high: number
      gap_low: number
      gap_name: string
      amount: 0
    }

/** The grading on the page (the tie pager can switch it). */
export interface StepsFinal {
  N: number
  rows: StepsGradeRow[]
  option: number
  count: number
}

export interface StepsInput {
  /** Every score, sorted descending: the order cuts index into. */
  scores: number[]
  labelBudget: number
  /** N of the grading DP-CPD's tie order picks. */
  chosenN: number
  steps: StepsInfo
}

/** 0 nothing · 1 steps 1–3 · 2 step 4 · 3 step 5 */
type Stage = 0 | 1 | 2 | 3
type RowKind = 'prep' | 'fail' | 'pass' | 'best' | 'note' | 'final' | 'axis'
type Phase = 'none' | 'cloud' | 'line' | 'stack'

interface Group {
  hi: number
  lo: number
}

interface PartitionRow {
  row: HTMLElement
  kind: 'fail' | 'pass' | 'best'
  N: number
  cuts: number[]
  boxes: HTMLElement[]
}

interface Model {
  input: StepsInput
  final: StepsFinal
  prepRow: HTMLElement
  prepDots: SVGCircleElement[] | null
  /** Step 4 in reading order: partition rows and the notes between them. */
  stepRows: HTMLElement[]
  partitions: PartitionRow[]
  finalRow: HTMLElement
  axisRow: HTMLElement
  width: number
}

// Plot geometry, in CSS pixels. Keep in step with .steps-plot and .steps-box.
const PLOT_H = 44
const BOX_H = 34
const EDGE_PAD = 14

// The prepared scores animate dot by dot only up to this many; past it the
// row fades in as one piece.
const MAX_ANIMATED_DOTS = 600

// Timeline of a full play, in ms. Steps 1–3 have three phases; then one step-4
// row after another; step 5 last.
const PHASE_LINE_AT = 650
const PHASE_STACK_AT = 1300
const PREP_DONE_AT = 1850
const ROW_EVERY = 650
const NOTE_EVERY = 420
const FINAL_LEAD = 250

const SVG_NS = 'http://www.w3.org/2000/svg'

function element<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  className = '',
  text = '',
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag)
  if (className) node.className = className
  if (text) node.textContent = text
  return node
}

function formatOmega(value: number) {
  return value.toFixed(4)
}

/** Deterministic noise in [0, 1) so a re-render scatters the dots the same way. */
function noise(seed: number) {
  const x = Math.sin(seed * 12.9898 + 78.233) * 43758.5453
  return x - Math.floor(x)
}

/**
 * Vertical offset of each dot: equal and near-equal scores stack into a
 * column around the line instead of hiding each other. Levels 0, +1, −1, +2 …
 * one dot-spacing apart; a dot takes the first level no neighbour closer
 * than one spacing (in x) already holds. Columns taller than `limit` are
 * squeezed to fit.
 */
function beeswarm(xs: number[], spacing: number, limit: number) {
  const order = xs.map((_, index) => index).sort((a, b) => xs[a] - xs[b])
  const level = new Array<number>(xs.length).fill(0)
  const placed: number[] = []
  let windowStart = 0
  order.forEach((index) => {
    const x = xs[index]
    while (windowStart < placed.length && x - xs[placed[windowStart]] >= spacing) {
      windowStart += 1
    }
    const taken = new Set<number>()
    for (let k = windowStart; k < placed.length; k += 1) taken.add(level[placed[k]])
    let chosen = 0
    for (let k = 0; ; k += 1) {
      const candidate = k === 0 ? 0 : k % 2 === 1 ? (k + 1) / 2 : -k / 2
      if (!taken.has(candidate)) {
        chosen = candidate
        break
      }
    }
    level[index] = chosen
    placed.push(index)
  })
  const ys = level.map((value) => value * spacing)
  const tallest = Math.max(0, ...ys.map(Math.abs))
  const squeeze = tallest > limit ? limit / tallest : 1
  return ys.map((y) => y * squeeze)
}

/** A round step for about seven ticks across `span`. */
function niceStep(span: number) {
  const raw = span / 7
  const power = 10 ** Math.floor(Math.log10(raw))
  const mantissa = raw / power
  return (mantissa < 1.5 ? 1 : mantissa < 3.5 ? 2 : mantissa < 7.5 ? 5 : 10) * power
}

function clean(value: number) {
  return Number(value.toFixed(10))
}

/** Plotted range: the scores rounded out to half a tick step, inside [L, U]. */
function scoreDomain(scores: number[], lower: number, upper: number) {
  const top = scores[0]
  const bottom = scores[scores.length - 1]
  const step = niceStep(Math.max(top - bottom, 1e-9) || 1)
  const half = step / 2
  let lo = Math.max(lower, clean(Math.floor(bottom / half) * half))
  let hi = Math.min(upper, clean(Math.ceil(top / half) * half))
  if (hi - lo < 1e-9) {
    lo = bottom - step
    hi = top + step
  }
  return { lo, hi, step: niceStep(hi - lo) }
}

/** The groups of a partition, top group first, from cuts into the scores. */
function groupsFromCuts(scores: number[], cuts: number[]): Group[] {
  const bounds = [0, ...cuts, scores.length]
  return bounds.slice(0, -1).map((start, index) => ({
    hi: scores[start],
    lo: scores[bounds[index + 1] - 1],
  }))
}

/**
 * Left edge and width of the box around each group. A box reaches a little
 * past its outer dots, but never past half the space to the next group, so
 * two close groups never overlap.
 */
function boxSpans(groups: Group[], xOf: (value: number) => number, radius: number) {
  const pad = radius + 5
  const order = groups.map((_, index) => index).sort((a, b) => groups[a].lo - groups[b].lo)
  const spans = new Array<{ left: number; width: number }>(groups.length)
  order.forEach((index, rank) => {
    const group = groups[index]
    const x0 = xOf(group.lo)
    const x1 = xOf(group.hi)
    const below = rank > 0 ? groups[order[rank - 1]] : null
    const above = rank < order.length - 1 ? groups[order[rank + 1]] : null
    const padLeft = below ? Math.max(1, Math.min(pad, (x0 - xOf(below.hi)) / 2 - 1.5)) : pad
    const padRight = above ? Math.max(1, Math.min(pad, (xOf(above.lo) - x1) / 2 - 1.5)) : pad
    spans[index] = { left: x0 - padLeft, width: x1 - x0 + padLeft + padRight }
  })
  return spans
}

/** Keep `count` nodes, reusing the ones there so their moves can animate. */
function syncChildren<T extends HTMLElement>(
  existing: T[],
  count: number,
  make: () => T,
  insert: (node: T) => void,
): T[] {
  while (existing.length > count) existing.pop()!.remove()
  while (existing.length < count) {
    const node = make()
    insert(node)
    existing.push(node)
  }
  return existing
}

export function createStepsFigure(section: HTMLElement) {
  const figure = section.querySelector<HTMLElement>('.steps-figure')!
  const dotsPath = section.querySelector<SVGPathElement>('#stepsDots')!
  const overline = section.querySelector<HTMLElement>('.steps-overline')!
  const heading = section.querySelector<HTMLElement>('.steps-title')!
  const chips = [...section.querySelectorAll<HTMLButtonElement>('.steps-chip')]
  const replay = section.querySelector<HTMLButtonElement>('.steps-replay')!
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)')

  let model: Model | null = null
  let timers: number[] = []
  let autoplayPending = false
  let finalLetters: HTMLElement[] = []
  let finalBoxes: HTMLElement[] = []
  let finalSkips: HTMLElement[] = []

  function clearTimers() {
    timers.forEach((timer) => window.clearTimeout(timer))
    timers = []
  }

  function at(ms: number, action: () => void) {
    timers.push(window.setTimeout(action, ms))
  }

  // --- Building the rows ----------------------------------------------------

  function makeRow(kind: RowKind) {
    const row = element('div', 'steps-row')
    row.dataset.kind = kind
    row.setAttribute('aria-hidden', 'true')
    return row
  }

  function makeLabel(row: HTMLElement, main: (Node | string)[], sub: (Node | string)[], tone = '') {
    const label = element('div', 'steps-label')
    const mainLine = element('p', 'steps-label-main')
    mainLine.append(...main)
    const subLine = element('p', 'steps-label-sub')
    subLine.append(...sub)
    if (tone) subLine.dataset.tone = tone
    label.append(mainLine, subLine)
    row.appendChild(label)
    return { mainLine, subLine }
  }

  function makePlot(row: HTMLElement, withLine = true) {
    const plot = element('div', 'steps-plot')
    if (withLine) plot.appendChild(element('div', 'steps-line'))
    row.appendChild(plot)
    return plot
  }

  function strong(text: string) {
    return element('strong', '', text)
  }

  /** The shared layer of every score, drawn once in <defs> and reused per row. */
  function dotsLayer() {
    const svg = document.createElementNS(SVG_NS, 'svg')
    svg.setAttribute('class', 'steps-dots')
    svg.setAttribute('aria-hidden', 'true')
    const use = document.createElementNS(SVG_NS, 'use')
    use.setAttribute('href', '#stepsDots')
    svg.appendChild(use)
    return svg
  }

  function buildPrepRow(input: StepsInput) {
    const { steps, scores } = input
    const row = makeRow('prep')
    const scale = steps.decimals > 0 ? `×${(10 ** steps.decimals).toLocaleString()}` : 'จำนวนเต็ม'
    // The caption builds up with the phases: scale, then sorted, then distinct.
    const parts = [scale, ' · เรียง', ` · ${steps.n_distinct.toLocaleString()} ค่าไม่ซ้ำ`]
      .map((text, index) => {
        const part = element('span', 'steps-part', text)
        part.dataset.part = String(index + 1)
        return part
      })
    makeLabel(row, [strong('ขั้นที่ 1–3'), ' เตรียมข้อมูล'], parts)
    row.title = [
      `ขั้นที่ 1 แปลงเป็นจำนวนเต็ม (${scale}) และเรียงจากมากไปน้อย`,
      `ขั้นที่ 2 ค่าที่เท่ากันอยู่ด้วยกัน เหลือ ${steps.n_distinct.toLocaleString()} ค่าไม่ซ้ำ`,
      `ขั้นที่ 3 ตรวจ 2n′ + 1 = ${2 * steps.n_distinct + 1} ≥ |L| = ${input.labelBudget}`,
    ].join('\n')

    const plot = makePlot(row)
    let dots: SVGCircleElement[] | null = null
    if (scores.length <= MAX_ANIMATED_DOTS) {
      const svg = document.createElementNS(SVG_NS, 'svg')
      svg.setAttribute('class', 'steps-dots')
      svg.setAttribute('aria-hidden', 'true')
      // Steps 1–3 move each dot: scattered, then onto the line top score
      // first (sorted, descending), then stacked with its equals.
      row.style.setProperty('--stagger', `${Math.min(3, 480 / scores.length).toFixed(2)}ms`)
      dots = scores.map((_, index) => {
        const dot = document.createElementNS(SVG_NS, 'circle')
        dot.setAttribute('class', 'steps-dot')
        dot.setAttribute('cx', '0')
        dot.setAttribute('cy', String(PLOT_H / 2))
        dot.style.setProperty('--kd', String(index))
        dot.style.setProperty('--kr', String(Math.floor(noise(index + 7) * scores.length)))
        svg.appendChild(dot)
        return dot
      })
      plot.appendChild(svg)
    } else {
      plot.appendChild(dotsLayer())
    }
    row.dataset.phase = 'none'
    return { row, dots }
  }

  function buildPartitionRow(item: StepPartition, kind: 'fail' | 'pass' | 'best') {
    const row = makeRow(kind)
    const theta = `θ ${item.theta}`
    const Theta = `Θ ${item.Theta}`
    const verdict = kind === 'fail'
      ? `ไม่ผ่าน ${theta} > ${Theta}`
      : `ผ่าน ${theta} ≤ ${Theta}${kind === 'best' ? ' · สูงสุด' : ''}`
    makeLabel(
      row,
      [strong(`ขั้นที่ 4 · N = ${item.N}`), ` · Ω′ ${formatOmega(item.omega_prime ?? 0)}`],
      [verdict],
      kind,
    )
    if (kind === 'fail') {
      row.title = `การแบ่งที่ Ω′ สูงสุดของ N = ${item.N} เมื่อไม่ใช้กติกา θ ≤ Θ: `
        + `ทุกการแบ่งที่มี ${item.N} กลุ่มไม่ผ่านกติกา`
    } else if (kind === 'best') {
      row.title = `Ω′ สูงสุดในบรรดา N ที่ผ่าน θ ≤ Θ: DP-CPD ใช้ N = ${item.N}`
    }
    const plot = makePlot(row)
    const cuts = item.cuts ?? []
    const boxes = Array.from({ length: cuts.length + 1 }, (_, index) => {
      const box = element('div', 'steps-box')
      box.style.setProperty('--i', String(index))
      plot.appendChild(box)
      return box
    })
    plot.appendChild(dotsLayer())
    return { row, kind, N: item.N, cuts, boxes } satisfies PartitionRow
  }

  function buildNote(text: string) {
    const row = makeRow('note')
    row.appendChild(element('p', 'steps-note-text', text))
    return row
  }

  function rangeText(values: number[]) {
    const low = Math.min(...values)
    const high = Math.max(...values)
    return low === high ? formatOmega(low) : `${formatOmega(low)}–${formatOmega(high)}`
  }

  function nRange(first: number, last: number) {
    return first === last ? `N = ${first}` : `N = ${first} ถึง ${last}`
  }

  /**
   * Step 4 in reading order. Every N that passes gets a row. Of a run of N
   * that fail, the first gets a row (when its partition was searched) and the
   * rest one line, as do the N with more groups than distinct scores.
   */
  function buildStepRows(input: StepsInput) {
    const perN = input.steps.per_n
    const rows: HTMLElement[] = []
    const partitions: PartitionRow[] = []
    let index = 0
    while (index < perN.length) {
      const item = perN[index]
      if (!item.possible) {
        let end = index
        while (end + 1 < perN.length && !perN[end + 1].possible) end += 1
        rows.push(buildNote(
          `${nRange(item.N, perN[end].N)} มีกลุ่มมากกว่าจำนวนค่าที่ไม่ซ้ำ `
          + `(n′ = ${input.steps.n_distinct}) จึงแบ่งไม่ได้`,
        ))
        index = end + 1
        continue
      }
      if (item.allowed) {
        const partition = buildPartitionRow(item, item.N === input.chosenN ? 'best' : 'pass')
        partitions.push(partition)
        rows.push(partition.row)
        index += 1
        continue
      }
      let end = index
      while (end + 1 < perN.length && perN[end + 1].possible && !perN[end + 1].allowed) end += 1
      let rest = perN.slice(index, end + 1)
      if (item.cuts) {
        const partition = buildPartitionRow(item, 'fail')
        partitions.push(partition)
        rows.push(partition.row)
        rest = rest.slice(1)
      }
      if (rest.length) {
        const omegas = rest.flatMap((other) => (other.omega_prime === null ? [] : [other.omega_prime]))
        const tail = omegas.length === rest.length
          ? ` (Ω′ สูงสุดเมื่อไม่ใช้กติกา ${rangeText(omegas)})`
          : ' (ไม่ได้ค้นการแบ่งเมื่อไม่ใช้กติกา เพราะ DP-CPD ใช้เวลานาน)'
        rows.push(buildNote(
          `${nRange(rest[0].N, rest[rest.length - 1].N)} ไม่ผ่านกติกา`
          + `${item.cuts ? 'เช่นเดียวกัน' : ' θ ≤ Θ'}${tail}`,
        ))
      }
      index = end + 1
    }
    return { rows, partitions }
  }

  function buildFinalRow() {
    const row = makeRow('final')
    const { subLine } = makeLabel(row, [strong('ขั้นที่ 5'), ' ให้ระดับ'], [], 'best')
    subLine.classList.add('steps-final-sub')
    const plot = makePlot(row)
    plot.classList.add('steps-final-plot')
    plot.appendChild(dotsLayer())
    return row
  }

  function buildAxisRow() {
    const row = makeRow('axis')
    row.appendChild(element('div'))
    const plot = makePlot(row, false)
    plot.classList.add('steps-axis-plot')
    return row
  }

  // --- Layout ---------------------------------------------------------------

  function finalText(input: StepsInput, final: StepsFinal) {
    const theta = input.labelBudget - final.N
    const skipped = final.rows.flatMap((row) => (row.skipped ? [row] : []))
    const text = theta === 0 || skipped.length === 0
      ? `θ = 0 → ใช้ครบทุกระดับ`
      : `θ = ${theta} → เว้น ${skipped.map((row) => (
        // "ระหว่าง B กับ C (δ2)" already says where; the edges need "ที่".
        row.gap_name.startsWith('ระหว่าง') ? `${row.grade} ${row.gap_name}` : `${row.grade} ที่${row.gap_name}`
      )).join(', ')}`
    return final.count > 1 ? `${text} · แบบที่ ${final.option}/${final.count}` : text
  }

  function layoutFinal(
    xOf: (value: number) => number,
    radius: number,
    domain: { lo: number; hi: number },
    width: number,
  ) {
    if (!model) return
    const { final, finalRow } = model
    const plot = finalRow.querySelector<HTMLElement>('.steps-plot')!
    const dots = plot.querySelector('.steps-dots')!
    finalRow.querySelector('.steps-final-sub')!.textContent = finalText(model.input, final)

    const graded = final.rows.flatMap((row) => (row.skipped ? [] : [row]))
    const spans = boxSpans(graded.map((row) => ({ hi: row.max, lo: row.min })), xOf, radius)
    // Boxes and gaps go under the dots; letters on top.
    const underDots = (node: HTMLElement) => plot.insertBefore(node, dots)
    finalBoxes = syncChildren(finalBoxes, graded.length, () => element('div', 'steps-box'), underDots)
    finalBoxes.forEach((box, index) => {
      box.style.left = `${spans[index].left.toFixed(2)}px`
      box.style.width = `${spans[index].width.toFixed(2)}px`
    })

    // A grade left unused is drawn in its gap when that gap is on the plot
    // and wide enough to read; otherwise only the label names it.
    const margin = radius + 7
    const skips = final.rows.flatMap((row) => {
      if (!row.skipped) return []
      const low = Math.max(row.gap_low, domain.lo)
      const high = Math.min(row.gap_high, domain.hi)
      const left = Math.max(0, xOf(low) + margin)
      const right = Math.min(width, xOf(high) - margin)
      return right - left >= 10 ? [{ row, left, right }] : []
    })
    finalSkips = syncChildren(finalSkips, skips.length, () => element('div', 'steps-skip'), underDots)
    finalSkips.forEach((skip, index) => {
      skip.style.left = `${skips[index].left.toFixed(2)}px`
      skip.style.width = `${(skips[index].right - skips[index].left).toFixed(2)}px`
    })

    const labels = [
      ...graded.map((row, index) => ({
        grade: row.grade,
        count: String(row.amount),
        center: spans[index].left + spans[index].width / 2,
        tone: '',
      })),
      ...skips.map((skip) => ({
        grade: skip.row.grade,
        count: 'เว้น',
        center: (skip.left + skip.right) / 2,
        tone: 'skip',
      })),
    ]
    finalLetters = syncChildren(
      finalLetters, labels.length, () => element('span', 'steps-letter'), (node) => plot.appendChild(node),
    )
    finalLetters.forEach((letter, index) => {
      const label = labels[index]
      const mark = element('b', '', label.grade)
      letter.replaceChildren(mark, ` ${label.count}`)
      letter.dataset.tone = label.tone
      letter.style.left = `${label.center.toFixed(2)}px`
    })

    // Two tiers: a label that would touch the one before it on the same tier
    // moves up. Read every width first, then place, to lay out only once.
    const widths = finalLetters.map((letter) => letter.offsetWidth)
    const order = labels.map((_, index) => index).sort((a, b) => labels[a].center - labels[b].center)
    const tierEnd = [-Infinity, -Infinity]
    order.forEach((index) => {
      const half = widths[index] / 2
      const left = labels[index].center - half
      const tier = left >= tierEnd[0] + 6 ? 0 : 1
      tierEnd[tier] = labels[index].center + half
      finalLetters[index].dataset.tier = String(tier)
      finalLetters[index].style.setProperty('--i', String(order.indexOf(index)))
    })
  }

  function layoutAxis(xOf: (value: number) => number, domain: { lo: number; hi: number; step: number }) {
    if (!model) return
    const plot = model.axisRow.querySelector<HTMLElement>('.steps-plot')!
    const { lo, hi, step } = domain
    const ticks: number[] = []
    for (let value = Math.ceil(lo / step - 1e-9) * step; value <= hi + 1e-9; value += step) {
      ticks.push(clean(value))
    }
    if (!ticks.length || ticks[0] - lo >= 0.35 * step) ticks.unshift(clean(lo))
    if (hi - ticks[ticks.length - 1] >= 0.35 * step) ticks.push(clean(hi))
    plot.replaceChildren(...ticks.map((value) => {
      const tick = element('span', 'steps-tick', String(value))
      tick.style.left = `${xOf(value).toFixed(2)}px`
      return tick
    }))
  }

  function layout() {
    if (!model) return
    const plot = model.prepRow.querySelector<HTMLElement>('.steps-plot')!
    const width = plot.clientWidth
    if (!width) return
    model.width = width
    const { scores, steps } = model.input
    const domain = scoreDomain(scores, steps.lower_bound, steps.upper_bound)
    const xOf = (value: number) =>
      EDGE_PAD + ((value - domain.lo) / (domain.hi - domain.lo)) * (width - 2 * EDGE_PAD)
    const count = scores.length
    const radius = count <= 300 ? 2.6 : count <= 800 ? 2.1 : 1.6
    const spacing = 2 * radius + 0.8
    const limit = BOX_H / 2 - radius - 2.5
    const xs = scores.map(xOf)
    const ys = beeswarm(xs, spacing, limit)
    const mid = PLOT_H / 2

    let path = ''
    xs.forEach((x, index) => {
      path += `M${(x - radius).toFixed(2)} ${(mid + ys[index]).toFixed(2)}`
        + `a${radius} ${radius} 0 1 0 ${2 * radius} 0a${radius} ${radius} 0 1 0 ${-2 * radius} 0`
    })
    dotsPath.setAttribute('d', path)

    model.prepDots?.forEach((dot, index) => {
      dot.setAttribute('r', String(radius))
      dot.style.setProperty('--x', xs[index].toFixed(2))
      dot.style.setProperty('--ys', ys[index].toFixed(2))
      dot.style.setProperty('--yc', ((noise(index) - 0.5) * 2 * (limit + 4)).toFixed(2))
    })

    model.partitions.forEach((partition) => {
      const spans = boxSpans(groupsFromCuts(scores, partition.cuts), xOf, radius)
      partition.boxes.forEach((box, index) => {
        box.style.left = `${spans[index].left.toFixed(2)}px`
        box.style.width = `${spans[index].width.toFixed(2)}px`
      })
    })

    layoutFinal(xOf, radius, domain, width)
    layoutAxis(xOf, domain)

    // Step 5 slides down from the row of the N it uses.
    const source = model.partitions.find((partition) => partition.N === model!.final.N)
    const from = source ? source.row.offsetTop - model.finalRow.offsetTop : -40
    model.finalRow.style.setProperty('--enter', `${from}px`)
  }

  let layoutFrame = 0
  const resizeObserver = new ResizeObserver(() => {
    if (!model) return
    const width = model.prepRow.querySelector<HTMLElement>('.steps-plot')!.clientWidth
    if (!width || width === model.width) return
    window.cancelAnimationFrame(layoutFrame)
    layoutFrame = window.requestAnimationFrame(() => {
      // Geometry jumps to the new width; reveals in flight keep going.
      section.classList.add('is-relayout')
      layout()
      void section.offsetWidth
      section.classList.remove('is-relayout')
    })
  })
  resizeObserver.observe(figure)

  // --- Revealing the steps ----------------------------------------------------

  function setPhase(phase: Phase) {
    if (model) model.prepRow.dataset.phase = phase
  }

  function showRow(row: HTMLElement, delay: number) {
    row.style.setProperty('--d', `${Math.round(delay)}ms`)
    row.classList.add('is-shown')
    row.removeAttribute('aria-hidden')
  }

  function hideRow(row: HTMLElement) {
    row.style.setProperty('--d', '0ms')
    row.classList.remove('is-shown')
    row.setAttribute('aria-hidden', 'true')
  }

  function setChips(current: Stage) {
    chips.forEach((chip) => {
      const chipStage = Number(chip.dataset.stage)
      chip.dataset.state = chipStage < current ? 'done' : chipStage === current ? 'current' : 'todo'
      chip.setAttribute('aria-pressed', String(chipStage === current))
    })
  }

  /**
   * Show every step up to `target`. What is already on screen stays; what is
   * new comes in one step after another; what is past `target` leaves.
   */
  function goTo(target: Stage, animate: boolean) {
    if (!model) return
    clearTimers()
    if (!model.width) layout()
    const instant = !animate || reduceMotion.matches
    section.classList.toggle('is-instant', instant)

    let clock = 0
    const chipAt: [number, Stage][] = []

    if (target >= 1) {
      if (!model.prepRow.classList.contains('is-shown')) {
        showRow(model.prepRow, 0)
        showRow(model.axisRow, 0)
        chipAt.push([0, 1])
        if (instant) {
          setPhase('stack')
        } else {
          setPhase('cloud')
          at(PHASE_LINE_AT, () => setPhase('line'))
          at(PHASE_STACK_AT, () => setPhase('stack'))
          clock = PREP_DONE_AT
        }
      }
    } else {
      hideRow(model.prepRow)
      hideRow(model.axisRow)
      setPhase('none')
    }

    if (target >= 2) {
      let started = false
      model.stepRows.forEach((row) => {
        if (row.classList.contains('is-shown')) return
        if (!started) {
          chipAt.push([clock, 2])
          started = true
        }
        showRow(row, instant ? 0 : clock)
        if (!instant) clock += row.dataset.kind === 'note' ? NOTE_EVERY : ROW_EVERY
      })
    } else {
      model.stepRows.forEach(hideRow)
    }

    if (target >= 3) {
      if (!model.finalRow.classList.contains('is-shown')) {
        // After the last step-4 row has settled, or at once when it already had.
        const start = instant || clock === 0 ? 0 : clock + FINAL_LEAD - ROW_EVERY / 2
        chipAt.push([start, 3])
        showRow(model.finalRow, start)
      }
    } else {
      hideRow(model.finalRow)
    }

    if (instant || chipAt.length === 0) {
      setChips(target)
    } else {
      chipAt.forEach(([time, chipStage]) => {
        if (time <= 0) setChips(chipStage)
        else at(time, () => setChips(chipStage))
      })
    }

    if (instant) {
      void section.offsetWidth
      window.requestAnimationFrame(() => section.classList.remove('is-instant'))
    }
  }

  function play() {
    if (!model) return
    autoplayPending = false
    goTo(0, false)
    window.requestAnimationFrame(() => window.requestAnimationFrame(() => goTo(3, true)))
  }

  chips.forEach((chip) => {
    chip.addEventListener('click', () => {
      autoplayPending = false
      goTo(Number(chip.dataset.stage) as Stage, true)
    })
  })
  replay.addEventListener('click', play)

  // Plays once, the first time the figure is on screen after a run.
  const visibility = new IntersectionObserver((entries) => {
    if (!autoplayPending || !entries.some((entry) => entry.isIntersecting)) return
    autoplayPending = false
    if (reduceMotion.matches) goTo(3, false)
    else play()
  }, { threshold: 0.25 })

  // --- Public ---------------------------------------------------------------

  function load(input: StepsInput | null, final: StepsFinal) {
    clearTimers()
    figure.replaceChildren()
    finalLetters = []
    finalBoxes = []
    finalSkips = []
    model = null
    setChips(0)
    section.classList.toggle('hidden', input === null || input.scores.length === 0)
    if (!input || input.scores.length === 0) return

    const count = input.scores.length.toLocaleString()
    overline.textContent = `ขั้นตอนของ DP-CPD · |L| = ${input.labelBudget}`
    heading.textContent = `จาก ${count} ค่า สู่การแบ่งกลุ่มที่ Ω′ สูงสุด`

    const prep = buildPrepRow(input)
    const { rows, partitions } = buildStepRows(input)
    const finalRow = buildFinalRow()
    const axisRow = buildAxisRow()
    figure.append(prep.row, ...rows, finalRow, axisRow)
    model = {
      input,
      final,
      prepRow: prep.row,
      prepDots: prep.dots,
      stepRows: rows,
      partitions,
      finalRow,
      axisRow,
      width: 0,
    }
    layout()
    autoplayPending = true
    visibility.unobserve(figure)
    visibility.observe(figure)
  }

  /** The tie pager switched the grading: step 5 moves to it. */
  function setFinal(final: StepsFinal) {
    if (!model) return
    model.final = final
    // New letters of a row already on screen come in at once, not after the
    // delay of the first reveal.
    if (model.finalRow.classList.contains('is-shown')) {
      model.finalRow.style.setProperty('--d', '-600ms')
    }
    if (model.width) layout()
  }

  function clear() {
    clearTimers()
    autoplayPending = false
    model = null
    figure.replaceChildren()
    section.classList.add('hidden')
  }

  return { load, setFinal, clear }
}
