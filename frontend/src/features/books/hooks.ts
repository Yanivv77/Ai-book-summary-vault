import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { toast } from 'sonner'
import type { BookDetail, BookUpdate, DuplicateBook } from '@/client'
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

const BOOK_EXTENSIONS = ['.pdf', '.epub']
export const ACCEPT_BOOKS = '.pdf,.epub,application/pdf,application/epub+zip'

export function isBookFile(file: File): boolean {
  const name = file.name.toLowerCase()
  return BOOK_EXTENSIONS.some((ext) => name.endsWith(ext))
}

function isDuplicate(error: unknown): error is DuplicateBook {
  return typeof error === 'object' && error !== null && 'book_id' in error && 'title' in error
}

export function useUploadBook() {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  return useMutation({
    ...uploadBookMutation(),
    onSuccess: (book) => {
      toast.success(`Added “${book.title}”`, { description: 'Summarizing in the background.' })
    },
    onError: (error) => {
      if (isDuplicate(error)) {
        toast.info('Already in your library', {
          description: `“${error.title}” is the same file.`,
          action: {
            label: 'Open',
            onClick: () => navigate({ to: '/books/$bookId', params: { bookId: error.book_id } }),
          },
        })
        return
      }
      toast.error(errorMessage(error, 'Upload failed'))
    },
    onSettled: () => invalidateLibrary(queryClient),
  })
}

/** Uploads every PDF/EPUB in `files` (one job each) and reports anything else it skipped. */
export function useUploadFiles() {
  const upload = useUploadBook()
  const uploadFiles = (files: File[]) => {
    const books = files.filter(isBookFile)
    const skipped = files.filter((f) => !isBookFile(f))
    if (skipped.length) {
      toast.error(skipped.length === 1 ? `“${skipped[0]!.name}” isn't a PDF or EPUB` : `${skipped.length} files aren't PDF or EPUB`, {
        description: 'Only .pdf and .epub files can be added.',
      })
    }
    for (const file of books) upload.mutate({ body: { file } })
    return books.length
  }
  return { uploadFiles, isPending: upload.isPending }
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
