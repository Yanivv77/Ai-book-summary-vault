import { AlertCircle, Loader2 } from 'lucide-react'
import type { ProcessingStatus, ReadingStatus } from '@/client'
import { readingStatusLabel } from '@/lib/format'
import { cn } from '@/lib/utils'

const READING_DOT: Record<ReadingStatus, string> = {
  want_to_read: 'bg-sticker-sky',
  reading: 'bg-sticker-orange',
  finished: 'bg-sticker-green',
}

export function ReadingStatusPill({ status, className }: { status: ReadingStatus; className?: string }) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full bg-muted px-2 py-0.5 text-xs font-medium text-ink-secondary',
        className,
      )}
    >
      <span className={cn('size-1.5 rounded-full', READING_DOT[status])} />
      {readingStatusLabel(status)}
    </span>
  )
}

export function ProcessingPill({ status }: { status: ProcessingStatus }) {
  if (status === 'ready') return null
  if (status === 'failed') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-destructive/10 px-2 py-0.5 text-xs font-medium text-destructive">
        <AlertCircle className="size-3" /> Failed
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-primary/10 px-2 py-0.5 text-xs font-medium text-primary">
      <Loader2 className="size-3 animate-spin" /> {status === 'queued' ? 'Queued' : 'Summarizing'}
    </span>
  )
}
