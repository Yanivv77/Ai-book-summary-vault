import { useQuery } from '@tanstack/react-query'
import { createFileRoute, Link, useNavigate } from '@tanstack/react-router'
import { AlertCircle, ArrowLeft, ExternalLink, Loader2, MoreHorizontal, RefreshCw, Sparkles, Trash2 } from 'lucide-react'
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
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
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

function BookView({ book }: { book: BookDetail }) {
  const update = useUpdateBook(book.id)
  const save = (body: Parameters<typeof update.mutate>[0]['body']) => update.mutate({ path: { book_id: book.id }, body })

  return (
    <div className="mx-auto max-w-6xl px-4 pt-5 pb-16 sm:px-6">
      <Link
        to="/"
        className="inline-flex items-center gap-1.5 rounded-sm text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" /> Library
      </Link>

      {/* Header */}
      <header className="mt-5 flex flex-col gap-6 sm:flex-row sm:items-start">
        <BookCover title={book.title} author={book.author} size="lg" className="mx-auto sm:mx-0" />
        <div className="flex min-w-0 flex-1 flex-col gap-3">
          <div className="flex items-start justify-between gap-3">
            <EditableText
              value={book.title}
              ariaLabel="Title"
              className="font-serif text-3xl leading-tight font-semibold tracking-tight sm:text-4xl"
              onSave={(title) => title && save({ title })}
            />
            <BookActions book={book} />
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

          <div className="mt-1 flex flex-wrap items-center gap-x-5 gap-y-3">
            <ToggleGroup
              type="single"
              variant="outline"
              size="sm"
              value={book.reading_status}
              onValueChange={(v) => v && save({ reading_status: v as ReadingStatus })}
              className="bg-white"
              aria-label="Reading status"
            >
              {READING_STATUSES.map((s) => (
                <ToggleGroupItem key={s.value} value={s.value} className="px-3">
                  {s.label}
                </ToggleGroupItem>
              ))}
            </ToggleGroup>
            <RatingStars value={book.rating} onChange={(rating) => save({ rating })} />
          </div>
          <TagEditor tags={book.tags} onChange={(tags) => save({ tags })} />
        </div>
      </header>

      <div className="mt-10">
        {isProcessing(book.processing_status) ? (
          <ProcessingPanel queued={book.processing_status === 'queued'} startedAt={book.processing_started_at} />
        ) : book.processing_status === 'failed' ? (
          <FailedPanel book={book} />
        ) : (
          <Summary book={book} />
        )}
      </div>
    </div>
  )
}

