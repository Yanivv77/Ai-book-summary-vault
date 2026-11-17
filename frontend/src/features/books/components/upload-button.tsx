import { Plus } from 'lucide-react'
import { useRef } from 'react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import { ACCEPT_BOOKS, useUploadFiles } from '../hooks'

/** One button, native file picker, several files at once (each becomes its own job). */
export function UploadButton({ className, label = 'Add books' }: { className?: string; label?: string }) {
  const input = useRef<HTMLInputElement>(null)
  const { uploadFiles, isPending } = useUploadFiles()

  return (
    <>
      <input
        ref={input}
        type="file"
        accept={ACCEPT_BOOKS}
        multiple
        className="sr-only"
        aria-label="Choose PDF or EPUB files"
        data-testid="upload-input"
        onChange={(e) => {
          uploadFiles(Array.from(e.target.files ?? []))
          e.target.value = ''
        }}
      />
      <Button className={cn(className)} disabled={isPending} onClick={() => input.current?.click()}>
        <Plus className="size-4" />
        {isPending ? 'Uploading…' : label}
      </Button>
    </>
  )
}
