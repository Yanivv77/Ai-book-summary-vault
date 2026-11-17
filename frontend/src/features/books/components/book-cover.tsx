import { cn } from '@/lib/utils'

/*
 * Generated covers use the decorative sticker palette from DESIGN.md: a colour
 * block per book (stable for a given title) with the title set in serif type.
 */
const PALETTES = [
  { band: 'bg-sticker-purple', ink: 'text-sticker-purple-deep', dot: 'bg-sticker-pink' },
  { band: 'bg-sticker-orange', ink: 'text-white', dot: 'bg-sticker-orange-deep' },
  { band: 'bg-sticker-teal', ink: 'text-white', dot: 'bg-sticker-green' },
  { band: 'bg-sticker-sky', ink: 'text-night', dot: 'bg-white' },
  { band: 'bg-sticker-pink', ink: 'text-white', dot: 'bg-sticker-purple' },
  { band: 'bg-sticker-green', ink: 'text-white', dot: 'bg-sticker-sky' },
  { band: 'bg-night', ink: 'text-white', dot: 'bg-sticker-orange' },
  { band: 'bg-sticker-brown', ink: 'text-[#f6e7d3]', dot: 'bg-sticker-orange' },
] as const

function hash(text: string): number {
  let h = 2166136261
  for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 16777619)
  return h >>> 0
}

function paletteFor(title: string) {
  return PALETTES[hash(title) % PALETTES.length]!
}

export function BookCover({
  title,
  author,
  size = 'md',
  className,
}: {
  title: string
  author?: string | null
  size?: 'sm' | 'md' | 'lg'
  className?: string
}) {
  const palette = paletteFor(title)
  const h = hash(title)
  return (
    <div
      aria-hidden
      className={cn(
        'relative isolate flex shrink-0 flex-col overflow-hidden rounded-md shadow-soft ring-1 ring-black/5',
        palette.band,
        palette.ink,
        size === 'sm' && 'h-16 w-11 rounded-sm',
        size === 'md' && 'aspect-[2/3] w-full',
        size === 'lg' && 'aspect-[2/3] w-40 sm:w-48',
        className,
      )}
    >
      {/* spine shadow */}
      <div className="absolute inset-y-0 left-0 w-[6%] bg-black/10" />
      {/* sticker dots */}
      <div
        className={cn('absolute aspect-square w-[22%] rounded-full opacity-90', palette.dot)}
        style={{ right: `${8 + (h % 18)}%`, top: `${6 + (h % 14)}%` }}
      />
      <div
        className={cn('absolute aspect-square w-[9%] rounded-full opacity-80', palette.dot)}
        style={{ right: `${30 + (h % 25)}%`, top: `${26 + (h % 10)}%` }}
      />
      {size !== 'sm' && (
        <div className="relative mt-auto flex flex-col gap-1 p-[9%] pl-[14%]">
          <p
            className={cn(
              'font-serif leading-[1.05] font-semibold text-balance break-words',
              size === 'lg' ? 'text-2xl' : 'text-[clamp(0.95rem,1.6vw,1.35rem)]',
            )}
          >
            {title}
          </p>
          {author && <p className="text-[0.7rem] font-medium tracking-wide uppercase opacity-80">{author}</p>}
        </div>
      )}
    </div>
  )
}
