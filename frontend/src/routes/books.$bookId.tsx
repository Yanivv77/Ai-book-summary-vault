import { useQuery } from '@tanstack/react-query'
import { createFileRoute, Link, useNavigate } from '@tanstack/react-router'
import {
  AlertCircle,
  ArrowLeft,
  Download,
  ExternalLink,
  FileText,
  Loader2,
  MoreHorizontal,
  Printer,
  RefreshCw,
  Sparkles,
  Trash2,
} from 'lucide-react'
import { useState } from 'react'
import type { BookDetail, ReadingStatus } from '@/client'
import { getBookOptions } from '@/client/@tanstack/react-query.gen'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { Segmented } from '@/components/segmented'
import { BookCover, RatingStars, TagEditor, useDeleteBook, useReprocessBook, useUpdateBook } from '@/features/books'
import { errorMessage } from '@/lib/api'
import { formatBytes, formatClock, formatDate, formatDuration, isProcessing, READING_STATUSES } from '@/lib/format'
import { useElapsed } from '@/lib/use-elapsed'
import { cn } from '@/lib/utils'

export const Route = createFileRoute('/books/$bookId')({
  loader: ({ context, params }) =>
    context.queryClient.prefetchQuery(getBookOptions({ path: { book_id: params.bookId } })),
  component: BookPage,
})

function BookPage() {
  const { bookId } = Route.useParams()
  const book = useQuery({
    ...getBookOptions({ path: { book_id: bookId } }),
    refetchInterval: (query) => (query.state.data && isProcessing(query.state.data.processing_status) ? 2500 : false),
  })

  if (book.isPending) return <PageSkeleton />
  if (book.isError) {
    return (
      <div className="mx-auto max-w-md px-4 py-24 text-center">
        <h1 className="text-xl font-semibold">Book not found</h1>
        <p className="mt-2 text-sm text-muted-foreground">{errorMessage(book.error)}</p>
        <Link to="/" className="mt-4 inline-block text-sm text-primary hover:underline">
          Back to your library
        </Link>
      </div>
    )
  }
  return <BookView book={book.data} />
}

type SummaryMode = 'ai' | 'extractive'

function BookView({ book }: { book: BookDetail }) {
  const update = useUpdateBook(book.id)
  const save = (body: Parameters<typeof update.mutate>[0]['body']) => update.mutate({ path: { book_id: book.id }, body })
  // The reader's choice, else the rewritten summary whenever it exists (it may arrive later).
  const [choice, setChoice] = useState<SummaryMode | null>(null)
  const mode: SummaryMode = choice ?? (book.ai_summary ? 'ai' : 'extractive')

  return (
    <div className="mx-auto max-w-6xl px-6 pt-6 pb-20 sm:px-8 print:max-w-none print:p-0">
      <Link
        to="/"
        className="inline-flex h-8 items-center gap-1.5 rounded-[8px] text-sm font-medium text-muted-foreground transition-colors duration-150 hover:text-ink print:hidden"
      >
        <ArrowLeft className="size-4" /> Library
      </Link>

      {/* Header */}
      <header className="mt-6 flex flex-col gap-8 sm:flex-row sm:items-start">
        <BookCover
          title={book.title}
          author={book.author}
          size="lg"
          className="mx-auto shadow-[0_18px_40px_rgba(28,27,25,.18)] sm:mx-0"
        />
        <div className="flex min-w-0 flex-1 flex-col gap-3">
          <div className="flex items-start justify-between gap-3">
            <EditableText
              value={book.title}
              ariaLabel="Title"
              className="font-serif text-[32px] leading-[1.1] font-semibold tracking-[-0.01em] sm:text-[42px]"
              onSave={(title) => title && save({ title })}
            />
            <div className="flex shrink-0 gap-2 print:hidden">
              <ExportMenu book={book} mode={mode} />
              <BookActions book={book} />
            </div>
          </div>
          <EditableText
            value={book.author ?? ''}
            placeholder="Add author"
            ariaLabel="Author"
            className="text-lg text-ink-secondary"
            onSave={(author) => save({ author: author || null })}
          />
          <p className="text-sm text-muted-foreground">
            {[
              book.file_format.toUpperCase(),
              book.page_count ? `${book.page_count} pages` : null,
              formatBytes(book.file_size),
              `Added ${formatDate(book.created_at)}`,
              book.processing_status === 'ready' && book.processing_started_at && book.processed_at
                ? `Summarized in ${formatDuration(
                    new Date(book.processed_at).getTime() - new Date(book.processing_started_at).getTime(),
                  )}`
                : null,
            ]
              .filter(Boolean)
              .join(' · ')}
          </p>

          <div className="mt-1 flex flex-wrap items-center gap-x-5 gap-y-3 print:hidden">
            <Segmented
              ariaLabel="Reading status"
              value={book.reading_status}
              onChange={(v: ReadingStatus) => save({ reading_status: v })}
              options={READING_STATUSES}
            />
            <RatingStars value={book.rating} onChange={(rating) => save({ rating })} />
          </div>
          <div className="print:hidden">
            <TagEditor tags={book.tags} onChange={(tags) => save({ tags })} />
          </div>
        </div>
      </header>

      <div className="mt-10">
        {isProcessing(book.processing_status) ? (
          <ProcessingPanel queued={book.processing_status === 'queued'} startedAt={book.processing_started_at} />
        ) : book.processing_status === 'failed' ? (
          <FailedPanel book={book} />
        ) : (
          <Summary book={book} mode={mode} onModeChange={setChoice} />
        )}
      </div>
    </div>
  )
}

