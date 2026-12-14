import { BriefcaseIcon, MoonIcon, SearchIcon, SettingsIcon, SunIcon, SunriseIcon } from 'lucide-react'
import { useTheme } from 'next-themes'
import { useEffect, useMemo, useState } from 'react'

import { CommandSearch } from '@/components/CommandSearch'
import { JobDetail } from '@/components/JobDetail'
import { type Filter, JobList } from '@/components/JobList'
import { Settings } from '@/components/Settings'
import { Button } from '@/components/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { isRemote, postedWithinDays } from '@/lib/jobs'
import type { Job } from '@/types'

function applyFilter(jobs: Job[], filter: Filter): Job[] {
  if (filter === 'remote') return jobs.filter(isRemote)
  if (filter === 'week') return jobs.filter((job) => postedWithinDays(job, 7))
  return jobs
}

function isTyping(target: EventTarget | null): boolean {
  return target instanceof HTMLElement && (target.isContentEditable || ['INPUT', 'TEXTAREA'].includes(target.tagName))
}

type View = 'today' | 'settings'

function viewFromHash(): View {
  return window.location.hash === '#settings' ? 'settings' : 'today'
}

function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme()
  const isDark = resolvedTheme === 'dark'
  return (
    <Button
      variant="ghost"
      size="icon"
      aria-label={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
      onClick={() => setTheme(isDark ? 'light' : 'dark')}
    >
      {isDark ? <SunIcon /> : <MoonIcon />}
    </Button>
  )
}

function Message({ title, body }: { title: string; body: string }) {
  return (
    <div className="col-span-2 flex flex-col items-center justify-center gap-1 p-8 text-center">
      <p className="font-medium">{title}</p>
      <p className="max-w-sm text-sm text-muted-foreground">{body}</p>
    </div>
  )
}

export default function App() {
  const [jobs, setJobs] = useState<Job[] | null>(null)
  const [loadFailed, setLoadFailed] = useState(false)
  const [filter, setFilter] = useState<Filter>('all')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [searchOpen, setSearchOpen] = useState(false)
  const [updatedAt, setUpdatedAt] = useState<string | null>(null)
  const [view, setView] = useState<View>(viewFromHash)

  // The view lives in the address (#settings) so Back and bookmarks work.
  useEffect(() => {
    const onHashChange = () => setView(viewFromHash())
    window.addEventListener('hashchange', onHashChange)
    return () => window.removeEventListener('hashchange', onHashChange)
  }, [])
  const goTo = (next: View) => {
    window.location.hash = next === 'settings' ? 'settings' : ''
  }

  useEffect(() => {
    fetch('/api/jobs')
      .then((response) => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`)
        return response.json()
      })
      .then(setJobs)
      .catch(() => setLoadFailed(true))
    fetch('/api/status')
      .then((response) => (response.ok ? response.json() : { jobs_updated_at: null }))
      .then((status) => setUpdatedAt(status.jobs_updated_at))
      .catch(() => setUpdatedAt(null))
  }, [])

  const visibleJobs = useMemo(() => applyFilter(jobs ?? [], filter), [jobs, filter])
  const selected = visibleJobs.find((job) => job.id === selectedId) ?? visibleJobs[0] ?? null

  const selectJob = (id: string) => {
    goTo('today')
    if (!visibleJobs.some((job) => job.id === id)) setFilter('all')
    setSelectedId(id)
  }

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setSearchOpen((open) => !open)
        return
      }
      if (searchOpen || view !== 'today' || isTyping(event.target) || !selected) return
      const step = event.key === 'ArrowDown' || event.key === 'j' ? 1 : event.key === 'ArrowUp' || event.key === 'k' ? -1 : 0
      if (step === 0) return
      event.preventDefault()
      const index = visibleJobs.findIndex((job) => job.id === selected.id)
      const next = visibleJobs[Math.min(Math.max(index + step, 0), visibleJobs.length - 1)]
      setSelectedId(next.id)
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [searchOpen, view, selected, visibleJobs])

  let content
  if (loadFailed) {
    content = <Message title="Couldn't load your jobs" body="Check that the dashboard server is running, then reload." />
  } else if (jobs === null) {
    content = <Message title="Loading your matches…" body="" />
  } else if (jobs.length === 0) {
    content = (
      <Message
        title="Your first matches are on the way"
        body="Jobs show up here after the pipeline runs. It runs every day at 9am, or ask Claude to run it now."
      />
    )
  } else {
    content = (
      <>
        <JobList
          jobs={visibleJobs}
          selectedId={selected?.id ?? null}
          onSelect={setSelectedId}
          filter={filter}
          onFilterChange={setFilter}
          updatedAt={updatedAt}
        />
        <main className="min-h-0 overflow-y-auto px-8 py-7">
          <div className="max-w-2xl">
            {selected ? (
              <JobDetail job={selected} />
            ) : (
              <p className="text-sm text-muted-foreground">No job selected.</p>
            )}
          </div>
        </main>
      </>
    )
  }

  return (
    <div className="grid h-svh grid-rows-[auto_1fr] bg-background text-foreground">
      <header className="flex items-center gap-3 border-b px-4 py-2.5">
        <div className="flex items-center gap-2 text-sm font-medium">
          <span className="flex size-6 items-center justify-center rounded-md bg-emerald-500 text-white">
            <BriefcaseIcon className="size-3.5" />
          </span>
          Job Aggregator
        </div>
        <button
          type="button"
          onClick={() => setSearchOpen(true)}
          className="ml-6 flex h-8 max-w-md flex-1 items-center gap-2 rounded-md bg-muted px-3 text-sm text-muted-foreground transition-colors hover:text-foreground"
        >
          <SearchIcon className="size-4" />
          <span className="flex-1 text-left">Search jobs, companies, settings</span>
          <kbd className="rounded border bg-background px-1.5 font-sans text-[11px]">⌘K</kbd>
        </button>
        <div className="ml-auto">
          <ThemeToggle />
        </div>
      </header>

      <div className="grid min-h-0 grid-cols-[56px_minmax(320px,400px)_1fr]">
        <nav className="flex flex-col items-center gap-1 border-r py-3" aria-label="Main">
          <Tooltip>
            <TooltipTrigger asChild>
              <Button
                variant={view === 'today' ? 'secondary' : 'ghost'}
                size="icon"
                aria-label="Today"
                aria-current={view === 'today' ? 'page' : undefined}
                onClick={() => goTo('today')}
              >
                <SunriseIcon />
              </Button>
            </TooltipTrigger>
            <TooltipContent side="right">Today</TooltipContent>
          </Tooltip>
          <div className="flex-1" />
          <Tooltip>
            <TooltipTrigger asChild>
              <Button
                variant={view === 'settings' ? 'secondary' : 'ghost'}
                size="icon"
                aria-label="Settings"
                aria-current={view === 'settings' ? 'page' : undefined}
                onClick={() => goTo('settings')}
              >
                <SettingsIcon />
              </Button>
            </TooltipTrigger>
            <TooltipContent side="right">Settings</TooltipContent>
          </Tooltip>
        </nav>
        {view === 'today' && content}
        {/* Kept mounted while hidden so unsaved edits survive a trip to Today. */}
        <main className={view === 'settings' ? 'col-span-2 min-h-0 overflow-y-auto px-8 py-7' : 'hidden'}>
          <div className="max-w-3xl">
            <Settings />
          </div>
        </main>
      </div>

      <CommandSearch open={searchOpen} onOpenChange={setSearchOpen} jobs={jobs ?? []} onSelectJob={selectJob} onOpenSettings={() => goTo('settings')} />
    </div>
  )
}
