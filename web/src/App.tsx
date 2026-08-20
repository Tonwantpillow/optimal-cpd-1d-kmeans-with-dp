import { Button, Card, Chip, Input, Spinner, Table } from '@heroui/react'
import {
  AlertTriangle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock3,
  Copy,
  Database,
  Download,
  FileSpreadsheet,
  Info,
  Play,
  RotateCcw,
  Search,
  SlidersHorizontal,
  Square,
  Upload,
} from 'lucide-react'
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react'
import ExecutionLog, { formatElapsed } from './ExecutionLog'
import type {
  CalculationLogEvent,
  CalculationResult,
  CalculationStreamEvent,
  PreflightResponse,
  RunNotice,
  RunStatus,
} from './types'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
const ACCEPTED_EXTENSIONS = ['.csv', '.xlsx', '.xls']
const PAGE_SIZE = 100

class StreamEventError extends Error {}

interface MessageState {
  message: string
  tone: 'error' | 'info' | 'success'
}

function readLabels(value: string) {
  const symbols = value
    .split(',')
    .map((symbol) => symbol.trim())
    .filter(Boolean)
  const duplicates = symbols.filter(
    (symbol, index) => symbols.indexOf(symbol) !== index,
  )
  const uniqueDuplicates = [...new Set(duplicates)]

  let error = ''
  if (symbols.length === 0) {
    error = 'ระบุระดับเกรดอย่างน้อย 2 ระดับ เช่น A, B, C'
  } else if (uniqueDuplicates.length > 0) {
    error = `ระดับเกรดซ้ำกัน: ${uniqueDuplicates.join(', ')}`
  } else if (symbols.length < 2) {
    error = 'ต้องมีระดับเกรดอย่างน้อย 2 ระดับ'
  }
  return { symbols, error }
}

async function readErrorDetail(response: Response) {
  try {
    const body = (await response.json()) as { detail?: string }
    if (body.detail) return body.detail
  } catch {
    // Fall back to the HTTP status below.
  }
  return `เซิร์ฟเวอร์ตอบกลับด้วย HTTP ${response.status}`
}

function buildExportPayload(format: 'csv' | 'xlsx', data: CalculationResult) {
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
      cluster_count: data.cluster_count,
      method_name: data.method_name,
      omega_prime: data.omega_prime,
      omega1: data.omega1,
      omega2: data.omega2,
      omega3: data.omega3,
      sigma: data.sigma,
      cuts: data.cuts,
      elapsed_ms: data.elapsed_ms,
      exhaustive_ran: data.exhaustive.ran,
      exhaustive_candidates: data.exhaustive.candidate_count,
      method_scores: data.method_scores,
      warnings: (data.warnings ?? []).map((notice) => notice.text),
    },
    clusters: data.clusters,
    records: data.labeled_records,
  }
}

function NoticeList({ notices }: { notices: RunNotice[] }) {
  if (notices.length === 0) return null
  return (
    <ul className="notice-list" aria-label="ข้อความแจ้งเตือน">
      {notices.map((notice, index) => (
        <li className="notice" data-level={notice.level} key={`${notice.text}-${index}`}>
          {notice.level === 'warning'
            ? <AlertTriangle aria-hidden="true" size={16} />
            : <Info aria-hidden="true" size={16} />}
          <span>{notice.text}</span>
        </li>
      ))}
    </ul>
  )
}

