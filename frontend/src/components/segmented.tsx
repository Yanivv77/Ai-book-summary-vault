import type { ReactNode } from 'react'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { cn } from '@/lib/utils'

/**
 * The one segmented control (DESIGN.md §5): a sunk track with a white active chip.
 * Used for reading status, the library filter, the view toggle and the summary mode.
 */
export function Segmented<T extends string>({
  value,
  onChange,
  options,
  ariaLabel,
  className,
}: {
  value: T
  onChange: (value: T) => void
  options: { value: T; label: ReactNode; ariaLabel?: string }[]
  ariaLabel: string
  className?: string
}) {
  return (
    <ToggleGroup
      type="single"
      value={value}
      onValueChange={(v) => v && onChange(v as T)}
      aria-label={ariaLabel}
      className={cn('h-10 gap-0.5 rounded-[10px] bg-sunk p-[3px]', className)}
    >
      {options.map((o) => (
        <ToggleGroupItem
          key={o.value}
          value={o.value}
          aria-label={o.ariaLabel}
          className={cn(
            'h-full min-w-8 gap-1.5 rounded-[8px] px-3 text-[13px] font-medium text-ink-secondary transition-colors duration-150',
            'hover:bg-transparent hover:text-ink',
            'data-[state=on]:bg-surface data-[state=on]:text-ink data-[state=on]:shadow-[0_1px_2px_rgba(28,27,25,.08),0_0_0_1px_var(--line)]',
          )}
        >
          {o.label}
        </ToggleGroupItem>
      ))}
    </ToggleGroup>
  )
}
