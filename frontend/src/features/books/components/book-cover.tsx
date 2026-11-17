import { cn } from '@/lib/utils'

/*
 * Generated covers (DESIGN.md §5): one colour from the cover palette (never violet), a spine shade,
 * one geometric mark, the title in the book serif. Stable for a given title.
 */
const PALETTES = [
  { bg: 'bg-cover-orange', ink: 'text-white', mark: 'bg-[#ffd8a8]' },
  { bg: 'bg-cover-teal', ink: 'text-white', mark: 'bg-[#b2f2e5]' },
  { bg: 'bg-cover-green', ink: 'text-white', mark: 'bg-[#d3f9d8]' },
  { bg: 'bg-cover-sky', ink: 'text-white', mark: 'bg-[#d0ebff]' },
  { bg: 'bg-cover-rose', ink: 'text-white', mark: 'bg-[#ffdeeb]' },
  { bg: 'bg-cover-navy', ink: 'text-white', mark: 'bg-[#e8590c]' },
  { bg: 'bg-cover-brown', ink: 'text-[#fbe9d4]', mark: 'bg-[#c99a2e]' },
  { bg: 'bg-cover-ochre', ink: 'text-[#2f2e2b]', mark: 'bg-[#2f2e2b]' },
  { bg: 'bg-cover-graphite', ink: 'text-[#f7f6f3]', mark: 'bg-[#e8590c]' },
] as const

/** FNV-1a plus MurmurHash3's fmix32: plain FNV mixes badly modulo small numbers (e.g. 9 palettes). */
function hash(text: string): number {
  let h = 2166136261
  for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 16777619)
  h ^= h >>> 16
  h = Math.imul(h, 0x85ebca6b)
  h ^= h >>> 13
  h = Math.imul(h, 0xc2b2ae35)
  h ^= h >>> 16
  return h >>> 0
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
  const h = hash(title)
  const palette = PALETTES[h % PALETTES.length]!
  const markKind = (h >>> 12) % 3 // 0: circle + dot, 1: bar, 2: half disc

  return (
    <div
      aria-hidden
      className={cn(
        // @container: the title scales with the cover's own width (cqw), at any size it is shown.
        'zoom-frame @container relative shrink-0 rounded-[8px] shadow-[inset_0_0_0_1px_rgba(0,0,0,.08)]',
        size === 'sm' && 'h-16 w-11 rounded-[6px]',
        size === 'md' && 'aspect-[2/3] w-full',
        size === 'lg' && 'aspect-[2/3] w-40 sm:w-48',
        className,
      )}
    >
      <div className={cn('zoom-target absolute inset-0 flex flex-col', palette.bg, palette.ink)}>
        <div className="absolute inset-y-0 left-0 w-[5%] bg-black/12" />
        <div className="absolute inset-y-0 left-[5%] w-px bg-white/15" />

        {markKind === 0 && (
          <>
            <div className={cn('absolute top-[12%] right-[12%] aspect-square w-[26%] rounded-full', palette.mark)} />
            <div className={cn('absolute top-[38%] right-[44%] aspect-square w-[7%] rounded-full', palette.mark)} />
          </>
        )}
        {markKind === 1 && <div className={cn('absolute top-[16%] left-[14%] h-[3%] w-[44%] rounded-full', palette.mark)} />}
        {markKind === 2 && (
          <div className={cn('absolute top-[10%] -right-[14%] aspect-square w-[52%] rounded-full opacity-90', palette.mark)} />
        )}

        {size !== 'sm' && (
          <div className="relative mt-auto flex flex-col gap-1.5 p-[10%] pl-[14%]">
            <p
              lang="en"
              className="font-serif text-[11.5cqw] leading-[1.08] font-semibold tracking-[-0.01em] text-balance hyphens-auto"
            >
              {title}
            </p>
            {author && <p className="text-[clamp(10px,6.5cqw,13px)] font-medium opacity-80">{author}</p>}
          </div>
        )}
      </div>
    </div>
  )
}
