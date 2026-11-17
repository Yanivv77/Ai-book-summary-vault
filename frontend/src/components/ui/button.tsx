import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "@/lib/utils"
import { Slot } from "radix-ui"

const buttonVariants = cva(
  // DESIGN.md §5: one shape (radius 10), hover = fill step + 1px lift, press = 1px below rest + scale .985.
  "group/button inline-flex shrink-0 items-center justify-center rounded-[10px] border border-transparent bg-clip-padding text-sm font-semibold whitespace-nowrap outline-none select-none transition-[background-color,border-color,color,transform] duration-[120ms] ease-[var(--ease-ui)] hover:duration-[150ms] [@media(hover:hover)]:hover:-translate-y-px active:translate-y-px active:scale-[.985] active:duration-[90ms] disabled:pointer-events-none disabled:opacity-50 aria-invalid:border-destructive [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4",
  {
    variants: {
      variant: {
        default: "bg-action text-white hover:bg-[color-mix(in_oklab,var(--action),var(--ink)_14%)]",
        outline:
          "border-line-strong bg-surface text-ink hover:border-[color-mix(in_oklab,var(--ink)_35%,transparent)] aria-expanded:bg-sunk",
        secondary:
          "border-line-strong bg-surface text-ink hover:border-[color-mix(in_oklab,var(--ink)_35%,transparent)] aria-expanded:bg-sunk",
        ghost: "text-ink-secondary hover:bg-sunk hover:text-ink aria-expanded:bg-sunk aria-expanded:text-ink",
        destructive: "bg-destructive/10 text-destructive hover:bg-destructive/20",
        link: "text-action underline-offset-4 hover:underline",
      },
      size: {
        default: "h-10 gap-2 px-4",
        xs: "h-7 gap-1 rounded-[8px] px-2 text-[13px] [&_svg:not([class*='size-'])]:size-3.5",
        sm: "h-8 gap-1.5 rounded-[8px] px-3 text-[13px] [&_svg:not([class*='size-'])]:size-3.5",
        lg: "h-11 gap-2 px-5 text-[15px]",
        icon: "size-10",
        "icon-xs": "size-7 rounded-[8px] [&_svg:not([class*='size-'])]:size-3.5",
        "icon-sm": "size-8 rounded-[8px]",
        "icon-lg": "size-11",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
)

function Button({
  className,
  variant = "default",
  size = "default",
  asChild = false,
  ...props
}: React.ComponentProps<"button"> &
  VariantProps<typeof buttonVariants> & {
    asChild?: boolean
  }) {
  const Comp = asChild ? Slot.Root : "button"

  return (
    <Comp
      data-slot="button"
      data-variant={variant}
      data-size={size}
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    />
  )
}

export { Button, buttonVariants }