function ExportMenu({ book, mode }: { book: BookDetail; mode: SummaryMode }) {
  const ready = book.processing_status === 'ready'
  const variant = mode === 'ai' && book.ai_summary ? 'rewritten' : 'extracted'
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="outline" disabled={!ready} title={ready ? undefined : 'Available once the book is summarized'}>
          <Download /> Export
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-60">
        <DropdownMenuItem asChild>
          <a href={`/api/books/${book.id}/export?variant=${variant}`} download data-testid="export-markdown">
            <FileText /> Markdown (.md)
          </a>
        </DropdownMenuItem>
        <DropdownMenuItem onSelect={() => window.print()}>
          <Printer /> Print or save as PDF
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

function Summary({
  book,
  mode,
  onModeChange,
}: {
  book: BookDetail
  mode: SummaryMode
  onModeChange: (mode: SummaryMode) => void
}) {
  const hasAi = Boolean(book.ai_summary)
  const useAi = mode === 'ai' && hasAi
  const summary = useAi ? book.ai_summary : book.summary_extractive
  // Rewritten: titled ideas. Extracted: the most central sentences, untitled.
  const keyIdeas =
    useAi && book.ai_key_ideas?.length
      ? book.ai_key_ideas
      : book.key_points.map((text) => ({ title: null as string | null, text }))

  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_240px]">
      <div className="flex min-w-0 flex-col gap-10">
        <section aria-labelledby="summary-heading" className="rounded-[12px] border bg-surface p-6 sm:p-10">
          <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
            <h2 id="summary-heading" className="text-[28px] leading-tight font-semibold">
              Summary
            </h2>
            {hasAi && (
              <Segmented
                ariaLabel="Summary type"
                className="print:hidden"
                value={mode}
                onChange={onModeChange}
                options={[
                  {
                    value: 'ai',
                    label: (
                      <>
                        <Sparkles className="size-3.5" /> Rewritten
                      </>
                    ),
                  },
                  { value: 'extractive', label: 'Extracted' },
                ]}
              />
            )}
          </div>
          {useAi && book.ai_one_liner && (
            <div className="mb-8 border-b pb-8">
              <p className="mb-2 text-[13px] font-medium text-muted-foreground">In one sentence</p>
              <p className="max-w-[40ch] font-serif text-[24px] leading-[1.35] font-semibold text-ink sm:text-[28px]">
                {book.ai_one_liner}
              </p>
            </div>
          )}
          <Prose text={summary ?? ''} />
          {!useAi && (
            <p className="mt-8 border-t pt-4 text-[13px] text-muted-foreground">
              Sentences taken directly from the book, in reading order.
              {hasAi ? ' Switch to Rewritten for a plain-English version.' : ''}
            </p>
          )}
        </section>

        {keyIdeas.length > 0 && (
          <section aria-labelledby="keypoints-heading">
            <h2 id="keypoints-heading" className="mb-6 text-[28px] leading-tight font-semibold">
              Main points
            </h2>
            <ol className="grid gap-4 sm:grid-cols-2">
              {keyIdeas.map((idea, i) => (
                <li key={i} className="flex flex-col gap-2 rounded-[12px] border bg-surface p-6">
                  <span className="font-display text-[13px] font-semibold text-action tabular-nums">
                    {String(i + 1).padStart(2, '0')}
                  </span>
                  {idea.title && (
                    <h3 className="text-[19px] leading-snug font-semibold text-ink">{idea.title}</h3>
                  )}
                  <p className="text-base leading-relaxed text-ink-secondary">{idea.text}</p>
                </li>
              ))}
            </ol>
          </section>
        )}

        {book.chapters.length > 0 && (
          <section aria-labelledby="chapters-heading">
            <h2 id="chapters-heading" className="mb-6 text-[28px] leading-tight font-semibold">
              Chapters
            </h2>
            <div className="flex flex-col gap-4">
              {book.chapters.map((ch, i) => {
                const rewritten = useAi && Boolean(ch.ai_summary)
                const takeaway = rewritten ? ch.ai_summary : null
                const points = rewritten ? (ch.ai_key_points ?? []) : ch.key_points
                return (
                  <article
                    key={ch.id}
                    id={`chapter-${ch.position}`}
                    className="scroll-mt-24 rounded-[12px] border bg-surface p-6 sm:p-8"
                  >
                    <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                      <h3 className="flex items-baseline gap-3 font-serif text-xl leading-snug font-semibold tracking-normal">
                        <span className="font-display text-[13px] font-semibold text-muted-foreground tabular-nums">
                          {String(i + 1).padStart(2, '0')}
                        </span>
                        {ch.title}
                      </h3>
                      <span className="text-[13px] text-muted-foreground tabular-nums">
                        {ch.start_page === ch.end_page ? `p. ${ch.start_page}` : `pp. ${ch.start_page}–${ch.end_page}`}
                      </span>
                    </div>
                    {takeaway && (
                      <p className="mt-4 max-w-[66ch] font-serif text-[19px] leading-[1.55] font-medium text-ink">
                        {takeaway}
                      </p>
                    )}
                    {points.length > 0 ? (
                      <ul className="mt-4 flex max-w-[66ch] flex-col gap-2.5" aria-label="Main points">
                        {points.map((point, j) => (
                          <li key={j} className="flex gap-3 text-[17px] leading-[1.6] text-ink-secondary">
                            <span aria-hidden className="mt-[0.7em] size-1.5 shrink-0 rounded-full bg-action" />
                            <span>{point}</span>
                          </li>
                        ))}
                      </ul>
                    ) : (
                      !takeaway && (
                        <p className="mt-3 text-[17px] leading-[1.7] text-ink-secondary">{ch.summary_extractive}</p>
                      )
                    )}
                  </article>
                )
              })}
            </div>
          </section>
        )}
      </div>

      <aside className="flex flex-col gap-10 lg:sticky lg:top-24 lg:self-start">
        {book.chapters.length > 1 && (
          <nav aria-label="Chapters" className="hidden lg:block print:hidden">
            <h2 className="mb-3 font-sans text-[13px] font-medium tracking-normal text-muted-foreground">Contents</h2>
            <ol className="-mx-2 flex max-h-[60vh] flex-col overflow-y-auto">
              {book.chapters.map((ch) => (
                <li key={ch.id}>
                  <a
                    href={`#chapter-${ch.position}`}
                    className="block truncate rounded-[8px] px-2 py-1.5 text-sm text-ink-secondary transition-colors duration-150 hover:bg-sunk hover:text-ink"
                  >
                    {ch.title}
                  </a>
                </li>
              ))}
            </ol>
          </nav>
        )}
      </aside>
    </div>
  )
}