function App() {
  const fileInputRef = useRef<HTMLInputElement>(null)
  const preflightTokenRef = useRef(0)
  const abortRef = useRef<AbortController | null>(null)
  const cancelledRef = useRef(false)

  const [file, setFile] = useState<File | null>(null)
  const [labels, setLabels] = useState('A, B+, B, C+, C, D+, D, F')
  const [preflight, setPreflight] = useState<PreflightResponse | null>(null)
  const [preflightState, setPreflightState] = useState<'idle' | 'loading' | 'ready' | 'error'>('idle')
  const [preflightMessage, setPreflightMessage] = useState('เลือก dataset เพื่อเริ่มตรวจสอบ')
  const [forceExhaustive, setForceExhaustive] = useState(false)
  const [preflightRefresh, setPreflightRefresh] = useState(0)
  const [running, setRunning] = useState(false)
  const [dragging, setDragging] = useState(false)
  const [result, setResult] = useState<CalculationResult | null>(null)
  const [logs, setLogs] = useState<CalculationLogEvent[]>([])
  const [logOpen, setLogOpen] = useState(false)
  const [runStatus, setRunStatus] = useState<RunStatus>('idle')
  const [runStatusText, setRunStatusText] = useState('พร้อมเริ่มทำงาน')
  const [message, setMessage] = useState<MessageState | null>(null)
  const [exporting, setExporting] = useState<'csv' | 'xlsx' | null>(null)
  const [studentQuery, setStudentQuery] = useState('')
  const [studentPage, setStudentPage] = useState(1)

  const parsedLabels = useMemo(() => readLabels(labels), [labels])
  const latestElapsed = useMemo(
    () => logs.reduce((maximum, entry) => Math.max(maximum, entry.elapsed_ms), 0),
    [logs],
  )

  const appendLog = useCallback((entry: CalculationLogEvent) => {
    setLogs((current) => [...current, entry])
  }, [])

  const appendManualLog = useCallback((entry: Omit<CalculationLogEvent, 'type' | 'step'>) => {
    setLogs((current) => [
      ...current,
      { ...entry, type: 'log', step: current.length },
    ])
  }, [])

  useEffect(() => {
    const token = ++preflightTokenRef.current
    setForceExhaustive(false)
    setPreflight(null)

    if (!file) {
      setPreflightState('idle')
      setPreflightMessage('เลือก dataset เพื่อเริ่มตรวจสอบ')
      return
    }
    if (parsedLabels.error) {
      setPreflightState('error')
      setPreflightMessage('แก้ระดับเกรดก่อนตรวจสอบไฟล์')
      return
    }

    setPreflightState('loading')
    setPreflightMessage('กำลังอ่านไฟล์และประเมินต้นทุน…')
    const timer = window.setTimeout(async () => {
      const formData = new FormData()
      formData.append('file', file)
      formData.append('labels', labels)
      try {
        const response = await fetch(`${API_BASE_URL}/api/preflight`, {
          method: 'POST',
          body: formData,
        })
        if (token !== preflightTokenRef.current) return
        if (!response.ok) throw new Error(await readErrorDetail(response))
        const data = (await response.json()) as PreflightResponse
        if (token !== preflightTokenRef.current) return
        setPreflight(data)
        setPreflightState('ready')
        setPreflightMessage('พร้อมคำนวณ')
      } catch (error) {
        if (token !== preflightTokenRef.current) return
        setPreflightState('error')
        setPreflightMessage(
          error instanceof Error ? error.message : 'ตรวจสอบไฟล์ไม่สำเร็จ',
        )
      }
    }, 400)

    return () => window.clearTimeout(timer)
  }, [file, labels, parsedLabels.error, preflightRefresh])

  const acceptFile = (candidate: File | null) => {
    if (!candidate) return
    const name = candidate.name.toLowerCase()
    if (!ACCEPTED_EXTENSIONS.some((extension) => name.endsWith(extension))) {
      setMessage({
        tone: 'error',
        message: `ไฟล์ “${candidate.name}” ไม่ใช่ CSV หรือ Excel`,
      })
      return
    }
    setFile(candidate)
    setMessage(null)
    setResult(null)
    setStudentPage(1)
  }

  const clearLogs = () => {
    setLogs([])
    if (!running) {
      setRunStatus('idle')
      setRunStatusText('พร้อมเริ่มทำงาน')
    }
  }

  const readCalculationStream = async (response: Response) => {
    if (!response.body) throw new Error('เบราว์เซอร์ไม่รองรับ response streaming')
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
      if (event.type === 'log') appendLog(event)
      if (event.type === 'result') finalResult = event.data
      if (event.type === 'error') {
        appendManualLog({
          level: 'error',
          title: 'การประมวลผลล้มเหลว',
          detail: event.message,
          elapsed_ms: event.elapsed_ms,
        })
        throw new StreamEventError(event.message)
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
    if (!finalResult) throw new Error('การเชื่อมต่อสิ้นสุดก่อนที่จะได้รับผลการคำนวณ')
    return finalResult
  }

  const runCalculation = async () => {
    setMessage(null)
    if (!file) {
      setMessage({ tone: 'error', message: 'กรุณาเลือกไฟล์ก่อนคำนวณ' })
      return
    }
    if (parsedLabels.error) {
      setMessage({ tone: 'error', message: parsedLabels.error })
      return
    }
    if (!preflight) {
      setMessage({
        tone: 'info',
        message: 'รอให้ preflight ตรวจสอบไฟล์สำเร็จก่อนเริ่มคำนวณ',
      })
      return
    }

    const wantsExhaustive =
      preflight.exhaustive.mode !== 'confirm' || forceExhaustive
    const formData = new FormData()
    formData.append('file', file)
    formData.append('labels', labels)
    formData.append('force_exhaustive', String(wantsExhaustive))

    setLogs([])
    setLogOpen(true)
    setRunStatus('running')
    setRunStatusText('กำลังประมวลผล…')
    setRunning(true)
    cancelledRef.current = false
    abortRef.current = new AbortController()
    appendLog({
      type: 'log',
      step: 0,
      level: 'running',
      title: 'เตรียมส่งข้อมูลไปยัง CPD service',
      detail: `POST /api/calculate/stream · ${file.name}`,
      elapsed_ms: 0,
    })

    try {
      const response = await fetch(`${API_BASE_URL}/api/calculate/stream`, {
        method: 'POST',
        body: formData,
        signal: abortRef.current.signal,
      })
      if (!response.ok) throw new Error(await readErrorDetail(response))
      const data = await readCalculationStream(response)
      setResult(data)
      setStudentPage(1)
      setRunStatus('complete')
      setRunStatusText('ประมวลผลสำเร็จ')
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } catch (error) {
      if (cancelledRef.current) {
        setRunStatus('idle')
        setRunStatusText('ยกเลิกแล้ว')
        setMessage({
          tone: 'info',
          message: 'ยกเลิกการคำนวณแล้ว ข้อมูลที่กรอกไว้ยังอยู่',
        })
      } else {
        const detail = error instanceof Error ? error.message : 'เกิดข้อผิดพลาดจากเซิร์ฟเวอร์'
        if (!(error instanceof StreamEventError)) {
          appendManualLog({
            level: 'error',
            title: 'การประมวลผลล้มเหลว',
            detail,
            elapsed_ms: latestElapsed,
          })
        }
        setRunStatus('error')
        setRunStatusText('ประมวลผลไม่สำเร็จ')
        setMessage({ tone: 'error', message: detail })
      }
    } finally {
      abortRef.current = null
      setRunning(false)
    }
  }

  const cancelCalculation = () => {
    if (!abortRef.current) return
    cancelledRef.current = true
    abortRef.current.abort()
    appendManualLog({
      level: 'warning',
      title: 'ผู้ใช้ยกเลิกการคำนวณ',
      detail: 'ปิดการเชื่อมต่อ stream — เซิร์ฟเวอร์จะหยุดค้นหาภายในไม่กี่มิลลิวินาที',
      elapsed_ms: latestElapsed,
    })
  }

  const jumpToTrace = (trace: string) => {
    setLogOpen(true)
    window.setTimeout(() => {
      const escaped = CSS.escape(trace)
      const target = document.querySelector<HTMLElement>(
        `[data-trace="${escaped}"][data-anchor="true"]`,
      ) ?? document.querySelector<HTMLElement>(`[data-trace="${escaped}"]`)
      if (!target) return
      target.scrollIntoView({ block: 'center', behavior: 'smooth' })
      target.classList.remove('log-entry-flash')
      void target.offsetWidth
      target.classList.add('log-entry-flash')
    }, 300)
  }

  const downloadExport = async (format: 'csv' | 'xlsx') => {
    if (!result) return
    setExporting(format)
    setMessage({ tone: 'info', message: 'กำลังสร้างไฟล์…' })
    try {
      const response = await fetch(`${API_BASE_URL}/api/export`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(buildExportPayload(format, result)),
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
      setMessage({ tone: 'success', message: `บันทึกไฟล์ ${filename} แล้ว` })
    } catch (error) {
      setMessage({
        tone: 'error',
        message: error instanceof Error ? `ส่งออกไม่สำเร็จ: ${error.message}` : 'ส่งออกไม่สำเร็จ',
      })
    } finally {
      setExporting(null)
    }
  }

  const copyRecords = async () => {
    if (!result) return
    const rows = result.labeled_records.map(
      (record, index) => `${index + 1}\t${record.score}\t${record.label}`,
    )
    try {
      await navigator.clipboard.writeText(['rank\tscore\tgrade', ...rows].join('\n'))
      setMessage({
        tone: 'success',
        message: `คัดลอก ${rows.length.toLocaleString()} แถวแล้ว`,
      })
    } catch {
      setMessage({
        tone: 'error',
        message: 'เบราว์เซอร์ไม่อนุญาตให้เข้าถึงคลิปบอร์ด ใช้ปุ่มดาวน์โหลดแทน',
      })
    }
  }

  const filteredRecords = useMemo(() => {
    if (!result) return []
    const query = studentQuery.trim().toLowerCase()
    if (!query) return result.labeled_records
    return result.labeled_records.filter(
      (record, index) =>
        String(index + 1).includes(query)
        || record.label.toLowerCase().includes(query)
        || String(record.score).includes(query),
    )
  }, [result, studentQuery])
  const pageCount = Math.max(1, Math.ceil(filteredRecords.length / PAGE_SIZE))
  const page = Math.min(studentPage, pageCount)
  const pageRecords = filteredRecords.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE)

  const preflightColor = preflightState === 'ready'
    ? 'success'
    : preflightState === 'error'
      ? 'danger'
      : preflightState === 'loading'
        ? 'warning'
        : 'default'

  return (
    <div className={`app-shell${logOpen ? ' log-open' : ''}`}>
      <header className="app-header">
        <div className="brand-mark" aria-hidden="true"><Database size={18} /></div>
        <h1>Optimal CPD using 1D-Kmeans with Dynamic Programming</h1>
        <div className="header-actions">
          {result && (
            <>
              <Button size="sm" variant="outline" onPress={() => void downloadExport('csv')} isDisabled={exporting !== null}>
                <Download size={15} /> CSV
              </Button>
              <Button size="sm" variant="outline" onPress={() => void downloadExport('xlsx')} isDisabled={exporting !== null}>
                <Download size={15} /> XLSX
              </Button>
            </>
          )}
        </div>
      </header>

      <main className="workspace">
        <Card className="run-context-card" variant="secondary">
          <Card.Content className="run-context-strip">
            <div className="context-cell dataset-cell">
              <div className="context-label"><FileSpreadsheet size={15} /> Dataset</div>
              <input
                ref={fileInputRef}
                type="file"
                accept=".csv,.xlsx,.xls"
                className="visually-hidden"
                disabled={running}
                onChange={(event) => {
                  acceptFile(event.target.files?.[0] ?? null)
                  event.target.value = ''
                }}
              />
              <Button
                size="sm"
                variant="ghost"
                onPress={() => fileInputRef.current?.click()}
                isDisabled={running}
                className="dataset-trigger"
              >
                {file ? file.name : 'เลือกไฟล์คะแนน'}
                <ChevronRight size={15} />
              </Button>
            </div>

            <label className="context-cell labels-cell">
              <span className="context-label"><SlidersHorizontal size={15} /> ระดับเกรดคงที่</span>
              <Input
                value={labels}
                onChange={(event) => setLabels(event.target.value)}
                disabled={running}
                aria-invalid={Boolean(parsedLabels.error)}
                aria-describedby="labels-help"
                fullWidth
              />
              <span className="context-help" id="labels-help">
                |L| = {parsedLabels.symbols.length} · ระบบจะไม่ลดจำนวนเกรดเอง
              </span>
            </label>

            <div className="context-cell preflight-cell">
              <span className="context-label"><CheckCircle2 size={15} /> Preflight</span>
              <Chip color={preflightColor} size="sm" variant="soft">
                {preflightState === 'loading' && <Spinner size="sm" />}
                <Chip.Label>{preflightMessage}</Chip.Label>
              </Chip>
              {preflight && (
                <span className="context-help">
                  {preflight.n.toLocaleString()} คะแนน · {preflight.score_column} · {preflight.score_min}–{preflight.score_max}
                </span>
              )}
            </div>

            <div className="context-cell run-cell">
              {running ? (
                <Button variant="danger" onPress={cancelCalculation} fullWidth>
                  <Square size={15} /> ยกเลิก
                </Button>
              ) : (
                <Button
                  variant="primary"
                  onPress={() => void runCalculation()}
                  isDisabled={!preflight || Boolean(parsedLabels.error)}
                  fullWidth
                >
                  <Play size={16} /> เริ่มคำนวณ
                </Button>
              )}
            </div>
          </Card.Content>
        </Card>

        {(file || message) && (
          <section className="preflight-detail" aria-label="รายละเอียดก่อนคำนวณ">
            {message && (
              <div className="status-message" data-tone={message.tone} role="status">
                {message.tone === 'error' ? <AlertTriangle size={16} /> : <Info size={16} />}
                <span>{message.message}</span>
              </div>
            )}
            {parsedLabels.error && (
              <div className="status-message" data-tone="error" role="alert">
                <AlertTriangle size={16} /> <span>{parsedLabels.error}</span>
              </div>
            )}
            {preflight && (
              <>
                <div className="preflight-facts">
                  <span><strong>{preflight.rows.toLocaleString()}</strong> แถวต้นทาง</span>
                  <span><strong>{preflight.removed_rows.toLocaleString()}</strong> แถวที่ตัดออก</span>
                  <span><strong>{preflight.exhaustive.candidate_count.toLocaleString()}</strong> partitions</span>
                  <span><strong>{preflight.exhaustive.estimated_text}</strong> โดยประมาณ</span>
                </div>
                {preflight.exhaustive.mode === 'confirm' && (
                  <label className="exhaustive-confirm">
                    <input
                      type="checkbox"
                      checked={forceExhaustive}
                      onChange={(event) => setForceExhaustive(event.target.checked)}
                    />
                    รัน Exhaustive ด้วยเพื่อสร้าง ground truth ({preflight.exhaustive.estimated_text})
                  </label>
                )}
                {preflight.exhaustive.mode === 'refused' && (
                  <div className="status-message" data-tone="info">
                    <Clock3 size={16} />
                    <span>Exhaustive เกินเพดาน รอบนี้จะรันเฉพาะ DP และไม่มี ground truth</span>
                  </div>
                )}
                {!result && <NoticeList notices={preflight.warnings} />}
              </>
            )}
          </section>
        )}

        {!result ? (
          <Card
            className={`upload-stage${dragging ? ' is-dragging' : ''}`}
            variant="secondary"
            onDragEnter={(event) => { event.preventDefault(); setDragging(true) }}
            onDragOver={(event) => event.preventDefault()}
            onDragLeave={(event) => {
              event.preventDefault()
              if (event.currentTarget === event.target) setDragging(false)
            }}
            onDrop={(event) => {
              event.preventDefault()
              setDragging(false)
              acceptFile(event.dataTransfer.files?.[0] ?? null)
            }}
          >
            <Card.Content>
              <div className="upload-symbol" aria-hidden="true"><Upload size={26} /></div>
              <Card.Title>{file ? 'Dataset พร้อมตรวจสอบ' : 'เลือก dataset เพื่อเริ่มการทดลอง'}</Card.Title>
              <Card.Description>
                รองรับ CSV, XLSX และ XLS · ระบบจะตรวจหาคอลัมน์คะแนนและประเมิน exhaustive search ก่อนเริ่ม
              </Card.Description>
              <Button variant="outline" onPress={() => fileInputRef.current?.click()}>
                <FileSpreadsheet size={16} /> {file ? 'เปลี่ยนไฟล์' : 'เลือกไฟล์คะแนน'}
              </Button>
            </Card.Content>
          </Card>
        ) : (
          <Results
            result={result}
            onTrace={jumpToTrace}
            onCopy={() => void copyRecords()}
            onClearResult={() => {
              setResult(null)
              setLogs([])
              setLogOpen(false)
              setMessage(null)
              setPreflightRefresh((value) => value + 1)
            }}
            query={studentQuery}
            setQuery={(value) => { setStudentQuery(value); setStudentPage(1) }}
            page={page}
            pageCount={pageCount}
            setPage={setStudentPage}
            pageRecords={pageRecords}
            filteredCount={filteredRecords.length}
          />
        )}
      </main>

      <ExecutionLog
        elapsedMs={latestElapsed}
        logs={logs}
        onClear={clearLogs}
        onClose={() => setLogOpen(false)}
        onOpen={() => setLogOpen(true)}
        open={logOpen}
        status={runStatus}
        statusText={runStatusText}
      />
    </div>
  )
}

interface ResultsProps {
  filteredCount: number
  onClearResult: () => void
  onCopy: () => void
  onTrace: (trace: string) => void
  page: number
  pageCount: number
  pageRecords: CalculationResult['labeled_records']
  query: string
  result: CalculationResult
  setPage: (page: number) => void
  setQuery: (query: string) => void
}

function Results({
  filteredCount,
  onClearResult,
  onCopy,
  onTrace,
  page,
  pageCount,
  pageRecords,
  query,
  result,
  setPage,
  setQuery,
}: ResultsProps) {
  const methods = result.method_scores ?? []
  const ratiosDefined = Boolean(methods[0]) && methods[0].omega_prime > 0
  const methodNote = methods.length === 1
    ? 'มีวิธีเดียวในรอบนี้ จึงยังไม่ใช่การเปรียบเทียบ — รัน Exhaustive เพื่อให้มี ground truth มาเทียบ'
    : !ratiosDefined
      ? 'ทุกวิธีได้ Ω′ = 0 จึงไม่มีสัดส่วนให้เทียบ ตรวจองค์ประกอบ Ω1/Ω2/Ω3 ด้านล่าง'
      : ''

  return (
    <div className="results-workspace">
      <section className="section-block comparison-section" aria-labelledby="comparison-heading">
        <div className="section-heading">
          <div>
            <h2 id="comparison-heading">อันดับอัลกอริทึมในรอบนี้</h2>
            <p>
              {result.exhaustive.ran
                ? `เทียบ ${methods.length} วิธี · Exhaustive ตรวจครบ ${result.exhaustive.candidate_count.toLocaleString()} partitions`
                : `เทียบ ${methods.length} วิธี · ยังไม่มี Exhaustive ground truth`}
            </p>
          </div>
          <div className="section-actions">
            <Button size="sm" variant="outline" onPress={onCopy}><Copy size={15} /> คัดลอก</Button>
            <Button size="sm" variant="ghost" onPress={onClearResult}><RotateCcw size={15} /> รันใหม่</Button>
          </div>
        </div>
        <NoticeList notices={result.warnings ?? []} />
        <Table variant="secondary">
          <Table.ScrollContainer className="table-scroll">
            <Table.Content className="data-table comparison-table" aria-label="อันดับอัลกอริทึมในรอบนี้">
              <Table.Header>
                <Table.Column>#</Table.Column>
                <Table.Column isRowHeader>วิธี</Table.Column>
                <Table.Column>Ω′</Table.Column>
                <Table.Column>Ω1</Table.Column>
                <Table.Column>Ω2</Table.Column>
                <Table.Column>Ω3</Table.Column>
                <Table.Column>Δ จากที่ดีที่สุด</Table.Column>
                <Table.Column>สัดส่วน</Table.Column>
                <Table.Column><span className="visually-hidden">การคำนวณ</span></Table.Column>
              </Table.Header>
              <Table.Body>
              {methods.map((method) => {
                const delta = Object.is(method.delta, -0) ? 0 : method.delta
                const winner = methods.length > 1 && method.rank === 1
                return (
                  <Table.Row id={`${method.rank}-${method.name}`} data-winner={winner || undefined} key={`${method.rank}-${method.name}`}>
                    <Table.Cell className="rank-cell">{method.rank}</Table.Cell>
                    <Table.Cell className="method-cell">
                      <span>{method.name}</span>
                      {winner && <Chip size="sm" color="accent" variant="soft"><Chip.Label>ดีที่สุด</Chip.Label></Chip>}
                    </Table.Cell>
                    <Table.Cell className="metric-cell strong">{method.omega_prime.toFixed(4)}</Table.Cell>
                    <Table.Cell className="metric-cell">{method.omega1.toFixed(4)}</Table.Cell>
                    <Table.Cell className="metric-cell">{method.omega2.toFixed(4)}</Table.Cell>
                    <Table.Cell className="metric-cell">{method.omega3.toFixed(4)}</Table.Cell>
                    <Table.Cell className="metric-cell">{method.rank === 1 ? '—' : `${delta > 0 ? '+' : ''}${delta.toFixed(4)}`}</Table.Cell>
                    <Table.Cell>
                      {ratiosDefined && method.share !== null && (
                        <div className="share-cell" title={`${(method.share * 100).toFixed(1)}% ของค่าที่ดีที่สุด`}>
                          <span style={{ width: `${Math.max(0, Math.min(1, method.share)) * 100}%` }} />
                        </div>
                      )}
                    </Table.Cell>
                    <Table.Cell>
                      {method.trace && (
                        <Button size="sm" variant="ghost" onPress={() => onTrace(method.trace)}>
                          ดูสูตร <ChevronRight size={14} />
                        </Button>
                      )}
                    </Table.Cell>
                  </Table.Row>
                )
              })}
              </Table.Body>
            </Table.Content>
          </Table.ScrollContainer>
        </Table>
        {methodNote && <p className="table-note">{methodNote}</p>}
      </section>

      <section className="factor-strip" aria-label="องค์ประกอบ Omega prime">
        <div className="omega-total">
          <span>Ω′ ของวิธีที่ชนะ</span>
          <strong>{result.omega_prime.toFixed(4)}</strong>
          <Chip size="sm" color="accent" variant="soft"><Chip.Label>{result.method_name}</Chip.Label></Chip>
        </div>
        {[
          ['Ω1 การจัดสรร', result.omega1],
          ['Ω2 ระยะห่าง', result.omega2],
          ['Ω3 ความสม่ำเสมอ', result.omega3],
        ].map(([label, value]) => (
          <div className="factor-item" data-zero={value === 0} key={String(label)}>
            <span>{label}</span>
            <strong>{Number(value).toFixed(4)}</strong>
          </div>
        ))}
      </section>

      <div className="evidence-grid">
        <section className="section-block" aria-labelledby="grade-heading">
          <div className="section-heading compact">
            <div>
              <h2 id="grade-heading">สรุปช่วงเกรด</h2>
              <p>{result.cluster_count} กลุ่ม · {result.n.toLocaleString()} รายการ</p>
            </div>
          </div>
          <Table variant="secondary">
            <Table.ScrollContainer className="table-scroll table-tall">
              <Table.Content className="data-table" aria-label="สรุปช่วงเกรด">
                <Table.Header>
                  <Table.Column isRowHeader>เกรด</Table.Column>
                  <Table.Column>ต่ำสุด</Table.Column>
                  <Table.Column>สูงสุด</Table.Column>
                  <Table.Column>จำนวน</Table.Column>
                  <Table.Column>สัดส่วน</Table.Column>
                </Table.Header>
                <Table.Body>
                {result.clusters.map((cluster) => (
                  <Table.Row id={cluster.grade} key={cluster.grade}>
                    <Table.Cell><Chip size="sm" variant="soft"><Chip.Label>{cluster.grade}</Chip.Label></Chip></Table.Cell>
                    <Table.Cell className="metric-cell">{cluster.min.toFixed(2)}</Table.Cell>
                    <Table.Cell className="metric-cell">{cluster.max.toFixed(2)}</Table.Cell>
                    <Table.Cell className="metric-cell">{cluster.amount.toLocaleString()}</Table.Cell>
                    <Table.Cell className="metric-cell">{((cluster.amount / result.n) * 100).toFixed(2)}%</Table.Cell>
                  </Table.Row>
                ))}
                </Table.Body>
              </Table.Content>
            </Table.ScrollContainer>
          </Table>
        </section>

        <section className="section-block" aria-labelledby="records-heading">
          <div className="section-heading compact records-heading">
            <div>
              <h2 id="records-heading">ผลลัพธ์รายคน</h2>
              <p>ค้นหาจากลำดับ คะแนน หรือเกรด</p>
            </div>
            <label className="search-box">
              <Search size={15} aria-hidden="true" />
              <Input value={query} onChange={(event) => setQuery(event.target.value)} aria-label="ค้นหาผลลัพธ์รายคน" />
            </label>
          </div>
          <Table variant="secondary">
            <Table.ScrollContainer className="table-scroll table-tall">
              <Table.Content className="data-table records-table" aria-label="ผลลัพธ์รายคน">
                <Table.Header>
                  <Table.Column>ลำดับ</Table.Column>
                  <Table.Column>คะแนน</Table.Column>
                  <Table.Column isRowHeader>เกรด</Table.Column>
                </Table.Header>
                <Table.Body>
                {pageRecords.map((record, index) => (
                  <Table.Row id={`${page}-${index}-${record.score}-${record.label}`} key={`${page}-${index}-${record.score}-${record.label}`}>
                    <Table.Cell className="metric-cell">{(page - 1) * PAGE_SIZE + index + 1}</Table.Cell>
                    <Table.Cell className="metric-cell">{record.score.toFixed(2)}</Table.Cell>
                    <Table.Cell><Chip size="sm" color="accent" variant="soft"><Chip.Label>{record.label}</Chip.Label></Chip></Table.Cell>
                  </Table.Row>
                ))}
                </Table.Body>
              </Table.Content>
            </Table.ScrollContainer>
          </Table>
          <div className="pagination-bar">
            <span>{filteredCount.toLocaleString()} รายการ</span>
            <div>
              <Button size="sm" variant="ghost" isIconOnly aria-label="หน้าก่อนหน้า" isDisabled={page <= 1} onPress={() => setPage(page - 1)}><ChevronLeft size={15} /></Button>
              <span>หน้า {page} / {pageCount}</span>
              <Button size="sm" variant="ghost" isIconOnly aria-label="หน้าถัดไป" isDisabled={page >= pageCount} onPress={() => setPage(page + 1)}><ChevronRight size={15} /></Button>
            </div>
          </div>
        </section>
      </div>

      <section className="run-provenance" aria-labelledby="provenance-heading">
        <h2 id="provenance-heading">รายละเอียดการรัน</h2>
        <dl>
          <div><dt>ไฟล์</dt><dd>{result.source_filename}</dd></div>
          <div><dt>คอลัมน์คะแนน</dt><dd>{result.score_column} · {result.column_strategy}</dd></div>
          <div><dt>ระดับเกรด</dt><dd>{result.labels} · |L| = {result.label_budget}</dd></div>
          <div><dt>ผลลัพธ์</dt><dd>N = {result.cluster_count} · cuts = [{result.cuts.join(', ')}]</dd></div>
          <div><dt>เวลาที่ใช้</dt><dd>{formatElapsed(result.elapsed_ms)}</dd></div>
        </dl>
      </section>
    </div>
  )
}

export default App
