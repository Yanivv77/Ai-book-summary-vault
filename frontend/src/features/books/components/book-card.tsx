import { Link } from '@tanstack/react-router'
import type { BookListItem } from '@/client'
import { BookCover } from './book-cover'
import { Highlight } from './highlight'
import { RatingStars } from './rating-stars'
import { ProcessingPill, ReadingStatusPill } from './status-badges'

function Meta({ book }: { book: BookListItem }) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <ProcessingPill status={book.processing_status} />
      {book.processing_status === 'ready' && <ReadingStatusPill status={book.reading_status} />}
      {book.rating ? <RatingStars value={book.rating} size="sm" /> : null}
    </div>
  )
}

/** Grid tile: the cover is the card; it lifts and its art zooms inside the frame on hover. */
export function BookCard({ book }: { book: BookListItem }) {
  return (
    <Link
      to="/books/$bookId"
      params={{ bookId: book.id }}
      className="group flex flex-col gap-3 rounded-[10px] outline-offset-4"
    >
      <div className="lift rounded-[8px]">
        <BookCover title={book.title} author={book.author} />
      </div>
      <div className="flex min-w-0 flex-col gap-1.5">
        <h3 className="line-clamp-2 font-serif text-[17px] leading-snug font-semibold tracking-normal">
          <span className="draw-link">{book.title}</span>
        </h3>
        {book.author && <p className="truncate text-sm text-muted-foreground">{book.author}</p>}
        <Meta book={book} />
        {book.match_snippet && (
          <p className="line-clamp-3 text-sm leading-relaxed text-ink-secondary">
            <Highlight text={book.match_snippet} />
          </p>
        )}
      </div>
    </Link>
  )
}

/** List row: the one card recipe (surface, hairline, radius 12) with the linked-card hover. */
export function BookRow({ book }: { book: BookListItem }) {
  return (
    <Link
      to="/books/$bookId"
      params={{ bookId: book.id }}
      className="lift group flex items-start gap-5 rounded-[12px] border bg-surface p-4 sm:p-5"
    >
      <BookCover title={book.title} size="sm" />
      <div className="flex min-w-0 flex-1 flex-col gap-1.5">
        <div className="flex flex-wrap items-baseline gap-x-2.5">
          <h3 className="font-serif text-[17px] font-semibold tracking-normal">
            <span className="draw-link">{book.title}</span>
          </h3>
          {book.author && <span className="text-sm text-muted-foreground">{book.author}</span>}
        </div>
        <p className="line-clamp-2 text-[15px] leading-relaxed text-ink-secondary">
          {book.match_snippet ? (
            <Highlight text={book.match_snippet} />
          ) : (
            (book.summary_preview ?? (
              <span className="text-muted-foreground">The summary appears here when processing finishes.</span>
            ))
          )}
        </p>
        {book.tags.length > 0 && (
          <div className="flex flex-wrap gap-1.5 pt-1">
            {book.tags.map((tag) => (
              <span key={tag} className="inline-flex h-6 items-center rounded-[8px] bg-sunk px-2 text-[13px] text-ink-secondary">
                {tag}
              </span>
            ))}
          </div>
        )}
      </div>
      <div className="hidden shrink-0 sm:block">
        <Meta book={book} />
      </div>
    </Link>
  )
}
