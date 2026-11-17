import { useQuery } from '@tanstack/react-query'
import { Plus, X } from 'lucide-react'
import { useState } from 'react'
import { listTagsOptions } from '@/client/@tanstack/react-query.gen'
import { Button } from '@/components/ui/button'
import { Command, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList } from '@/components/ui/command'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'

function normalize(tag: string) {
  return tag.trim().toLowerCase().replace(/\s+/g, ' ')
}

export function TagEditor({ tags, onChange }: { tags: string[]; onChange: (tags: string[]) => void }) {
  const [open, setOpen] = useState(false)
  const [draft, setDraft] = useState('')
  const { data: allTags = [] } = useQuery({ ...listTagsOptions(), enabled: open })

  const suggestions = allTags.map((t) => t.name).filter((name) => !tags.includes(name))
  const typed = normalize(draft)

  function add(tag: string) {
    const name = normalize(tag)
    if (name && !tags.includes(name)) onChange([...tags, name])
    setDraft('')
    setOpen(false)
  }

  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {tags.map((tag) => (
        <span
          key={tag}
          className="inline-flex h-7 items-center gap-1 rounded-[8px] bg-sunk pr-1 pl-2.5 text-[13px] font-medium text-ink-secondary"
        >
          {tag}
          <button
            type="button"
            aria-label={`Remove tag ${tag}`}
            className="rounded-[6px] p-1 text-muted-foreground transition-colors hover:bg-black/5 hover:text-ink"
            onClick={() => onChange(tags.filter((t) => t !== tag))}
          >
            <X className="size-3.5" />
          </button>
        </span>
      ))}
      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger asChild>
          <Button variant="ghost" size="sm" className="h-7 text-muted-foreground">
            <Plus /> Add tag
          </Button>
        </PopoverTrigger>
        <PopoverContent className="w-60 p-0" align="start">
          <Command shouldFilter>
            <CommandInput
              placeholder="Add a tag…"
              value={draft}
              onValueChange={setDraft}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && typed && !suggestions.includes(typed)) {
                  e.preventDefault()
                  add(typed)
                }
              }}
            />
            <CommandList>
              <CommandEmpty>{typed ? `Press Enter to create “${typed}”` : 'Type to create a tag'}</CommandEmpty>
              {suggestions.length > 0 && (
                <CommandGroup heading="Your tags">
                  {suggestions.map((name) => (
                    <CommandItem key={name} value={name} onSelect={() => add(name)}>
                      {name}
                    </CommandItem>
                  ))}
                </CommandGroup>
              )}
            </CommandList>
          </Command>
        </PopoverContent>
      </Popover>
    </div>
  )
}