function Summary({ book }: { book: BookDetail }) {
  const hasAi = Boolean(book.ai_summary)
  const [mode, setMode] = useState<'ai' | 'extractive'>(hasAi ? 'ai' : 'extractive')
  const useAi = mode === 'ai' && hasAi
  const summary = useAi ? book.ai_summary : book.summary_extractive
  const keyPoints = useAi && book.ai_key_points?.length ? book.ai_key_points : book.key_points

  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_240px]">
      <div className="flex min-w-0 flex-col gap-10">
        <section aria-labelledby="summary-heading" className="rounded-lg border bg-white p-6 shadow-soft sm:p-8">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <h2 id="summary-heading" className="text-xl font-bold tracking-tight">
              Summary
            </h2>
            {hasAi && (
              <ToggleGroup
                type="single"
                size="sm"
                variant="outline"
                value={mode}
                onValueChange={(v) => v && setMode(v as 'ai' | 'extractive')}
                aria-label="Summary type"
              >
                <ToggleGroupItem value="ai" className="px-2.5">
                  <Sparkles className="size-3.5" /> Rewritten
                </ToggleGroupItem>
                <ToggleGroupItem value="extractive" className="px-2.5">
                  Extracted
                </ToggleGroupItem>
              </ToggleGroup>
            )}
          </div>
          <Prose text={summary ?? ''} />
          {!useAi && (
            <p className="mt-5 text-xs text-ink-faint">
              Sentences selected from the book by TextRank + MMR: central, non-redundant, in reading order.
            </p>
          )}
        </section>

        {keyPoints.length > 0 && (
          <section aria-labelledby="keypoints-heading">
            <h2 id="keypoints-heading" className="mb-4 text-xl font-bold tracking-tight">
              Key ideas
            </h2>
            <ol className="grid gap-3 sm:grid-cols-2">
              {keyPoints.map((point, i) => (
                <li key={i} className="flex gap-3 rounded-lg border bg-white p-4 text-[15px] leading-relaxed">
                  <span className="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full bg-muted text-xs font-semibold text-ink-secondary">
                    {i + 1}
                  </span>
                  {point}
                </li>
              ))}
            </ol>
          </section>
        )}

        {book.chapters.length > 0 && (
          <section aria-labelledby="chapters-heading">
            <h2 id="chapters-heading" className="mb-4 text-xl font-bold tracking-tight">
              Chapters
            </h2>
            <div className="flex flex-col gap-3">
              {book.chapters.map((ch) => {
                const text = (useAi && ch.ai_summary) || ch.summary_extractive
                return (
                  <article
                    key={ch.id}
                    id={`chapter-${ch.position}`}
                    className="scroll-mt-20 rounded-lg border bg-white p-5 sm:p-6"
                  >
                    <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                      <h3 className="font-serif text-lg leading-snug font-semibold">{ch.title}</h3>
                      <span className="text-xs text-muted-foreground tabular-nums">
                        {ch.start_page === ch.end_page ? `p. ${ch.start_page}` : `pp. ${ch.start_page}–${ch.end_page}`}
                      </span>
                    </div>
                    <p className="mt-2.5 text-[15px] leading-relaxed text-ink-secondary">{text}</p>
                    {ch.keywords.length > 0 && (
                      <div className="mt-3 flex flex-wrap gap-1.5">
                        {ch.keywords.map((k) => (
                          <span key={k} className="rounded-xs bg-muted px-1.5 py-0.5 text-[11px] text-ink-secondary">
                            {k}
                          </span>
                        ))}
                      </div>
                    )}
                  </article>
                )
              })}
            </div>
          </section>
        )}
      </div>

      <aside className="flex flex-col gap-8 lg:sticky lg:top-20 lg:self-start">
        {book.keywords.length > 0 && (
          <div>
            <h2 className="mb-3 text-xs font-semibold tracking-[0.1em] text-muted-foreground uppercase">Keywords</h2>
            <div className="flex flex-wrap gap-1.5">
              {book.keywords.map((k) => (
                <Link
                  key={k}
                  to="/"
                  search={{ q: k }}
                  className="rounded-full border bg-white px-2.5 py-1 text-xs text-ink-secondary hover:border-primary/40 hover:text-primary"
                >
                  {k}
                </Link>
              ))}
            </div>
          </div>
        )}
        {book.chapters.length > 1 && (
          <nav aria-label="Chapters" className="hidden lg:block">
            <h2 className="mb-3 text-xs font-semibold tracking-[0.1em] text-muted-foreground uppercase">Contents</h2>
            <ol className="flex max-h-[60vh] flex-col gap-0.5 overflow-y-auto pr-1">
              {book.chapters.map((ch) => (
                <li key={ch.id}>
                  <a
                    href={`#chapter-${ch.position}`}
                    className="block truncate rounded-sm px-2 py-1 text-sm text-ink-secondary hover:bg-white hover:text-foreground"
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
    <div className="flex max-w-[68ch] flex-col gap-4 font-serif text-[1.13rem] leading-[1.7] text-ink-secondary">
      {text.split(/\n{2,}/).map((para, i) => (
        <p key={i}>{para}</p>
      ))}
    </div>
  )
}

function ProcessingPanel({ queued, startedAt }: { queued: boolean; startedAt: string | null }) {
  const elapsed = useElapsed(queued ? null : startedAt)
  return (
    <div className="flex flex-col items-center rounded-lg border bg-white px-6 py-14 text-center shadow-soft">
      <Loader2 className="size-6 animate-spin text-primary" />
      <h2 className="mt-4 text-lg font-semibold">{queued ? 'Waiting in line…' : 'Reading the book…'}</h2>
      {elapsed !== null && (
        <p
          className="mt-2 rounded-full bg-muted px-3 py-1 font-mono text-sm text-ink-secondary tabular-nums"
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
    <div className="flex flex-col items-center rounded-lg border border-destructive/20 bg-white px-6 py-12 text-center">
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
          <Button variant="outline" size="icon" className="shrink-0 bg-white" aria-label="Book actions">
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
        className={cn('h-auto rounded-xs bg-white px-1.5 py-0.5 md:text-[length:inherit]', className)}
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
