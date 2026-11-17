import { FileUp } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useUploadFiles } from '../hooks'

function hasFiles(event: DragEvent): boolean {
  return Array.from(event.dataTransfer?.types ?? []).includes('Files')
}

/**
 * Drag-and-drop upload anywhere in the app: dragging files over the window shows an
 * overlay; dropping uploads every PDF/EPUB (others are reported and skipped).
 */
export function DropZone() {
  const { uploadFiles } = useUploadFiles()
  const [active, setActive] = useState(false)
  const depth = useRef(0) // dragenter/dragleave fire for every child element
  const upload = useRef(uploadFiles)
  useEffect(() => {
    upload.current = uploadFiles
  })

  useEffect(() => {
    const onEnter = (e: DragEvent) => {
      if (!hasFiles(e)) return
      e.preventDefault()
      depth.current += 1
      setActive(true)
    }
    const onOver = (e: DragEvent) => {
      if (!hasFiles(e)) return
      e.preventDefault() // required for the drop event to fire
      if (e.dataTransfer) e.dataTransfer.dropEffect = 'copy'
    }
    const onLeave = (e: DragEvent) => {
      if (!hasFiles(e)) return
      depth.current = Math.max(0, depth.current - 1)
      if (depth.current === 0) setActive(false)
    }
    const onDrop = (e: DragEvent) => {
      if (!hasFiles(e)) return
      e.preventDefault() // otherwise the browser opens the file
      depth.current = 0
      setActive(false)
      upload.current(Array.from(e.dataTransfer?.files ?? []))
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        depth.current = 0
        setActive(false)
      }
    }
    window.addEventListener('dragenter', onEnter)
    window.addEventListener('dragover', onOver)
    window.addEventListener('dragleave', onLeave)
    window.addEventListener('drop', onDrop)
    window.addEventListener('keydown', onKey)
    return () => {
      window.removeEventListener('dragenter', onEnter)
      window.removeEventListener('dragover', onOver)
      window.removeEventListener('dragleave', onLeave)
      window.removeEventListener('drop', onDrop)
      window.removeEventListener('keydown', onKey)
    }
  }, [])

  if (!active) return null
  return (
    <div
      data-testid="drop-overlay"
      className="pointer-events-none fixed inset-0 z-50 flex items-center justify-center bg-night/60 p-6 animate-in fade-in-0 duration-150"
    >
      <div className="flex w-full max-w-md flex-col items-center gap-3 rounded-[20px] border-2 border-dashed border-white/50 bg-night/80 px-8 py-14 text-center text-white">
        <FileUp className="size-8" />
        <p className="font-display text-2xl font-semibold tracking-[-0.03em]">Drop to add to your library</p>
        <p className="text-[15px] text-white/70">PDF and EPUB files, as many as you like.</p>
      </div>
    </div>
  )
}
