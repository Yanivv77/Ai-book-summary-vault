import { useEffect, useState } from 'react'

/** Milliseconds since `startIso`, re-rendering every second. Null when there is no start time. */
export function useElapsed(startIso: string | null | undefined): number | null {
  const [now, setNow] = useState(() => Date.now())

  useEffect(() => {
    if (!startIso) return
    const id = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(id)
  }, [startIso])

  if (!startIso) return null
  return Math.max(0, now - new Date(startIso).getTime())
}
