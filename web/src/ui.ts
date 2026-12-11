/** Small DOM and formatting helpers shared by the parts of the page. */
import type { RunNotice } from './types'

/**
 * A score as the tables show it: two decimals, or as many as the scores have
 * (`decimals`, the resolution of the integer grid), so 86.125 stays 86.125.
 */
export function formatScore(value: number, decimals: number) {
  return value.toFixed(Math.max(2, decimals))
}

export function formatElapsed(milliseconds: number) {
  if (milliseconds >= 1000) {
    return `${(milliseconds / 1000).toFixed(2)} s`
  }
  return `${milliseconds.toFixed(1)} ms`
}

/** An <svg> that shows one symbol of the icon sprite in index.html. */
export function iconMarkup(id: string) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
  svg.setAttribute('class', 'icon')
  svg.setAttribute('aria-hidden', 'true')
  const use = document.createElementNS('http://www.w3.org/2000/svg', 'use')
  use.setAttribute('href', `#${id}`)
  svg.appendChild(use)
  return svg
}

export function renderNotices(target: HTMLUListElement, notices: RunNotice[]) {
  target.replaceChildren()
  target.classList.toggle('hidden', notices.length === 0)
  notices.forEach((notice) => {
    const item = document.createElement('li')
    item.className = 'notice'
    item.dataset.level = notice.level
    item.append(
      iconMarkup(notice.level === 'warning' ? 'i-alert' : 'i-info'),
    )
    const text = document.createElement('span')
    text.textContent = notice.text
    item.appendChild(text)
    target.appendChild(item)
  })
}

export function renderFacts(target: HTMLElement, facts: [string, string][]) {
  target.replaceChildren()
  facts.forEach(([term, value]) => {
    const dt = document.createElement('dt')
    dt.textContent = term
    const dd = document.createElement('dd')
    dd.textContent = value
    target.append(dt, dd)
  })
}

/** Save a blob under a file name through a temporary link. */
export function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}
