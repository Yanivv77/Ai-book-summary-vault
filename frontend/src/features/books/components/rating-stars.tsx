import { Star } from 'lucide-react'
import { useState } from 'react'
import { cn } from '@/lib/utils'

export function RatingStars({
  value,
  onChange,
  size = 'md',
}: {
  value: number | null
  onChange?: (value: number | null) => void
  size?: 'sm' | 'md'
}) {
  const [hover, setHover] = useState<number | null>(null)
  const shown = hover ?? value ?? 0
  const interactive = Boolean(onChange)
  const iconSize = size === 'sm' ? 'size-3.5' : 'size-5'

  return (
    <div
      className="inline-flex items-center gap-0.5"
      role={interactive ? 'radiogroup' : 'img'}
      aria-label={value ? `Rated ${value} out of 5` : 'Not rated'}
      onMouseLeave={() => setHover(null)}
    >
      {[1, 2, 3, 4, 5].map((n) => {
        const filled = n <= shown
        const star = <Star className={cn(iconSize, filled ? 'fill-[#f5b301] text-[#f5b301]' : 'text-ink-faint')} />
        if (!interactive) return <span key={n}>{star}</span>
        return (
          <button
            key={n}
            type="button"
            role="radio"
            aria-checked={value === n}
            aria-label={`${n} star${n > 1 ? 's' : ''}`}
            className="rounded-xs p-0.5 transition-transform hover:scale-110 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
            onMouseEnter={() => setHover(n)}
            onClick={() => onChange?.(value === n ? null : n)}
          >
            {star}
          </button>
        )
      })}
    </div>
  )
}
