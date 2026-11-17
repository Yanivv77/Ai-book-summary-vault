import { Plus } from 'lucide-react'
import { useRef } from 'react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import { useUploadBook } from '../hooks'

const ACCEPT = '.pdf,.epub,application/pdf,application/epub+zip'

/** One button, native file picker, several files at once (each becomes its own job). */
export function UploadButton({ className, label = 'Add books' }: { className?: string; label?: string }) {
  const input = useRef<HTMLInputElement>(null)
  const upload = useUploadBook()

  function onFiles(files: FileList | null) {
    for (const file of Array.from(files ?? [])) {
      upload.mutate({ body: { file } })
    }
    if (input.current) input.current.value = ''
  }

  return (
    <>
      <input
        ref={input}
        type="file"
        accept={ACCEPT}
        multiple
        className="sr-only"
        aria-label="Choose PDF or EPUB files"
        data-testid="upload-input"
        onChange={(e) => onFiles(e.target.files)}
      />
      <Button
        className={cn('h-9 rounded-full px-4 font-semibold', className)}
        disabled={upload.isPending}
        onClick={() => input.current?.click()}
      >
        <Plus className="size-4" />
        {upload.isPending ? 'Uploading…' : label}
      </Button>
    </>
  )
}
