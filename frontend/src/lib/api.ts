import type { Query, QueryClient } from '@tanstack/react-query'
import { client } from '@/client/client.gen'

// Same-origin: Vite proxies /api to FastAPI in dev (see vite.config.ts).
client.setConfig({ baseUrl: import.meta.env.VITE_API_BASE_URL ?? '' })

type OperationId = 'listBooks' | 'getBook' | 'listTags' | 'getLibraryStats' | 'health'

/** hey-api query keys look like `[{ _id: 'listBooks', ...params }]`. */
export function operationOf(query: Query): string | undefined {
  const head = query.queryKey[0]
  return head && typeof head === 'object' && '_id' in head ? String(head._id) : undefined
}

export function invalidateOperations(queryClient: QueryClient, ...ids: OperationId[]) {
  return queryClient.invalidateQueries({ predicate: (q) => ids.includes(operationOf(q) as OperationId) })
}

/** After any change to a book, everything derived from the library may be stale. */
export function invalidateLibrary(queryClient: QueryClient) {
  return invalidateOperations(queryClient, 'listBooks', 'getBook', 'listTags', 'getLibraryStats')
}

/** FastAPI errors are `{ detail: string }` or `{ detail: ValidationError[] }`. */
export function errorMessage(error: unknown, fallback = 'Something went wrong'): string {
  if (!error) return fallback
  if (typeof error === 'string') return error
  if (error instanceof Error) return error.message || fallback
  if (typeof error === 'object' && 'detail' in error) {
    const detail = (error as { detail: unknown }).detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail) && detail[0] && typeof detail[0] === 'object' && 'msg' in detail[0]) {
      return String(detail[0].msg)
    }
  }
  return fallback
}
