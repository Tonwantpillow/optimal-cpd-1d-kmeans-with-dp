import { useEffect, useRef } from 'react'
import type { CalculationLogEvent, RunStatus } from './types'

interface ExecutionLogProps {
  elapsedMs: number
  logs: CalculationLogEvent[]
  onClear: () => void
  onClose: () => void
  onOpen: () => void
  open: boolean
  status: RunStatus
  statusText: string
}

export function formatElapsed(milliseconds: number) {
  return milliseconds >= 1000
    ? `${(milliseconds / 1000).toFixed(2)} s`
    : `${milliseconds.toFixed(1)} ms`
}

export default function ExecutionLog({
  elapsedMs,
  logs,
  onClear,
  onClose,
  onOpen,
  open,
  status,
  statusText,
}: ExecutionLogProps) {
  const bodyRef = useRef<HTMLDivElement>(null)
  const toggleRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (logs.length > 0) {
      bodyRef.current?.scrollTo({
        top: bodyRef.current.scrollHeight,
        behavior: 'smooth',
      })
    }
  }, [logs])

  useEffect(() => {
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && open) {
        onClose()
        requestAnimationFrame(() => toggleRef.current?.focus({ preventScroll: true }))
      }
    }
    document.addEventListener('keydown', closeOnEscape)
    return () => document.removeEventListener('keydown', closeOnEscape)
  }, [onClose, open])

  return (
    <>
      <button
        ref={toggleRef}
        type="button"
        className="log-panel-toggle"
        aria-controls="executionLogPanel"
        aria-expanded={open}
        onClick={onOpen}
      >
        <span className="log-toggle-icon" aria-hidden="true">›_</span>
        <span>Execution log</span>
        <span className="log-count">{logs.length}</span>
      </button>

      <aside
        className="execution-log-panel"
        id="executionLogPanel"
        aria-label="Calculation execution log"
        aria-hidden={!open}
        data-open={open}
      >
        <header className="log-panel-header">
          <div className="log-panel-heading">
            <span className="log-terminal-icon" aria-hidden="true">›_</span>
            <div>
              <h2>Execution flow</h2>
              <p>ขั้นตอนการประมวลผลแบบเรียลไทม์</p>
            </div>
          </div>
          <button type="button" className="log-close-button" onClick={onClose} aria-label="ปิด execution log">×</button>
        </header>

        <div className="log-toolbar">
          <div className="log-run-status" data-status={status} role="status" aria-live="polite">
            <span className="log-status-dot" aria-hidden="true" />
            <span>{statusText}</span>
          </div>
          <button type="button" className="log-clear-button" onClick={onClear}>ล้าง log</button>
        </div>

        <div className={`log-panel-body${logs.length ? ' has-logs' : ''}`} ref={bodyRef}>
          <div className="log-empty-state">
            <span aria-hidden="true">{'{ }'}</span>
            <strong>ยังไม่มี execution log</strong>
            <p>เมื่อเริ่มคำนวณ ระบบจะแสดงการอ่านไฟล์ การเลือกข้อมูล และผลของแต่ละอัลกอริทึมที่นี่</p>
          </div>
          <ol className="log-timeline" aria-live="polite">
            {logs.map((entry, index) => (
              <li
                className="log-entry"
                data-level={entry.level}
                data-trace={entry.trace}
                data-anchor={entry.anchor || undefined}
                id={`log-step-${entry.step}-${index}`}
                key={`${entry.step}-${index}-${entry.title}`}
              >
                <span className="log-step-marker" aria-hidden="true">
                  {entry.level === 'complete' || entry.level === 'success'
                    ? '✓'
                    : entry.level === 'error'
                      ? '!'
                      : String(entry.step).padStart(2, '0')}
                </span>
                <div className="log-entry-content">
                  <div className="log-entry-heading">
                    <span className="log-entry-title">{entry.title}</span>
                    <span className="log-entry-time">+{formatElapsed(entry.elapsed_ms)}</span>
                  </div>
                  <p className="log-entry-detail">{entry.detail}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>

        <footer className="log-panel-footer">
          <span>CPD service trace</span>
          <span>{formatElapsed(elapsedMs)}</span>
        </footer>
      </aside>
    </>
  )
}
