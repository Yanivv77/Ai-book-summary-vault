import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { BookOpen, LayoutGrid, List, Search, SearchX, TriangleAlert } from 'lucide-react'
import { type ReactNode, useEffect, useState } from 'react'
import type { BookListItem, BookSort, ReadingStatus } from '@/client'
import { getLibraryStatsOptions, listBooksOptions, listTagsOptions } from '@/client/@tanstack/react-query.gen'
import { Segmented } from '@/components/segmented'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { BookCard, BookCover, BookRow, UploadButton } from '@/features/books'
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
  const latest = useQuery(listBooksOptions({ query: { limit: 3 } }))
  const stats = useQuery({
    ...getLibraryStatsOptions(),
    refetchInterval: (query) => ((query.state.data?.processing ?? 0) > 0 ? 3000 : false),
  })
  const tags = useQuery(listTagsOptions())

  const filtered = Boolean(search.q || search.status || search.tag)
  const view = search.view ?? 'grid'

  return (
    <>
      <Hero
        total={stats.data?.total}
        reading={stats.data?.reading}
        finished={stats.data?.finished}
        covers={latest.data?.items}
      />

      <section className="mx-auto max-w-6xl px-6 py-10 sm:px-8">
        {/* Toolbar */}
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center">
          <SearchBox value={search.q ?? ''} onChange={(q) => setSearch({ q: q || undefined })} />
          <div className="flex flex-wrap items-center gap-2">
            <Segmented
              ariaLabel="Filter by reading status"
              value={search.status ?? 'all'}
              onChange={(v) => setSearch({ status: v === 'all' ? undefined : (v as ReadingStatus) })}
              options={[
                { value: 'all', label: 'All' },
                ...READING_STATUSES.map((s) => ({
                  value: s.value,
                  label: (
                    <>
                      {s.label}
                      {stats.data ? (
                        <span className="text-muted-foreground tabular-nums">{stats.data[s.value]}</span>
                      ) : null}
                    </>
                  ),
                })),
              ]}
            />

            <Select value={search.tag ?? 'all'} onValueChange={(v) => setSearch({ tag: v === 'all' ? undefined : v })}>
              <SelectTrigger className="h-10! w-36 rounded-[10px] bg-surface" aria-label="Filter by tag">
                <SelectValue placeholder="All tags" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All tags</SelectItem>
                {tags.data?.map((t) => (
                  <SelectItem key={t.name} value={t.name}>
                    {t.name} <span className="text-muted-foreground tabular-nums">{t.count}</span>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            <Select
              value={search.sort ?? (search.q ? 'relevance' : 'recent')}
              onValueChange={(v) => setSearch({ sort: v === 'recent' ? undefined : (v as BookSort) })}
            >
              <SelectTrigger className="h-10! w-40 rounded-[10px] bg-surface" aria-label="Sort">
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

            <Segmented
              ariaLabel="View"
              value={view}
              onChange={(v) => setSearch({ view: v === 'list' ? 'list' : undefined })}
              options={[
                { value: 'grid', label: <LayoutGrid className="size-4" />, ariaLabel: 'Grid view' },
                { value: 'list', label: <List className="size-4" />, ariaLabel: 'List view' },
              ]}
            />
          </div>
        </div>

        {/* Results */}
        <div className="mt-8">
          {books.isPending ? (
            <LoadingGrid />
          ) : books.isError ? (
            <EmptyState
              icon={<TriangleAlert className="size-5" />}
              title="Your library didn't load"
              body={errorMessage(books.error)}
              action={
                <Button variant="outline" onClick={() => books.refetch()}>
                  Try again
                </Button>
              }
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
                body="Add a PDF or EPUB. AI Book Summary Vault finds the chapters, summarizes the book and each chapter, and pulls out the key ideas."
                action={<UploadButton label="Add your first book" />}
              />
            )
          ) : (
            <>
              <p className="mb-5 text-[13px] font-medium text-muted-foreground" aria-live="polite">
                {pluralize(books.data.total, 'book')}
                {filtered ? ' found' : ''}
              </p>
              {view === 'grid' ? (
                <div className="grid grid-cols-2 gap-x-6 gap-y-10 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
                  {books.data.items.map((book) => (
                    <BookCard key={book.id} book={book} />
                  ))}
                </div>
              ) : (
                <div className="flex flex-col gap-3">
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

/**
 * The one dark band (DESIGN.md §6): what the app does, the reader's numbers, and their own latest
 * covers as the picture. Enters once on load.
 */
function Hero({
  total,
  reading,
  finished,
  covers,
}: {
  total?: number
  reading?: number
  finished?: number
  covers?: BookListItem[]
}) {
  return (
    <section className="overflow-hidden bg-night text-white">
      <div className="mx-auto grid max-w-6xl items-center gap-10 px-6 py-14 sm:px-8 md:grid-cols-[minmax(0,1fr)_340px] md:py-16">
        <div>
          <h1 className="text-[40px] leading-[1.02] font-bold text-balance sm:text-[56px]">
            <span className="enter block" style={{ ['--i' as string]: 0 }}>
              Your reading,
            </span>
            <span className="enter block text-white/55" style={{ ['--i' as string]: 1 }}>
              distilled.
            </span>
          </h1>
          <p className="enter mt-5 max-w-md text-[17px] leading-relaxed text-white/70" style={{ ['--i' as string]: 2 }}>
            Upload a PDF or EPUB and get the whole book, every chapter and the key ideas in a few minutes of reading.
          </p>
          <dl className="enter mt-9 flex gap-10" style={{ ['--i' as string]: 3 }}>
            <Stat label="Books" value={total} />
            <Stat label="Reading" value={reading} />
            <Stat label="Finished" value={finished} />
          </dl>
        </div>
        <CoverFan covers={covers} />
      </div>
    </section>
  )
}

function Stat({ label, value }: { label: string; value?: number }) {
  return (
    <div className="flex flex-col-reverse gap-1">
      <dt className="text-[13px] font-medium text-white/55">{label}</dt>
      <dd className="font-display text-[34px] leading-none font-semibold tracking-[-0.035em] tabular-nums">
        {value ?? '–'}
      </dd>
    </div>
  )
}

const FAN = ['-rotate-6 translate-x-6 translate-y-3', 'z-10 -translate-y-1', 'rotate-6 -translate-x-6 translate-y-3']

function CoverFan({ covers }: { covers?: BookListItem[] }) {
  const slots = [0, 1, 2].map((i) => covers?.[i])
  return (
    <div aria-hidden className="enter hidden justify-center md:flex" style={{ ['--i' as string]: 2 }}>
      {slots.map((book, i) => (
        <div key={i} className={cn('w-[120px] shrink-0 drop-shadow-[0_18px_30px_rgba(0,0,0,.45)]', FAN[i])}>
          {book ? (
            <BookCover title={book.title} author={book.author} />
          ) : (
            <div className="aspect-[2/3] w-full rounded-[8px] border border-dashed border-white/20" />
          )}
        </div>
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
      <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
      <Input
        type="search"
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        placeholder="Search titles, authors and summaries"
        aria-label="Search your library"
        className="h-10 rounded-[10px] border-line-strong bg-surface pl-9 text-[15px] focus-visible:border-action focus-visible:ring-[3px] focus-visible:ring-action/20"
      />
    </div>
  )
}

function LoadingGrid() {
  return (
    <div className="grid grid-cols-2 gap-x-6 gap-y-10 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
      {Array.from({ length: 10 }, (_, i) => (
        <div key={i} className="flex flex-col gap-3">
          <Skeleton className="aspect-[2/3] w-full rounded-[8px] bg-sunk" />
          <Skeleton className="h-4 w-4/5 bg-sunk" />
          <Skeleton className="h-3.5 w-1/2 bg-sunk" />
        </div>
      ))}
    </div>
  )
}

function EmptyState({ icon, title, body, action }: { icon: ReactNode; title: string; body: string; action?: ReactNode }) {
  return (
    <div className="mx-auto flex max-w-md flex-col items-center rounded-[12px] border bg-surface px-8 py-12 text-center">
      <div className="mb-4 flex size-11 items-center justify-center rounded-full bg-sunk text-ink-secondary">{icon}</div>
      <h2 className="text-xl font-semibold">{title}</h2>
      <p className="mt-2 text-[15px] leading-relaxed text-muted-foreground">{body}</p>
      {action && <div className="mt-6">{action}</div>}
    </div>
  )
}
