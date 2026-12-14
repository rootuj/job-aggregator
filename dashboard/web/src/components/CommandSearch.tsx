import { MoonIcon, SettingsIcon, SunIcon } from 'lucide-react'
import { useTheme } from 'next-themes'

import { CompanyMark } from '@/components/CompanyMark'
import {
  Command,
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from '@/components/ui/command'
import type { Job } from '@/types'

// cmdk's default fuzzy match lets "radar" hit any title with r…a…d…a…r in order.
function matchesEveryWord(value: string, search: string): number {
  const haystack = value.toLowerCase()
  return search
    .toLowerCase()
    .split(/\s+/)
    .every((word) => haystack.includes(word))
    ? 1
    : 0
}

type Props = {
  open: boolean
  onOpenChange: (open: boolean) => void
  jobs: Job[]
  onSelectJob: (id: string) => void
  onOpenSettings: () => void
}

export function CommandSearch({ open, onOpenChange, jobs, onSelectJob, onOpenSettings }: Props) {
  const { resolvedTheme, setTheme } = useTheme()

  const run = (action: () => void) => {
    action()
    onOpenChange(false)
  }

  return (
    <CommandDialog open={open} onOpenChange={onOpenChange} title="Search" description="Search jobs and settings">
      <Command filter={matchesEveryWord}>
        <CommandInput placeholder="Search jobs, companies, settings" />
        <CommandList>
          <CommandEmpty>No results.</CommandEmpty>
          <CommandGroup heading="Jobs">
            {jobs.map((job) => (
              <CommandItem
                key={job.id}
                value={`${job.title} ${job.company} ${job.id}`}
                onSelect={() => run(() => onSelectJob(job.id))}
              >
                <CompanyMark company={job.company} className="size-6 text-xs" />
                <span className="truncate">{job.title}</span>
                <span className="ml-auto shrink-0 text-xs text-muted-foreground">{job.company}</span>
              </CommandItem>
            ))}
          </CommandGroup>
          <CommandGroup heading="Settings">
            <CommandItem onSelect={() => run(() => setTheme(resolvedTheme === 'dark' ? 'light' : 'dark'))}>
              {resolvedTheme === 'dark' ? <SunIcon /> : <MoonIcon />}
              Switch to {resolvedTheme === 'dark' ? 'light' : 'dark'} mode
            </CommandItem>
            <CommandItem onSelect={() => run(onOpenSettings)}>
              <SettingsIcon />
              Edit your preferences
            </CommandItem>
          </CommandGroup>
        </CommandList>
      </Command>
    </CommandDialog>
  )
}
