/** Talking to the CPD service. */
import type { CalculationLogEvent, CalculationResult, CalculationStreamEvent } from './types'

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

/** The server's `detail` of a failed request, or its HTTP status when there is none. */
export async function readErrorDetail(response: Response) {
  try {
    const body = await response.json() as { detail?: string }
    if (body.detail) return body.detail
  } catch {
    // Fall through to the status-code message below.
  }
  return `เซิร์ฟเวอร์ตอบกลับด้วย HTTP ${response.status}`
}

/**
 * Read the NDJSON stream of /api/calculate/stream. Every log entry goes to
 * `onLog` as it arrives; an error entry goes to `onError` and then throws.
 */
export async function readCalculationStream(
  response: Response,
  onLog: (event: CalculationLogEvent) => void,
  onError: (message: string, elapsedMs: number) => void,
): Promise<CalculationResult> {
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
      onLog(event)
    } else if (event.type === 'result') {
      finalResult = event.data
    } else if (event.type === 'error') {
      onError(event.message, event.elapsed_ms)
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
