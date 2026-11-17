import type { ProcessingStatus, ReadingStatus } from '@/client'

export const READING_STATUSES: { value: ReadingStatus; label: string }[] = [
  { value: 'want_to_read', label: 'Want to read' },
  { value: 'reading', label: 'Reading' },
  { value: 'finished', label: 'Finished' },
]

export function readingStatusLabel(status: ReadingStatus): string {
  return READING_STATUSES.find((s) => s.value === status)?.label ?? status
}

export function isProcessing(status: ProcessingStatus): boolean {
  return status === 'queued' || status === 'processing'
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

const dateFormat = new Intl.DateTimeFormat(undefined, { year: 'numeric', month: 'short', day: 'numeric' })

export function formatDate(iso: string): string {
  return dateFormat.format(new Date(iso))
}

/** Live clock style: `0:07`, `2:41`, `1:02:05`. */
export function formatClock(ms: number): string {
  const total = Math.floor(ms / 1000)
  const h = Math.floor(total / 3600)
  const m = Math.floor((total % 3600) / 60)
  const s = String(total % 60).padStart(2, '0')
  return h ? `${h}:${String(m).padStart(2, '0')}:${s}` : `${m}:${s}`
}

/** Finished duration: `42s`, `1m 42s`. */
export function formatDuration(ms: number): string {
  const total = Math.round(ms / 1000)
  const m = Math.floor(total / 60)
  return m ? `${m}m ${total % 60}s` : `${total}s`
}

export function pluralize(count: number, word: string): string {
  return `${count} ${word}${count === 1 ? '' : 's'}`
}
