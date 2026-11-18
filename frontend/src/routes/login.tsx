import { useMutation, useQueryClient } from '@tanstack/react-query'
import { createFileRoute, redirect, useNavigate } from '@tanstack/react-router'
import { useState } from 'react'
import { getSessionOptions, getSessionQueryKey, loginMutation } from '@/client/@tanstack/react-query.gen'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { errorMessage } from '@/lib/api'

/** Only same-app paths are allowed as a redirect target (no open redirects). */
function safeRedirect(value: unknown): string {
  return typeof value === 'string' && value.startsWith('/') && !value.startsWith('//') ? value : '/'
}

export const Route = createFileRoute('/login')({
  validateSearch: (search: Record<string, unknown>) => ({ redirect: safeRedirect(search.redirect) }),
  beforeLoad: async ({ context, search }) => {
    const session = await context.queryClient.fetchQuery({ ...getSessionOptions(), staleTime: 0 })
    if (session.authenticated) throw redirect({ href: search.redirect })
  },
  component: LoginPage,
})

function LoginPage() {
  const { redirect: target } = Route.useSearch()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [password, setPassword] = useState('')
  const login = useMutation({
    ...loginMutation(),
    onSuccess: (session) => {
      queryClient.setQueryData(getSessionQueryKey(), session)
      void navigate({ href: target, replace: true })
    },
  })

  return (
    <div className="mx-auto flex min-h-[70dvh] max-w-sm flex-col justify-center px-6 py-16">
      <form
        className="flex flex-col gap-6 rounded-[12px] border bg-surface p-6 sm:p-8"
        onSubmit={(e) => {
          e.preventDefault()
          if (password) login.mutate({ body: { password } })
        }}
      >
        <div className="flex flex-col gap-2">
          <h1 className="text-[28px] leading-tight font-semibold">Sign in</h1>
          <p className="text-base text-muted-foreground">This library is protected with a password.</p>
        </div>
        <div className="flex flex-col gap-2">
          <label htmlFor="password" className="text-[13px] font-medium text-muted-foreground">
            Password
          </label>
          <Input
            id="password"
            type="password"
            autoComplete="current-password"
            autoFocus
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            aria-invalid={login.isError || undefined}
            aria-describedby={login.isError ? 'login-error' : undefined}
          />
          {login.isError && (
            <p id="login-error" role="alert" className="text-[13px] text-destructive">
              {errorMessage(login.error, 'Could not sign in')}
            </p>
          )}
        </div>
        <Button type="submit" disabled={!password || login.isPending}>
          {login.isPending ? 'Signing in…' : 'Sign in'}
        </Button>
      </form>
    </div>
  )
}
