import { Link } from '@tanstack/react-router'
import type { BookListItem } from '@/client'
import { cn } from '@/lib/utils'
import { BookCover } from './book-cover'
import { Highlight } from './highlight'
import { RatingStars } from './rating-stars'
import { ProcessingPill, ReadingStatusPill } from './status-badges'

export function BookCard({ book }: { book: BookListItem }) {
  return (
    <Link
      to="/books/$bookId"
      params={{ bookId: book.id }}
      className="group flex flex-col gap-3 rounded-lg p-2 -m-2 transition-colors hover:bg-white focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
    >
      <div className="transition-transform duration-200 group-hover:-translate-y-1">
        <BookCover title={book.title} author={book.author} />
      </div>
      <div className="flex min-w-0 flex-col gap-1.5 px-0.5">
        <h3 className="line-clamp-2 font-serif text-[1.05rem] leading-snug font-semibold">{book.title}</h3>
        {book.author && <p className="truncate text-sm text-muted-foreground">{book.author}</p>}
        <div className="flex flex-wrap items-center gap-1.5">
          <ProcessingPill status={book.processing_status} />
          {book.processing_status === 'ready' && <ReadingStatusPill status={book.reading_status} />}
          {book.rating ? <RatingStars value={book.rating} size="sm" /> : null}
        </div>
        {book.match_snippet && (
          <p className="line-clamp-3 text-xs leading-relaxed text-ink-secondary">
            <Highlight text={book.match_snippet} />
          </p>
        )}
      </div>
    </Link>
  )
}

export function BookRow({ book }: { book: BookListItem }) {
  return (
    <Link
      to="/books/$bookId"
      params={{ bookId: book.id }}
      className={cn(
        'flex items-start gap-4 rounded-lg border border-transparent bg-white p-3 shadow-soft transition-colors',
        'hover:border-border focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none',
      )}
    >
      <BookCover title={book.title} size="sm" />
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <div className="flex flex-wrap items-baseline gap-x-2">
          <h3 className="font-serif text-base font-semibold">{book.title}</h3>
          {book.author && <span className="text-sm text-muted-foreground">{book.author}</span>}
        </div>
        <p className="line-clamp-2 text-sm leading-relaxed text-ink-secondary">
          {book.match_snippet ? (
            <Highlight text={book.match_snippet} />
          ) : (
            (book.summary_preview ?? <span className="text-ink-faint">Summary will appear when processing finishes.</span>)
          )}
        </p>
        {book.tags.length > 0 && (
          <div className="flex flex-wrap gap-1 pt-0.5">
            {book.tags.map((tag) => (
              <span key={tag} className="rounded-xs bg-muted px-1.5 py-0.5 text-[11px] text-ink-secondary">
                {tag}
              </span>
            ))}
          </div>
        )}
      </div>
      <div className="hidden shrink-0 flex-col items-end gap-1.5 sm:flex">
        <ProcessingPill status={book.processing_status} />
        {book.processing_status === 'ready' && <ReadingStatusPill status={book.reading_status} />}
        {book.rating ? <RatingStars value={book.rating} size="sm" /> : null}
      </div>
    </Link>
  )
}
