import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { BookOpen, LayoutGrid, List, Search, SearchX, X } from 'lucide-react'
import { type ReactNode, useEffect, useState } from 'react'
import type { BookSort, ReadingStatus } from '@/client'
import { getLibraryStatsOptions, listBooksOptions, listTagsOptions } from '@/client/@tanstack/react-query.gen'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { BookCard, BookRow, UploadButton } from '@/features/books'
import { errorMessage } from '@/lib/api'
import { isProcessing, pluralize, READING_STATUSES } from '@/lib/format'
import { cn } from '@/lib/utils'

type LibrarySearch = {
  q?: string
  status?: ReadingStatus
  tag?: string
  sort?: BookSort
  view?: 'grid' | 'list'
}

const SORTS: { value: BookSort; label: string }[] = [
  { value: 'recent', label: 'Recently added' },
  { value: 'title', label: 'Title' },
  { value: 'rating', label: 'Rating' },
]

export const Route = createFileRoute('/')({
  validateSearch: (search: Record<string, unknown>): LibrarySearch => ({
    q: typeof search.q === 'string' && search.q ? search.q : undefined,
    status: READING_STATUSES.some((s) => s.value === search.status) ? (search.status as ReadingStatus) : undefined,
    tag: typeof search.tag === 'string' && search.tag ? search.tag : undefined,
    sort: SORTS.some((s) => s.value === search.sort) ? (search.sort as BookSort) : undefined,
    view: search.view === 'list' ? 'list' : undefined,
  }),
  component: LibraryPage,
})

