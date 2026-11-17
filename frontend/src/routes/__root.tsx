import type { QueryClient } from '@tanstack/react-query'
import { createRootRouteWithContext, Link, Outlet } from '@tanstack/react-router'
import { Toaster } from '@/components/ui/sonner'
import { UploadButton } from '@/features/books'

export const Route = createRootRouteWithContext<{ queryClient: QueryClient }>()({
  component: RootLayout,
  notFoundComponent: () => (
    <div className="mx-auto max-w-md py-24 text-center">
      <h1 className="text-2xl font-bold tracking-display">Page not found</h1>
      <Link to="/" className="mt-3 inline-block text-primary hover:underline">
        Back to your library
      </Link>
    </div>
  ),
})

function RootLayout() {
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="sticky top-0 z-30 border-b bg-canvas/85 backdrop-blur supports-[backdrop-filter]:bg-canvas/70">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
          <Link to="/" className="flex items-center gap-2.5 rounded-md focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none">
            <Logo />
            <span className="font-serif text-lg font-semibold tracking-tight">Marginalia</span>
          </Link>
          <UploadButton className="h-8 px-3.5 text-[13px]" label="Add book" />
        </div>
      </header>
      <main className="flex-1">
        <Outlet />
      </main>
      <footer className="border-t py-6 text-center text-xs text-muted-foreground">
        Hybrid TextRank + MMR summaries, built on BookAnalyzer.
      </footer>
      <Toaster position="bottom-right" />
    </div>
  )
}

/** Three stacked "books" in sticker colours. */
function Logo() {
  return (
    <span aria-hidden className="flex h-6 items-end gap-[3px]">
      <span className="h-6 w-[7px] rounded-[2px] bg-night" />
      <span className="h-5 w-[7px] rounded-[2px] bg-sticker-orange" />
      <span className="h-[22px] w-[7px] -rotate-12 rounded-[2px] bg-sticker-teal" />
    </span>
  )
}