function Prose({ text }: { text: string }) {
  return (
    <div className="flex max-w-[66ch] flex-col gap-5 font-serif text-[18px] leading-[1.7] text-ink sm:text-[19px]">
      {text.split(/\n{2,}/).map((para, i) => (
        <p key={i}>{para}</p>
      ))}
    </div>
  )
}

function ProcessingPanel({ queued, startedAt }: { queued: boolean; startedAt: string | null }) {
  const elapsed = useElapsed(queued ? null : startedAt)
  return (
    <div className="flex flex-col items-center rounded-[12px] border bg-surface px-6 py-16 text-center">
      <Loader2 className="size-6 animate-spin text-action" />
      <h2 className="mt-4 text-xl font-semibold">{queued ? 'Waiting in line…' : 'Reading the book…'}</h2>
      {elapsed !== null && (
        <p
          className="mt-3 font-display text-[34px] leading-none font-semibold tracking-[-0.035em] text-ink tabular-nums"
          aria-label="Time elapsed"
          role="timer"
        >
          {formatClock(elapsed)}
        </p>
      )}
      <p className="mt-1.5 max-w-md text-sm leading-relaxed text-muted-foreground">
        Detecting chapters, ranking sentences with TextRank and picking a diverse set with MMR. Larger books take a
        few minutes. You can keep browsing; this page updates by itself.
      </p>
    </div>
  )
}