function LibraryPage() {
  const search = Route.useSearch()
  const navigate = useNavigate({ from: '/' })
  const setSearch = (patch: Partial<LibrarySearch>) =>
    navigate({ search: (prev) => ({ ...prev, ...patch }), replace: true })

  const books = useQuery({
    ...listBooksOptions({
      query: { q: search.q, reading_status: search.status, tag: search.tag, sort: search.sort, limit: 200 },
    }),
    placeholderData: keepPreviousData,
    // Poll while anything is still being summarized.
    refetchInterval: (query) => (query.state.data?.items.some((b) => isProcessing(b.processing_status)) ? 3000 : false),
  })
  const stats = useQuery({
    ...getLibraryStatsOptions(),
    refetchInterval: (query) => ((query.state.data?.processing ?? 0) > 0 ? 3000 : false),
  })
  const tags = useQuery(listTagsOptions())

  const filtered = Boolean(search.q || search.status || search.tag)
  const view = search.view ?? 'grid'

  return (
    <>
      <Hero total={stats.data?.total} reading={stats.data?.reading} finished={stats.data?.finished} />

      <section className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
        {/* Toolbar */}
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center">
          <SearchBox value={search.q ?? ''} onChange={(q) => setSearch({ q: q || undefined })} />
          <div className="flex flex-wrap items-center gap-2">
            <ToggleGroup
              type="single"
              variant="outline"
              size="sm"
              value={search.status ?? 'all'}
              onValueChange={(v) => v && setSearch({ status: v === 'all' ? undefined : (v as ReadingStatus) })}
              className="bg-white"
              aria-label="Filter by reading status"
            >
              <ToggleGroupItem value="all" className="px-3">
                All
              </ToggleGroupItem>
              {READING_STATUSES.map((s) => (
                <ToggleGroupItem key={s.value} value={s.value} className="px-3">
                  {s.label}
                  {stats.data ? <span className="ml-1 text-ink-faint">{stats.data[s.value]}</span> : null}
                </ToggleGroupItem>
              ))}
            </ToggleGroup>

            <Select value={search.tag ?? 'all'} onValueChange={(v) => setSearch({ tag: v === 'all' ? undefined : v })}>
              <SelectTrigger size="sm" className="w-36 bg-white" aria-label="Filter by tag">
                <SelectValue placeholder="All tags" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All tags</SelectItem>
                {tags.data?.map((t) => (
                  <SelectItem key={t.name} value={t.name}>
                    {t.name} <span className="text-ink-faint">{t.count}</span>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            <Select
              value={search.sort ?? (search.q ? 'relevance' : 'recent')}
              onValueChange={(v) => setSearch({ sort: v === 'recent' ? undefined : (v as BookSort) })}
            >
              <SelectTrigger size="sm" className="w-40 bg-white" aria-label="Sort">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {search.q && <SelectItem value="relevance">Best match</SelectItem>}
                {SORTS.map((s) => (
                  <SelectItem key={s.value} value={s.value}>
                    {s.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            <ToggleGroup
              type="single"
              variant="outline"
              size="sm"
              value={view}
              onValueChange={(v) => v && setSearch({ view: v === 'list' ? 'list' : undefined })}
              className="bg-white"
              aria-label="View"
            >
              <ToggleGroupItem value="grid" aria-label="Grid view">
                <LayoutGrid />
              </ToggleGroupItem>
              <ToggleGroupItem value="list" aria-label="List view">
                <List />
              </ToggleGroupItem>
            </ToggleGroup>
          </div>
        </div>

        {/* Results */}
        <div className="mt-6">
          {books.isPending ? (
            <LoadingGrid />
          ) : books.isError ? (
            <EmptyState
              icon={<X className="size-5" />}
              title="Couldn't load your library"
              body={errorMessage(books.error)}
              action={<Button variant="outline" onClick={() => books.refetch()}>Try again</Button>}
            />
          ) : books.data.items.length === 0 ? (
            filtered ? (
              <EmptyState
                icon={<SearchX className="size-5" />}
                title="No books match"
                body={search.q ? `Nothing in titles, authors or summaries matches “${search.q}”.` : 'Try another filter.'}
                action={
                  <Button variant="outline" onClick={() => navigate({ search: {}, replace: true })}>
                    Clear filters
                  </Button>
                }
              />
            ) : (
              <EmptyState
                icon={<BookOpen className="size-5" />}
                title="Your shelf is empty"
                body="Add a PDF or EPUB. Marginalia detects the chapters, writes a summary of the whole book and of each chapter, and pulls out the key ideas."
                action={<UploadButton label="Add your first book" />}
              />
            )
          ) : (
            <>
              <p className="mb-4 text-sm text-muted-foreground" aria-live="polite">
                {pluralize(books.data.total, 'book')}
                {filtered ? ' found' : ''}
              </p>
              {view === 'grid' ? (
                <div className="grid grid-cols-2 gap-x-5 gap-y-8 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
                  {books.data.items.map((book) => (
                    <BookCard key={book.id} book={book} />
                  ))}
                </div>
              ) : (
                <div className="flex flex-col gap-2">
                  {books.data.items.map((book) => (
                    <BookRow key={book.id} book={book} />
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </section>
    </>
  )
}

/** The single "night" moment from DESIGN.md: deep indigo band with sticker constellation. */
function Hero({ total, reading, finished }: { total?: number; reading?: number; finished?: number }) {
  return (
    <section className="relative overflow-hidden bg-night text-white">
      <Constellation />
      <div className="relative mx-auto flex max-w-6xl flex-col gap-6 px-4 py-10 sm:px-6 sm:py-14 md:flex-row md:items-end md:justify-between">
        <div className="max-w-xl">
          <p className="mb-3 text-xs font-semibold tracking-[0.14em] text-sticker-purple uppercase">Your library</p>
          <h1 className="font-serif text-4xl leading-[1.05] font-semibold tracking-display text-balance sm:text-5xl">
            Every book you read, distilled.
          </h1>
          <p className="mt-3 text-[15px] leading-relaxed text-white/75">
            Chapter-by-chapter summaries, key ideas and keywords for every PDF and EPUB on your shelf.
          </p>
        </div>
        <dl className="flex gap-6 text-sm">
          <Stat label="Books" value={total} />
          <Stat label="Reading" value={reading} />
          <Stat label="Finished" value={finished} />
        </dl>
      </div>
    </section>
  )
}

function Stat({ label, value }: { label: string; value?: number }) {
  return (
    <div>
      <dt className="text-white/60">{label}</dt>
      <dd className="text-3xl font-bold tabular-nums tracking-display">{value ?? '–'}</dd>
    </div>
  )
}

function Constellation() {
  const dots = [
    ['8%', '22%', 'bg-sticker-pink', 'size-2'],
    ['18%', '74%', 'bg-sticker-sky', 'size-1.5'],
    ['38%', '12%', 'bg-sticker-orange', 'size-1'],
    ['62%', '30%', 'bg-sticker-teal', 'size-2.5'],
    ['74%', '80%', 'bg-sticker-purple', 'size-1.5'],
    ['88%', '18%', 'bg-sticker-green', 'size-2'],
    ['94%', '62%', 'bg-white', 'size-1'],
    ['50%', '88%', 'bg-white/70', 'size-1'],
  ] as const
  return (
    <div aria-hidden className="pointer-events-none absolute inset-0">
      {dots.map(([left, top, color, size]) => (
        <span key={left + top} className={cn('absolute rounded-full opacity-80', color, size)} style={{ left, top }} />
      ))}
    </div>
  )
}

function SearchBox({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const [draft, setDraft] = useState(value)
  const [synced, setSynced] = useState(value)
  if (value !== synced) {
    // URL changed from outside (back button, "clear filters"): adopt it.
    setSynced(value)
    setDraft(value)
  }
  useEffect(() => {
    if (draft === value) return
    const t = setTimeout(() => onChange(draft.trim()), 250)
    return () => clearTimeout(t)
  }, [draft, value, onChange])

  return (
    <div className="relative flex-1">
      <Search className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-ink-faint" />
      <Input
        type="search"
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        placeholder="Search titles, authors, summaries…"
        aria-label="Search your library"
        className="h-8 rounded-xs bg-white pl-8"
      />
    </div>
  )
}

function LoadingGrid() {
  return (
    <div className="grid grid-cols-2 gap-x-5 gap-y-8 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
      {Array.from({ length: 10 }, (_, i) => (
        <div key={i} className="flex flex-col gap-3">
          <Skeleton className="aspect-[2/3] w-full rounded-md" />
          <Skeleton className="h-4 w-4/5" />
          <Skeleton className="h-3 w-1/2" />
        </div>
      ))}
    </div>
  )
}

function EmptyState({
  icon,
  title,
  body,
  action,
}: {
  icon: ReactNode
  title: string
  body: string
  action?: ReactNode
}) {
  return (
    <div className="mx-auto flex max-w-md flex-col items-center rounded-lg border bg-white px-6 py-12 text-center shadow-soft">
      <div className="mb-4 flex size-10 items-center justify-center rounded-full bg-muted text-ink-secondary">{icon}</div>
      <h2 className="text-lg font-semibold">{title}</h2>
      <p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">{body}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}
