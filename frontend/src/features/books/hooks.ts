import { useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import type { BookDetail, BookUpdate } from '@/client'
import {
  deleteBookMutation,
  getBookQueryKey,
  reprocessBookMutation,
  updateBookMutation,
  uploadBookMutation,
} from '@/client/@tanstack/react-query.gen'
import { errorMessage, invalidateLibrary } from '@/lib/api'

/** Optimistic patch of a book (status, rating, tags, title...). */
export function useUpdateBook(bookId: string) {
  const queryClient = useQueryClient()
  const detailKey = getBookQueryKey({ path: { book_id: bookId } })

  return useMutation({
    ...updateBookMutation(),
    onMutate: async (variables) => {
      await queryClient.cancelQueries({ queryKey: detailKey })
      const previous = queryClient.getQueryData<BookDetail>(detailKey)
      const patch = (variables.body ?? {}) as BookUpdate
      if (previous) {
        const next: BookDetail = { ...previous }
        if (patch.title) next.title = patch.title
        if (patch.author !== undefined) next.author = patch.author ?? null
        if (patch.reading_status) next.reading_status = patch.reading_status
        if ('rating' in patch) next.rating = patch.rating ?? null
        if (patch.tags) next.tags = [...patch.tags].sort()
        queryClient.setQueryData(detailKey, next)
      }
      return { previous }
    },
    onError: (error, _vars, context) => {
      if (context?.previous) queryClient.setQueryData(detailKey, context.previous)
      toast.error(errorMessage(error, 'Could not save changes'))
    },
    onSettled: () => invalidateLibrary(queryClient),
  })
}

export function useUploadBook() {
  const queryClient = useQueryClient()
  return useMutation({
    ...uploadBookMutation(),
    onSuccess: (book) => {
      toast.success(`Added “${book.title}”`, { description: 'Summarizing in the background.' })
    },
    onError: (error) => toast.error(errorMessage(error, 'Upload failed')),
    onSettled: () => invalidateLibrary(queryClient),
  })
}

export function useDeleteBook() {
  const queryClient = useQueryClient()
  return useMutation({
    ...deleteBookMutation(),
    onError: (error) => toast.error(errorMessage(error, 'Could not delete the book')),
    onSettled: () => invalidateLibrary(queryClient),
  })
}

export function useReprocessBook() {
  const queryClient = useQueryClient()
  return useMutation({
    ...reprocessBookMutation(),
    onSuccess: () => toast.success('Re-analysing the book'),
    onError: (error) => toast.error(errorMessage(error, 'Could not re-process')),
    onSettled: () => invalidateLibrary(queryClient),
  })
}