function FailedPanel({ book }: { book: BookDetail }) {
  const reprocess = useReprocessBook()
  return (
    <div className="flex flex-col items-center rounded-[12px] border border-destructive/25 bg-surface px-6 py-14 text-center">
      <AlertCircle className="size-6 text-destructive" />
      <h2 className="mt-3 text-lg font-semibold">We couldn't summarize this book</h2>
      <p className="mt-1.5 max-w-md text-sm text-muted-foreground">{book.processing_error}</p>
      <Button
        variant="outline"
        className="mt-5"
        disabled={reprocess.isPending}
        onClick={() => reprocess.mutate({ path: { book_id: book.id } })}
      >
        <RefreshCw /> Try again
      </Button>
    </div>
  )
}

function BookActions({ book }: { book: BookDetail }) {
  const navigate = useNavigate()
  const reprocess = useReprocessBook()
  const remove = useDeleteBook()
  const [confirming, setConfirming] = useState(false)

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="outline" size="icon" className="shrink-0" aria-label="Book actions">
            <MoreHorizontal />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-48">
          <DropdownMenuItem asChild>
            <a href={`/api/books/${book.id}/file`} target="_blank" rel="noreferrer">
              <ExternalLink /> Open original
            </a>
          </DropdownMenuItem>
          <DropdownMenuItem
            disabled={isProcessing(book.processing_status) || reprocess.isPending}
            onSelect={() => reprocess.mutate({ path: { book_id: book.id } })}
          >
            <RefreshCw /> Re-analyse
          </DropdownMenuItem>
          <DropdownMenuSeparator />
          <DropdownMenuItem variant="destructive" onSelect={() => setConfirming(true)}>
            <Trash2 /> Delete
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>

      <AlertDialog open={confirming} onOpenChange={setConfirming}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete “{book.title}”?</AlertDialogTitle>
            <AlertDialogDescription>
              The file, its summaries and your notes on it (status, rating, tags) are removed. This can't be undone.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction
              className="bg-destructive text-white hover:bg-destructive/90"
              onClick={() =>
                remove.mutate({ path: { book_id: book.id } }, { onSuccess: () => navigate({ to: '/' }) })
              }
            >
              Delete
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  )
}

/** Click-to-edit text (title, author). Enter saves, Escape cancels. */
function EditableText({
  value,
  onSave,
  className,
  placeholder,
  ariaLabel,
}: {
  value: string
  onSave: (value: string) => void
  className?: string
  placeholder?: string
  ariaLabel: string
}) {
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(value)

  if (editing) {
    const commit = () => {
      setEditing(false)
      if (draft.trim() !== value) onSave(draft.trim())
    }
    return (
      <Input
        autoFocus
        aria-label={ariaLabel}
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        onBlur={commit}
        onKeyDown={(e) => {
          if (e.key === 'Enter') commit()
          if (e.key === 'Escape') {
            setDraft(value)
            setEditing(false)
          }
        }}
        className={cn(
          'h-auto rounded-[8px] border-action bg-surface px-1.5 py-0.5 ring-[3px] ring-action/20 md:text-[length:inherit]',
          className,
        )}
      />
    )
  }
  return (
    <button
      type="button"
      aria-label={`Edit ${ariaLabel.toLowerCase()}`}
      title="Click to edit"
      onClick={() => {
        setDraft(value)
        setEditing(true)
      }}
      className={cn(
        '-mx-1.5 rounded-xs px-1.5 py-0.5 text-left transition-colors hover:bg-black/[0.04]',
        !value && 'text-ink-faint',
        className,
      )}
    >
      {value || placeholder}
    </button>
  )
}

function PageSkeleton() {
  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-10 sm:flex-row sm:px-6">
      <Skeleton className="aspect-[2/3] w-40 rounded-md sm:w-48" />
      <div className="flex flex-1 flex-col gap-3">
        <Skeleton className="h-9 w-2/3" />
        <Skeleton className="h-5 w-1/3" />
        <Skeleton className="h-4 w-1/2" />
        <Skeleton className="mt-8 h-48 w-full" />
      </div>
    </div>
  )
}
