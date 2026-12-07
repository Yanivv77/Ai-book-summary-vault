import { type QueryClient, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  createRootRouteWithContext,
  Link,
  Outlet,
  redirect,
  useNavigate,
  useRouterState,
} from '@tanstack/react-router'
import { LogOut } from 'lucide-react'
import { getSessionOptions, logoutMutation } from '@/client/@tanstack/react-query.gen'
import { Button } from '@/components/ui/button'
import { Toaster } from '@/components/ui/sonner'
import { DropZone, UploadButton } from '@/features/books'

export const Route = createRootRouteWithContext<{ queryClient: QueryClient }>()({
  // With APP_PASSWORD set on the server, every page except /login needs a session.
  beforeLoad: async ({ context, location }) => {
    if (location.pathname === '/login') return
    const session = await context.queryClient.ensureQueryData(getSessionOptions())
    if (session.auth_required && !session.authenticated) {
      throw redirect({ to: '/login', search: { redirect: location.href } })
    }
  },
  component: RootLayout,
  notFoundComponent: () => (
    <div className="mx-auto max-w-md px-6 py-24 text-center">
      <h1 className="text-2xl font-bold">Page not found</h1>
      <Link to="/" className="mt-3 inline-block text-action hover:underline">
        Back to your library
      </Link>
    </div>
  ),
})

function RootLayout() {
  const onLogin = useRouterState({ select: (s) => s.location.pathname === '/login' })

  return (
    <div className="flex min-h-dvh flex-col">
      {/* Opaque bar with a hairline from the first paint: no blur, shadow or hide (DESIGN.md §5). */}
      <header className="sticky top-0 z-30 border-b bg-ground print:hidden">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-6 sm:px-8">
          <Link to="/" className="flex min-w-0 items-center gap-2.5 rounded-[8px]">
            <Logo />
            <span className="truncate font-display text-[19px] font-semibold tracking-[-0.03em]">AI Book Summary Vault</span>
          </Link>
          {!onLogin && (
            <div className="flex items-center gap-2">
              <SignOutButton />
              <UploadButton label="Add book" />
            </div>
          )}
        </div>
      </header>
      <main className="flex-1">
        <Outlet />
      </main>
      <footer className="border-t print:hidden">
        <div className="mx-auto flex max-w-6xl flex-col gap-1 px-6 py-8 text-[13px] text-muted-foreground sm:flex-row sm:justify-between sm:px-8">
          <span>AI Book Summary Vault</span>
          {!onLogin && <span>Drop PDF or EPUB files anywhere to add them</span>}
        </div>
      </footer>
      {!onLogin && <DropZone />}
      <Toaster position="bottom-right" />
    </div>
  )
}

/** Only shown when the server asks for a password. */
function SignOutButton() {
  const { data: session } = useQuery(getSessionOptions())
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const logout = useMutation({
    ...logoutMutation(),
    onSuccess: () => {
      queryClient.clear()
      void navigate({ to: '/login', search: { redirect: '/' } })
    },
  })
  if (!session?.auth_required) return null
  return (
    <Button variant="ghost" size="icon" aria-label="Sign out" title="Sign out" onClick={() => logout.mutate({})}>
      <LogOut className="size-4" />
    </Button>
  )
}

/** Three book spines: navy, orange, teal (the cover palette, never violet). */
function Logo() {
  return (
    <span aria-hidden className="flex h-6 items-end gap-[3px]">
      <span className="h-6 w-[6px] rounded-[2px] bg-cover-navy" />
      <span className="h-5 w-[6px] rounded-[2px] bg-cover-orange" />
      <span className="h-[22px] w-[6px] origin-bottom rotate-[10deg] rounded-[2px] bg-cover-teal" />
    </span>
  )
}
