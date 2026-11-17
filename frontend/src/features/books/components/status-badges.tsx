import { AlertCircle, Loader2 } from 'lucide-react'
import type { ProcessingStatus, ReadingStatus } from '@/client'
import { readingStatusLabel } from '@/lib/format'
import { cn } from '@/lib/utils'

// Colour is never the only signal: the dot always sits next to its word.
const READING_DOT: Record<ReadingStatus, string> = {
  want_to_read: 'bg-cover-sky',
  reading: 'bg-cover-orange',
  finished: 'bg-cover-green',
}

const PILL = 'inline-flex h-6 items-center gap-1.5 rounded-full px-2.5 text-[13px] font-medium'

export function ReadingStatusPill({ status, className }: { status: ReadingStatus; className?: string }) {
  return (
    <span className={cn(PILL, 'bg-sunk text-ink-secondary', className)}>
      <span className={cn('size-1.5 rounded-full', READING_DOT[status])} />
      {readingStatusLabel(status)}
    </span>
  )
}

export function ProcessingPill({ status }: { status: ProcessingStatus }) {
  if (status === 'ready') return null
  if (status === 'failed') {
    return (
      <span className={cn(PILL, 'bg-destructive/10 text-destructive')}>
        <AlertCircle className="size-3.5" /> Failed
      </span>
    )
  }
  return (
    <span className={cn(PILL, 'bg-action/10 text-action')}>
      <Loader2 className="size-3.5 animate-spin" /> {status === 'queued' ? 'Queued' : 'Summarizing'}
    </span>
  )
}
