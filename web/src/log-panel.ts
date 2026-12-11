/**
 * The execution log drawer: every step of a run with its time, so each number
 * on the results page can be traced back to how it was computed.
 */
import type { CalculationLogEvent, RunStatus } from './types'
import { formatElapsed } from './ui'

export type LogEntry = Omit<CalculationLogEvent, 'type'>

/** `isRunning` says whether a run is going on: clearing the log then keeps its status. */
export function createLogPanel(isRunning: () => boolean) {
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

  function setOpen(open: boolean) {
    document.body.classList.toggle('log-panel-open', open)
    logPanel.setAttribute('aria-hidden', String(!open))
    logPanelToggle.setAttribute('aria-expanded', String(open))
  }

  function setStatus(status: RunStatus, text: string) {
    logRunStatus.dataset.status = status
    logStatusText.textContent = text
  }

  function append(entry: LogEntry) {
    logEntryCount += 1
    latestElapsedMs = Math.max(latestElapsedMs, entry.elapsed_ms)
    logPanelBody.classList.add('has-logs')
    logCount.textContent = String(logEntryCount)
    logElapsed.textContent = formatElapsed(latestElapsedMs)

    const item = document.createElement('li')
    item.className = 'log-entry'
    item.dataset.level = entry.level
    item.id = `log-step-${entry.step}`
    // Where the results page's link to the log lands.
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

  /** An entry of the page itself, numbered after the last one, at the latest time. */
  function appendLocal(level: LogEntry['level'], title: string, detail: string) {
    append({ step: logEntryCount + 1, level, title, detail, elapsed_ms: latestElapsedMs })
  }

  function appendError(message: string, elapsedMs: number) {
    append({
      step: logEntryCount + 1,
      level: 'error',
      title: 'การประมวลผลล้มเหลว',
      detail: message,
      elapsed_ms: elapsedMs,
    })
  }

  function clear(resetStatus = true) {
    logTimeline.replaceChildren()
    logEntryCount = 0
    latestElapsedMs = 0
    logCount.textContent = '0'
    logElapsed.textContent = '0.0 ms'
    logPanelBody.classList.remove('has-logs')
    if (resetStatus) {
      setStatus('idle', 'พร้อมเริ่มทำงาน')
    }
  }

  /** Open the drawer at the entry the results page links to, and flash it. */
  function jumpTo() {
    setOpen(true)
    const target = logTimeline.querySelector<HTMLElement>('[data-anchor="true"]')
    if (!target) return
    requestAnimationFrame(() => {
      target.scrollIntoView({ block: 'center', behavior: 'smooth' })
      target.classList.remove('log-entry-flash')
      void target.offsetWidth
      target.classList.add('log-entry-flash')
    })
  }

  function endsWithError() {
    return logTimeline.lastElementChild?.getAttribute('data-level') === 'error'
  }

  logPanelToggle.addEventListener('click', () =>
    setOpen(!document.body.classList.contains('log-panel-open')),
  )
  logPanelClose.addEventListener('click', () => setOpen(false))
  logClearButton.addEventListener('click', () => clear(!isRunning()))
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && document.body.classList.contains('log-panel-open')) {
      setOpen(false)
      logPanelToggle.focus({ preventScroll: true })
    }
  })

  return {
    setOpen,
    setStatus,
    append,
    appendLocal,
    appendError,
    clear,
    jumpTo,
    endsWithError,
    /** The latest time any entry reported. */
    latestElapsedMs: () => latestElapsedMs,
  }
}
